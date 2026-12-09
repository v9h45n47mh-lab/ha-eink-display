"""Authenticated administration and per-display read/ack protocol."""

import hmac

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util

from .const import DOMAIN, PAGES
from .firmware import configuration
from .settings import validate


def no_cache():
    return {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}


class BaseView(HomeAssistantView):
    def __init__(self, hass):
        self.hass = hass

    def entries(self):
        return self.hass.data.get(DOMAIN, {}).get("entries", {})

    def runtime(self, entry_id):
        runtime = self.entries().get(entry_id)
        if runtime is None:
            raise web.HTTPNotFound()
        return runtime

    def admin(self, request):
        user = request.get("hass_user")
        if user is None or not user.is_admin:
            raise web.HTTPForbidden()


class DisplaysView(BaseView):
    url = "/api/eink_display/displays"
    name = "api:eink_display:displays"
    requires_auth = True

    async def get(self, request):
        self.admin(request)
        return web.json_response(
            {"displays": [r.summary() for r in self.entries().values()]}, headers=no_cache()
        )


class ManagementView(BaseView):
    url = "/api/eink_display/manage/{entry_id}/{action}"
    name = "api:eink_display:manage"
    requires_auth = True

    async def get(self, request, entry_id, action):
        self.admin(request)
        runtime = self.runtime(entry_id)
        if action == "preview":
            await runtime.ensure()
            return web.json_response(runtime.summary(preview=True), headers=no_cache())
        if action == "firmware":
            yaml = await self.hass.async_add_executor_job(
                configuration, entry_id, dict(runtime.entry.data), runtime.settings
            )
            return web.json_response({"yaml": yaml}, headers=no_cache())
        raise web.HTTPNotFound()

    async def post(self, request, entry_id, action):
        self.admin(request)
        runtime = self.runtime(entry_id)
        if action == "settings":
            try:
                options = validate(await request.json())
            except (ValueError, TypeError) as error:
                return web.json_response({"message": str(error)}, status=400, headers=no_cache())
            self.hass.config_entries.async_update_entry(runtime.entry, options=options)
            # The options listener applies the validated change and rerenders.
            return web.json_response({"saved": True, "settings": options}, headers=no_cache())
        if action == "refresh":
            await runtime.ensure(force=True)
            return web.json_response(runtime.summary(preview=True), headers=no_cache())
        raise web.HTTPNotFound()


class DeviceView(BaseView):
    url = "/api/eink_display/device/{entry_id}/{action}"
    name = "api:eink_display:device"
    requires_auth = False

    def authenticate(self, request, entry_id):
        runtime = self.runtime(entry_id)
        supplied = request.headers.get("X-Eink-Key", "")
        if not hmac.compare_digest(supplied.encode(), runtime.entry.data["device_key"].encode()):
            raise web.HTTPUnauthorized()
        return runtime

    async def get(self, request, entry_id, action):
        runtime = self.authenticate(request, entry_id)
        if action == "status":
            await runtime.ensure()
            runtime.last_seen = dt_util.utcnow()
            return web.json_response(
                {"revision": runtime.revision, "page": runtime.page}, headers=no_cache()
            )
        if action == "image":
            # Keep the exact revision negotiated by /status; don't generate another here.
            if not runtime.png:
                await runtime.ensure()
            if request.query.get("revision") != runtime.revision:
                raise web.HTTPConflict(text="Image changed; request status again.")
            return web.Response(body=runtime.png, content_type="image/png", headers=no_cache())
        raise web.HTTPNotFound()

    async def post(self, request, entry_id, action):
        runtime = self.authenticate(request, entry_id)
        if action == "ack":
            try:
                body = await request.json()
                revision = body["revision"]
            except ValueError, TypeError, KeyError:
                raise web.HTTPBadRequest() from None
            if revision != runtime.revision:
                raise web.HTTPConflict(text="Revision is no longer current.")
            runtime.last_ack = dt_util.utcnow()
            runtime.ack_revision = revision
            async_dispatcher_send(self.hass, runtime.signal)
        elif action in ("next", "previous"):
            pages = [page for page in PAGES if page != "auto"]
            page = pages[(pages.index(runtime.page) + (1 if action == "next" else -1)) % len(pages)]
            await runtime.set_page(page)
        elif action == "refresh":
            await runtime.ensure(force=True)
        else:
            raise web.HTTPNotFound()
        return web.json_response({"ok": True}, headers=no_cache())
