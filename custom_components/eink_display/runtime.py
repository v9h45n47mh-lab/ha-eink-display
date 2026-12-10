"""Display scheduling, HA data adapters and cached image generation."""

import asyncio
import base64
import hashlib
import logging
from datetime import timedelta
from zoneinfo import ZoneInfo

from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .battery import reading
from .const import DOMAIN
from .renderer import render
from .schedule import plan_due, resolve
from .settings import migration_notes, validate
from .weather import observations

LOGGER = logging.getLogger(__name__)


class DisplayRuntime:
    def __init__(self, hass, entry):
        self.hass = hass
        self.entry = entry
        self.settings = validate(dict(entry.options), migrate=True)
        self.signal = f"{DOMAIN}_{entry.entry_id}"
        self.lock = asyncio.Lock()
        self.png = b""
        self.revision = ""
        self.due = 0
        self.last_render = None
        self.last_seen = None
        self.last_ack = None
        self.ack_revision = None
        self.warnings = []
        self.cache = {}
        self.calendar_cache = {}
        self.selection = {}
        self.schedule_warnings = []
        self.unsub = None
        self.page = "fahrplan"
        self.battery = None
        self.rendered_battery = None
        self.override = None

    @property
    def device_info(self):
        return {
            "identifiers": {(DOMAIN, self.entry.entry_id)},
            "name": self.entry.title,
            "manufacturer": "Seeed Studio",
            "model": "reTerminal E1001",
            "configuration_url": self.settings["base_url"] + "/eink-display",
        }

    async def start(self):
        await self.ensure()
        self.unsub = async_track_time_interval(self.hass, self.tick, timedelta(seconds=15))

    async def stop(self):
        if self.unsub:
            self.unsub()

    async def tick(self, _now):
        try:
            await self.ensure()
        except Exception:
            LOGGER.exception("Bild für %s konnte nicht erneuert werden", self.entry.title)

    async def reconfigure(self):
        async with self.lock:
            self.settings = validate(dict(self.entry.options), migrate=True)
            self.cache.clear()
            self.calendar_cache.clear()
            self.due = 0
            self.override = None
        await self.ensure()

    async def set_page(self, page):
        self.override = None
        updated = validate(
            {
                **self.settings,
                "slow_interval": self.settings["slow_interval"] or 300,
                **(
                    {"schedule_enabled": True}
                    if page == "plan"
                    else {"page": page, "schedule_enabled": False}
                ),
            }
        )
        self.hass.config_entries.async_update_entry(self.entry, options=updated)

    def battery_reading(self):
        return reading(self.settings, self.hass.states, self.battery)

    async def alternative(self, direction):
        await self.ensure()
        now = dt_util.utcnow().astimezone(ZoneInfo(self.hass.config.time_zone))
        events, _ = await self.calendar_schedule(now)
        base = resolve(now, self.settings, events)
        if base["page"] == "off" or not base["alternative_page"]:
            return
        if self.override:
            self.override = None
        else:
            self.override = {
                "page": base["alternative_page"],
                "until": now.timestamp() + self.settings["alternative_duration"],
                "base": base,
            }
        await self.ensure(force=True)

    async def resume(self):
        self.override = None
        await self.ensure(force=True)

    async def service(self, domain, name, data):
        async with asyncio.timeout(12):
            return await self.hass.services.async_call(
                domain, name, data, blocking=True, return_response=True
            )

    async def calendar_schedule(self, now, force=False):
        """Fetch every event intersecting today, not just the calendar's next event."""
        events, warnings = {}, []
        if not self.settings["schedule_enabled"]:
            return events, warnings
        entity = self.settings["exception_calendar"]
        entities = {entity} if entity and self.settings["exception_schedule"] else set()
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        for entity in sorted(entities):
            cached = self.calendar_cache.get(entity)
            if force or not cached or cached[0] <= now.timestamp() or cached[1] != now.date():
                try:
                    response = await self.service(
                        "calendar",
                        "get_events",
                        {
                            "entity_id": entity,
                            "start_date_time": start.isoformat(),
                            "end_date_time": (start + timedelta(days=1)).isoformat(),
                        },
                    )
                    found = response[entity]["events"]
                    if not isinstance(found, list):
                        raise ValueError("Invalid calendar response")
                    cached = (
                        now.timestamp() + 300,
                        now.date(),
                        [e for e in found if isinstance(e, dict)],
                        "",
                    )
                except Exception:
                    previous = cached[2] if cached and cached[1] == now.date() else []
                    cached = (
                        now.timestamp() + 300,
                        now.date(),
                        previous,
                        f"Kalenderregel: {entity} nicht erreichbar. "
                        + (
                            "Letzte bekannte Termine für heute werden verwendet."
                            if previous
                            else "Ohne bestätigte Ausnahme gilt der Wochenplan."
                        ),
                    )
                self.calendar_cache[entity] = cached
            events[entity] = cached[2]
            if cached[3]:
                warnings.append(cached[3])
        return events, warnings

    async def snapshot(self, now, page):
        battery, _, warning = self.battery_reading()
        data = {
            "now": now,
            "page": page,
            "warnings": [warning] if warning and page != "off" else [],
            "battery": battery,
        }
        if page == "fahrplan":
            entity = self.settings["train_entity"]
            state = self.hass.states.get(entity) if entity else None
            if not state:
                data["train_error"] = (
                    "Bitte die VRN-Schulbahn-Entität im Reiter Fahrplan auswählen."
                )
            elif state.state in ("unavailable", "unknown", "fetch_error", "calendar_error"):
                data["train_error"] = (
                    "Fahrplandaten derzeit nicht verfügbar. Bitte die VRN-Integration prüfen."
                )
                data["warnings"].append(data["train_error"])
            else:
                data["trains"] = state.attributes.get("display_trips", [])
                data["train_updated"] = state.attributes.get("last_success")
            field = next(
                (f for f in self.settings["weather_fields"] if f.get("train_footer")), None
            )
            if field:
                entity = self.settings["weather_entity"]
                state = self.hass.states.get(entity) if entity and not field["entity"] else None
                weather = (
                    {"state": state.state, "attributes": dict(state.attributes)} if state else {}
                )
                values, warnings = observations(
                    {"weather_fields": [field]}, weather, self.hass.states
                )
                data["train_footer"] = values[0]
                data["warnings"].extend(warnings)
        elif page == "wetter":
            entity = self.settings["weather_entity"]
            state = self.hass.states.get(entity) if entity else None
            if state:
                data["weather"] = {"state": state.state, "attributes": dict(state.attributes)}
            if self.settings["weather_forecast_hours"] and state:
                cached = self.cache.get("weather")
                if not cached or cached[0] <= now.timestamp():
                    try:
                        response = await self.service(
                            "weather", "get_forecasts", {"entity_id": entity, "type": "hourly"}
                        )
                        forecasts = response.get(entity, {}).get("forecast", [])
                        if not isinstance(forecasts, list):
                            raise ValueError("Invalid forecast response")
                        cached = (
                            now.timestamp() + 1800,
                            [item for item in forecasts if isinstance(item, dict)],
                            "",
                        )
                    except Exception:
                        cached = (
                            now.timestamp() + 300,
                            [],
                            "Stundenvorhersage nicht verfügbar; aktuelle Wetterwerte werden angezeigt.",
                        )
                    self.cache["weather"] = cached
                data["weather"]["forecast"] = cached[1]
                if cached[2]:
                    data["warnings"].append(cached[2])
            data["weather_fields"], warnings = observations(
                self.settings, data.get("weather", {}), self.hass.states
            )
            data["warnings"].extend(warnings)
        return data

    async def ensure(self, force=False):
        async with self.lock:
            now = dt_util.utcnow().astimezone(ZoneInfo(self.hass.config.time_zone))
            events, self.schedule_warnings = await self.calendar_schedule(
                now, force and self.page != "off"
            )
            selection = resolve(now, self.settings, events)
            if self.override:
                if now.timestamp() >= self.override["until"] or selection != self.override["base"]:
                    self.override = None
                else:
                    selection = {
                        **selection,
                        "page": self.override["page"],
                        "interval": selection["interval"],
                        "alternative_page": selection["page"],
                        "source": "Alternative Ansicht",
                    }
            # A blank display never redraws, even for refresh buttons, telemetry or midnight.
            # Keep evaluating the schedule so the first active interval can resume normally.
            if self.png and self.page == "off" and selection["page"] == "off":
                self.selection = selection
                self.due = plan_due(now, self.settings, selection, events)
                return
            first_battery = self.rendered_battery is None and self.battery_reading()[0] is not None
            if (
                self.png
                and not force
                and not first_battery
                and now.timestamp() < self.due
                and selection == self.selection
            ):
                return
            page = selection["page"]
            if force:
                self.cache.clear()
            snapshot = await self.snapshot(now, page)
            png = await self.hass.async_add_executor_job(render, snapshot, self.settings.copy())
            self.png = png
            self.page = page
            self.rendered_battery = snapshot["battery"]
            self.revision = hashlib.sha256(png).hexdigest()[:24]
            self.last_render = now
            self.selection = selection
            self.warnings = snapshot["warnings"]
            self.due = plan_due(now, self.settings, selection, events)
            if self.override:
                self.due = min(self.due, self.override["until"])
            async_dispatcher_send(self.hass, self.signal)

    def summary(self, preview=False):
        battery, source, warning = self.battery_reading()
        result = {
            "id": self.entry.entry_id,
            "name": self.entry.title,
            "settings": self.settings,
            "page": self.page,
            "revision": self.revision,
            "warnings": self.warnings
            + self.schedule_warnings
            + migration_notes(dict(self.entry.options)),
            "schedule": self.selection,
            "last_render": self.last_render.isoformat() if self.last_render else None,
            "last_seen": self.last_seen.isoformat() if self.last_seen else None,
            "last_ack": self.last_ack.isoformat() if self.last_ack else None,
            "ack_revision": self.ack_revision,
            "next_refresh": self.due if self.page != "off" else None,
            "battery": battery,
            "battery_source": source,
            "battery_warning": warning,
            "alternative_until": self.override["until"] if self.override else None,
        }
        if preview:
            result["preview"] = base64.b64encode(self.png).decode()
        return result
