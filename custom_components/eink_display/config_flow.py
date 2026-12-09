"""Small native setup flow; ongoing configuration is in the sidebar panel."""

import base64
import secrets

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.network import NoURLAvailableError, get_url

from .const import DEFAULTS, DOMAIN
from .settings import validate


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                options = validate({"base_url": user_input["base_url"]})
                name = user_input["name"].strip()
                if not name or len(name) > 80:
                    raise ValueError("Ungültiger Name")
            except ValueError:
                errors["base"] = "invalid_config"
            else:
                return self.async_create_entry(
                    title=name,
                    data={
                        "device_key": secrets.token_urlsafe(32),
                        "api_key": base64.b64encode(secrets.token_bytes(32)).decode(),
                        "ota_password": secrets.token_urlsafe(24),
                    },
                    options=options,
                )
        try:
            base_url = get_url(self.hass, prefer_external=False, allow_external=False)
        except NoURLAvailableError:
            base_url = DEFAULTS["base_url"]
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required("name", default="reTerminal E1001"): str,
                    vol.Required(
                        "base_url", default=(user_input or {}).get("base_url", base_url)
                    ): str,
                }
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return OptionsFlow()


class OptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                options = validate({**self.config_entry.options, **user_input}, migrate=True)
            except ValueError:
                errors["base"] = "invalid_config"
            else:
                return self.async_create_entry(title="", data=options)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        "base_url",
                        default=self.config_entry.options.get("base_url", DEFAULTS["base_url"]),
                    ): str,
                }
            ),
            errors=errors,
        )
