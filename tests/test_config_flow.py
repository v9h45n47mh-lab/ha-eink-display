from unittest.mock import patch

from custom_components.eink_display.config_flow import ConfigFlow


async def test_setup_creates_separate_scoped_device_credentials(hass):
    flow = ConfigFlow()
    flow.hass = hass
    result = await flow.async_step_user(
        {"name": "Küche", "base_url": "http://homeassistant.local:8123"}
    )
    assert result["type"] == "create_entry"
    assert result["title"] == "Küche"
    assert len(result["data"]["device_key"]) >= 40
    second = await flow.async_step_user(
        {"name": "Flur", "base_url": "http://homeassistant.local:8123"}
    )
    assert result["data"]["device_key"] != second["data"]["device_key"]
    assert result["options"]["fast_interval"] == 60


async def test_bad_server_address_is_rejected(hass):
    flow = ConfigFlow()
    flow.hass = hass
    with patch(
        "custom_components.eink_display.config_flow.get_url",
        return_value="http://homeassistant.local:8123",
    ):
        result = await flow.async_step_user({"name": "Test", "base_url": "file:///etc/passwd"})
    assert result["type"] == "form"
    assert result["errors"]["base"] == "invalid_config"
