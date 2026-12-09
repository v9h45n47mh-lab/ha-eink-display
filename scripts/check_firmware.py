"""Generate a reproducible ESPHome check configuration, without real credentials."""

import base64
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "eink_firmware", ROOT / "custom_components/eink_display/firmware.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
destination = Path(sys.argv[1])
destination.mkdir(parents=True, exist_ok=True)
yaml = module.configuration(
    "testdisplay00000001",
    {
        "device_key": "test-key-only",
        "ota_password": "test-password-only",
        "api_key": base64.b64encode(bytes(range(32))).decode(),
    },
    {"base_url": "http://homeassistant.local:8123"},
)
(destination / "receiver.yaml").write_text(yaml, encoding="utf-8")
(destination / "secrets.yaml").write_text(
    "wifi_ssid: TestNetwork\nwifi_password: test-password-only\n", encoding="utf-8"
)
print(destination / "receiver.yaml")
