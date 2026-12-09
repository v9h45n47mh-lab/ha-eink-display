"""Display page selection for dashboards and automations."""

from homeassistant.components.select import SelectEntity

from .const import PAGES
from .entity import DisplayEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([PageSelect(entry.runtime_data)])


class PageSelect(DisplayEntity, SelectEntity):
    _attr_name = "Seite"
    _attr_icon = "mdi:book-open-page-variant"
    _attr_options = ["Zeitplan", *PAGES.values()]

    def __init__(self, runtime):
        super().__init__(runtime, "page")

    @property
    def current_option(self):
        if self.runtime.settings["schedule_enabled"]:
            return "Zeitplan"
        return PAGES[self.runtime.settings["page"]]

    async def async_select_option(self, option):
        await self.runtime.set_page(
            "plan"
            if option == "Zeitplan"
            else next(key for key, value in PAGES.items() if value == option)
        )
