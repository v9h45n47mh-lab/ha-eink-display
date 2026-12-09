"""E-Ink Display Manager."""

from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform

from .const import DOMAIN, NAME, VERSION
from .runtime import DisplayRuntime

PLATFORMS = [Platform.IMAGE, Platform.SELECT, Platform.BUTTON, Platform.SENSOR]


async def async_setup(hass, config):
    hass.data.setdefault(DOMAIN, {"entries": {}, "registered": False, "panel": False})
    return True


async def async_setup_entry(hass, entry):
    from .http import DeviceView, DisplaysView, ManagementView

    domain = hass.data.setdefault(DOMAIN, {"entries": {}, "registered": False, "panel": False})
    if not domain["registered"]:
        await hass.http.async_register_static_paths(
            [
                StaticPathConfig(
                    "/eink_display_static", str(Path(__file__).parent / "frontend"), True
                )
            ]
        )
        for view in (DeviceView, ManagementView, DisplaysView):
            hass.http.register_view(view(hass))
        domain["registered"] = True
    if not domain["panel"]:
        await panel_custom.async_register_panel(
            hass,
            webcomponent_name="eink-display-panel",
            frontend_url_path="eink-display",
            sidebar_title=NAME,
            sidebar_icon="mdi:tablet-dashboard",
            module_url=f"/eink_display_static/panel.js?v={VERSION}",
            require_admin=True,
        )
        domain["panel"] = True
    runtime = DisplayRuntime(hass, entry)
    domain["entries"][entry.entry_id] = runtime
    entry.runtime_data = runtime
    try:
        await runtime.start()
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except Exception:
        await runtime.stop()
        domain["entries"].pop(entry.entry_id, None)
        raise
    entry.async_on_unload(entry.add_update_listener(options_updated))
    return True


async def options_updated(hass, entry):
    await entry.runtime_data.reconfigure()


async def async_unload_entry(hass, entry):
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await entry.runtime_data.stop()
    domain = hass.data[DOMAIN]
    domain["entries"].pop(entry.entry_id, None)
    if not domain["entries"] and domain["panel"]:
        frontend.async_remove_panel(hass, "eink-display")
        domain["panel"] = False
    return True
