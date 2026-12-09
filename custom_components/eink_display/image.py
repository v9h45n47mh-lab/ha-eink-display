"""Preview usable in any Home Assistant dashboard."""

from homeassistant.components.image import ImageEntity

from .entity import DisplayEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([DisplayImage(hass, entry.runtime_data)])


class DisplayImage(DisplayEntity, ImageEntity):
    _attr_name = "Vorschau"
    _attr_content_type = "image/png"

    def __init__(self, hass, runtime):
        ImageEntity.__init__(self, hass)
        DisplayEntity.__init__(self, runtime, "image")

    @property
    def image_last_updated(self):
        return self.runtime.last_render

    async def async_image(self):
        return self.runtime.png
