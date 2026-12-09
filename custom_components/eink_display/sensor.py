"""Timestamps distinguish generated images from device acknowledgements."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.helpers.entity import EntityCategory

from .entity import DisplayEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        [
            TimestampSensor(entry.runtime_data, key, name)
            for key, name in (
                ("last_render", "Bild erzeugt"),
                ("last_ack", "Bild vom Gerät bestätigt"),
            )
        ]
    )


class TimestampSensor(DisplayEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, runtime, key, name):
        super().__init__(runtime, key)
        self.key = key
        self._attr_name = name

    @property
    def native_value(self):
        return getattr(self.runtime, self.key)
