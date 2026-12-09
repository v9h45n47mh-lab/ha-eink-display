"""Device battery telemetry and timestamps for generated/acknowledged images."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE
from homeassistant.helpers.entity import EntityCategory

from .entity import DisplayEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        [BatterySensor(entry.runtime_data)]
        + [
            TimestampSensor(entry.runtime_data, key, name)
            for key, name in (
                ("last_render", "Bild erzeugt"),
                ("last_ack", "Bild vom Gerät bestätigt"),
            )
        ]
    )


class BatterySensor(DisplayEntity, SensorEntity):
    """Publish the receiver's battery independently of the rendered image."""

    _attr_name = "Akkustand"
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_suggested_display_precision = 0

    def __init__(self, runtime):
        super().__init__(runtime, "battery")

    @property
    def native_value(self):
        # Always use device telemetry, not the configurable display source. This
        # also makes choosing this sensor as a display source safe (no loop).
        return self.runtime.battery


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
