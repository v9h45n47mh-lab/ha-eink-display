"""Generate the one-time ESPHome receiver configuration for one display."""

import json
from pathlib import Path


def configuration(entry_id, data, settings):
    template = (Path(__file__).parent / "receiver.yaml.template").read_text(encoding="utf-8")
    replacements = {
        "DEVICE_NAME": "eink-" + entry_id.lower()[-10:],
        "BASE_URL": settings["base_url"] + "/api/eink_display/device/" + entry_id,
        "DEVICE_KEY": data["device_key"],
        "API_KEY": data["api_key"],
        "OTA_PASSWORD": data["ota_password"],
    }
    for key, value in replacements.items():
        template = template.replace("@@" + key + "@@", json.dumps(value, ensure_ascii=False))
    return template
