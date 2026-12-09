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

from .const import DOMAIN
from .renderer import parse_date, render
from .schedule import plan_due, resolve
from .settings import validate
from .weather import observations

LOGGER = logging.getLogger(__name__)


class DisplayRuntime:
    def __init__(self, hass, entry):
        self.hass = hass
        self.entry = entry
        self.settings = validate(dict(entry.options))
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
            self.settings = validate(dict(self.entry.options))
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
                **(
                    {"schedule_enabled": True}
                    if page == "plan"
                    else {"page": page, "schedule_enabled": False}
                ),
            }
        )
        self.hass.config_entries.async_update_entry(self.entry, options=updated)

    def selected_page(self, now, page=None):
        page = page or self.settings["page"]
        if page != "auto":
            return page
        pages = [
            key
            for key, enabled in (
                ("fahrplan", self.settings["train_entity"]),
                (
                    "wetter",
                    self.settings["weather_entity"]
                    or any(f["entity"] for f in self.settings["weather_fields"]),
                ),
                ("kalender", self.settings["calendar_entities"]),
                ("text", self.settings["text"]),
            )
            if enabled
        ] or ["text"]
        return pages[int(now.timestamp()) // self.settings["rotation_interval"] % len(pages)]

    async def alternative(self, direction):
        pages = self.settings["alternative_pages"]
        if not pages:
            return
        await self.ensure()
        now = dt_util.utcnow().astimezone(ZoneInfo(self.hass.config.time_zone))
        index = pages.index(self.page) if self.page in pages else (-1 if direction == "next" else 0)
        page = pages[(index + (1 if direction == "next" else -1)) % len(pages)]
        events, _ = await self.calendar_schedule(now)
        self.override = {
            "page": page,
            "until": now.timestamp() + self.settings["alternative_duration"],
            "base": resolve(now, self.settings, events),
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
        entities = {
            entity for rule in self.settings["calendar_rules"] for entity in rule["calendars"]
        }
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
        data = {"now": now, "page": page, "warnings": [], "battery": self.battery}
        if page == "fahrplan":
            entity = self.settings["train_entity"]
            state = self.hass.states.get(entity) if entity else None
            if not state:
                data["train_error"] = (
                    "Bitte die VRN-Schulbahn-Entität in den Einstellungen auswählen."
                )
            elif state.state in ("unavailable", "unknown", "fetch_error", "calendar_error"):
                data["train_error"] = (
                    "Fahrplandaten derzeit nicht verfügbar. Bitte die VRN-Integration prüfen."
                )
                data["warnings"].append(data["train_error"])
            else:
                data["trains"] = state.attributes.get("display_trips", [])
                data["train_updated"] = state.attributes.get("last_success")
        elif page == "wetter":
            entity = self.settings["weather_entity"]
            state = self.hass.states.get(entity) if entity else None
            if state:
                data["weather"] = {"state": state.state, "attributes": dict(state.attributes)}
            if self.settings["weather_forecast_days"] and state:
                cached = self.cache.get("weather")
                if not cached or cached[0] <= now.timestamp():
                    try:
                        response = await self.service(
                            "weather", "get_forecasts", {"entity_id": entity, "type": "daily"}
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
                            "Tagesvorhersage nicht verfügbar; aktuelle Wetterwerte werden angezeigt.",
                        )
                    self.cache["weather"] = cached
                data["weather"]["forecast"] = cached[1]
                if cached[2]:
                    data["warnings"].append(cached[2])
            data["weather_fields"], warnings = observations(
                self.settings, data.get("weather", {}), self.hass.states
            )
            data["warnings"].extend(warnings)
        elif page == "kalender":
            entities = self.settings["calendar_entities"]
            if not entities:
                data["calendar_error"] = (
                    "Bitte mindestens einen Kalender in den Einstellungen auswählen."
                )
            else:
                cached = self.cache.get("calendar")
                if not cached or cached[0] <= now.timestamp():
                    events, errors = [], []
                    for entity in entities:
                        try:
                            response = await self.service(
                                "calendar",
                                "get_events",
                                {
                                    "entity_id": entity,
                                    "start_date_time": now.isoformat(),
                                    "end_date_time": (now + timedelta(days=7)).isoformat(),
                                },
                            )
                            for event in response.get(entity, {}).get("events", []):
                                if isinstance(event, dict) and parse_date(
                                    event.get("start"), now.tzinfo
                                ):
                                    events.append({**event, "calendar": entity})
                        except Exception:
                            errors.append(f"Kalender {entity} nicht verfügbar.")
                    events.sort(key=lambda e: parse_date(e["start"], now.tzinfo))
                    cached = (now.timestamp() + 300, events, errors)
                    self.cache["calendar"] = cached
                data["events"] = [
                    event
                    for event in cached[1]
                    if (
                        parse_date(event.get("end"), now.tzinfo)
                        or parse_date(event["start"], now.tzinfo)
                    )
                    > now
                ]
                data["warnings"].extend(cached[2])
                if cached[2]:
                    data["calendar_error"] = "Einige Kalender sind nicht erreichbar. " + " ".join(
                        cached[2]
                    )
        return data

    async def ensure(self, force=False):
        async with self.lock:
            now = dt_util.utcnow().astimezone(ZoneInfo(self.hass.config.time_zone))
            events, self.schedule_warnings = await self.calendar_schedule(now, force)
            selection = resolve(now, self.settings, events)
            if self.override:
                if now.timestamp() >= self.override["until"] or selection != self.override["base"]:
                    self.override = None
                else:
                    selection = {
                        "page": self.override["page"],
                        "interval": self.settings["slow_interval"],
                        "source": "Alternative Karte",
                    }
            if (
                self.png
                and not force
                and now.timestamp() < self.due
                and selection == self.selection
            ):
                return
            page = self.selected_page(now, selection["page"])
            if force:
                self.cache.clear()
            snapshot = await self.snapshot(now, page)
            png = await self.hass.async_add_executor_job(render, snapshot, self.settings.copy())
            self.png = png
            self.page = page
            self.revision = hashlib.sha256(png).hexdigest()[:24]
            self.last_render = now
            self.selection = selection
            self.warnings = snapshot["warnings"]
            self.due = plan_due(now, self.settings, selection, events)
            if selection["page"] == "auto":
                interval = self.settings["rotation_interval"]
                self.due = min(self.due, (int(now.timestamp()) // interval + 1) * interval)
            if self.override:
                self.due = min(self.due, self.override["until"])
            async_dispatcher_send(self.hass, self.signal)

    def summary(self, preview=False):
        result = {
            "id": self.entry.entry_id,
            "name": self.entry.title,
            "settings": self.settings,
            "page": self.page,
            "revision": self.revision,
            "warnings": self.warnings + self.schedule_warnings,
            "schedule": self.selection,
            "last_render": self.last_render.isoformat() if self.last_render else None,
            "last_seen": self.last_seen.isoformat() if self.last_seen else None,
            "last_ack": self.last_ack.isoformat() if self.last_ack else None,
            "ack_revision": self.ack_revision,
            "next_refresh": self.due,
            "battery": self.battery,
            "alternative_until": self.override["until"] if self.override else None,
        }
        if preview:
            result["preview"] = base64.b64encode(self.png).decode()
        return result
