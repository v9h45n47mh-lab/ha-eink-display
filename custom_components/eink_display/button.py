"""Force rendering from the current Home Assistant data."""

from homeassistant.components.button import ButtonEntity

from .entity import DisplayEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([RefreshButton(entry.runtime_data)])


class RefreshButton(DisplayEntity, ButtonEntity):
    _attr_name = "Bild aktualisieren"
    _attr_icon = "mdi:refresh"

    def __init__(self, runtime):
        super().__init__(runtime, "refresh")

    async def async_press(self):
        await self.runtime.ensure(force=True)
