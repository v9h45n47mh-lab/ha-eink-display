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
from .settings import next_due, validate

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
        self.unsub = None
        self.page = "fahrplan"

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
            self.due = 0
        await self.ensure()

    async def set_page(self, page):
        updated = validate({**self.settings, "page": page})
        self.hass.config_entries.async_update_entry(self.entry, options=updated)

    def selected_page(self, now):
        page = self.settings["page"]
        if page != "auto":
            return page
        pages = [
            key
            for key, enabled in (
                ("fahrplan", self.settings["train_entity"]),
                ("wetter", self.settings["weather_entity"]),
                ("kalender", self.settings["calendar_entities"]),
                ("text", self.settings["text"]),
            )
            if enabled
        ] or ["text"]
        return pages[int(now.timestamp()) // self.settings["rotation_interval"] % len(pages)]

    async def service(self, domain, name, data):
        async with asyncio.timeout(12):
            return await self.hass.services.async_call(
                domain, name, data, blocking=True, return_response=True
            )

    async def snapshot(self, now, page):
        data = {"now": now, "page": page, "warnings": []}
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
                cached = self.cache.get("weather")
                if not cached or cached[0] <= now.timestamp():
                    try:
                        response = await self.service(
                            "weather", "get_forecasts", {"entity_id": entity, "type": "daily"}
                        )
                        cached = (
                            now.timestamp() + 1800,
                            response.get(entity, {}).get("forecast", []),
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
            if self.png and not force and now.timestamp() < self.due:
                return
            page = self.selected_page(now)
            if force:
                self.cache.clear()
            snapshot = await self.snapshot(now, page)
            png = await self.hass.async_add_executor_job(render, snapshot, self.settings.copy())
            self.png = png
            self.page = page
            self.revision = hashlib.sha256(png).hexdigest()[:24]
            self.last_render = now
            self.warnings = snapshot["warnings"]
            self.due = next_due(now, self.settings)
            if self.settings["page"] == "auto":
                interval = self.settings["rotation_interval"]
                self.due = min(self.due, (int(now.timestamp()) // interval + 1) * interval)
            async_dispatcher_send(self.hass, self.signal)

    def summary(self, preview=False):
        result = {
            "id": self.entry.entry_id,
            "name": self.entry.title,
            "settings": self.settings,
            "page": self.page,
            "revision": self.revision,
            "warnings": self.warnings,
            "last_render": self.last_render.isoformat() if self.last_render else None,
            "last_seen": self.last_seen.isoformat() if self.last_seen else None,
            "last_ack": self.last_ack.isoformat() if self.last_ack else None,
            "ack_revision": self.ack_revision,
            "next_refresh": self.due,
        }
        if preview:
            result["preview"] = base64.b64encode(self.png).decode()
        return result
