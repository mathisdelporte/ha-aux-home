from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import AuxApi, AuxApiError
from .const import CONF_COUNTRY, DEFAULT_COUNTRY, DOMAIN


def _country_from_timezone(timezone: str) -> str:
    mapping = {
        "Europe/Brussels": "BEL",
        "Europe/Amsterdam": "NLD",
        "Europe/Berlin": "DEU",
        "Europe/Paris": "FRA",
        "Europe/Luxembourg": "LUX",
        "Europe/London": "GBR",
        "Europe/Rome": "ITA",
        "Europe/Madrid": "ESP",
        "Europe/Vienna": "AUT",
        "Europe/Zurich": "CHE",
    }
    return mapping.get(timezone, DEFAULT_COUNTRY)


class AuxHomeConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            email = user_input["email"].strip()
            password = user_input["password"]
            country = _country_from_timezone(self.hass.config.time_zone or "")
            api = AuxApi(async_get_clientsession(self.hass), email, password, country)
            try:
                await api.login()
                devices = await api.async_list_devices()
                if not devices:
                    errors["base"] = "no_devices"
                else:
                    await self.async_set_unique_id(f"{api.uid or email.lower()}:{country}")
                    self._abort_if_unique_id_configured()
                    return self.async_create_entry(
                        title=f"AUX Home ({email})",
                        data={"email": email, "password": password, CONF_COUNTRY: country},
                    )
            except AuxApiError:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                errors["base"] = "unknown"

        schema = vol.Schema(
            {
                vol.Required("email"): str,
                vol.Required("password"): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
