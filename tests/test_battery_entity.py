"""Battery entity updates must not depend on rendering or the ESPHome API."""

from unittest.mock import patch

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass

from custom_components.eink_display.const import DOMAIN
from custom_components.eink_display.http import DeviceView
from custom_components.eink_display.sensor import BatterySensor, async_setup_entry


async def test_battery_registered_enabled_and_unknown_without_measurement(runtime):
    runtime.entry.runtime_data = runtime
    entities = []
    await async_setup_entry(runtime.hass, runtime.entry, entities.extend)
    sensor = next(entity for entity in entities if isinstance(entity, BatterySensor))
    assert len(entities) == 3
    assert sensor.unique_id == "display-one_battery"
    assert sensor.entity_registry_enabled_default
    assert sensor.native_value is None
    assert sensor.device_class == SensorDeviceClass.BATTERY
    assert sensor.state_class == SensorStateClass.MEASUREMENT
    assert sensor.native_unit_of_measurement == "%"
    assert sensor.device_info == runtime.device_info
    runtime.battery = 0
    assert sensor.native_value == 0
    runtime.battery = 89
    assert sensor.native_value == 89
    # The optional image source must not feed back into device telemetry.
    runtime.settings["battery_entity"] = "sensor.testdisplay_akkustand"
    runtime.hass.states.async_set(
        "sensor.testdisplay_akkustand", "55", {"unit_of_measurement": "%"}
    )
    assert sensor.native_value == 89


async def test_telemetry_notifies_entity_without_redrawing_off_display(runtime, hass, now):
    runtime.settings.update(page="off", schedule_enabled=False)
    hass.data[DOMAIN] = {"entries": {runtime.entry.entry_id: runtime}}
    sensor = BatterySensor(runtime)
    sensor.hass = hass
    sensor.entity_id = "sensor.testdisplay_akkustand"
    with patch("custom_components.eink_display.runtime.dt_util.utcnow", return_value=now):
        await runtime.ensure()
    before = runtime.revision, runtime.last_render, runtime.png
    app = web.Application()
    view = DeviceView(hass)

    async def handler(request):
        return await view.post(request, **request.match_info)

    app.router.add_post(view.url, handler)
    with patch.object(sensor, "async_write_ha_state") as write_state:
        await sensor.async_added_to_hass()
        try:
            async with TestClient(TestServer(app)) as client:
                url = "/api/eink_display/device/display-one/telemetry"
                headers = {"X-Eink-Key": "test-key-one"}
                for value in (89, 88, 0):
                    write_state.reset_mock()
                    with patch(
                        "custom_components.eink_display.runtime.render", side_effect=AssertionError
                    ):
                        assert (
                            await client.post(url, json={"battery": value}, headers=headers)
                        ).status == 200
                        await hass.async_block_till_done()
                    write_state.assert_called_once()
                    assert sensor.native_value == value
                    assert (runtime.revision, runtime.last_render, runtime.png) == before
                write_state.reset_mock()
                assert (
                    await client.post(url, json={"battery": 120}, headers=headers)
                ).status == 400
                assert (await client.post(url, json={"battery": 45})).status == 401
                await hass.async_block_till_done()
                write_state.assert_not_called()
                assert sensor.native_value == 0
        finally:
            await sensor.async_internal_will_remove_from_hass()
