"""Configuration de l'intégration eeproperty."""

from __future__ import annotations

from hashlib import sha256
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import (
    Eeproperty2FARequired,
    EepropertyAuthError,
    EepropertyClient,
    EepropertyError,
)
from .const import CONF_CODE, CONF_PIN, DOMAIN, NAME

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_CODE): str,
        vol.Required(CONF_PIN): str,
    }
)


class EepropertyConfigFlow(ConfigFlow, domain=DOMAIN):
    """Demande le code immeuble et le code personnel."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            code = user_input[CONF_CODE].strip().upper()
            pin = str(user_input[CONF_PIN]).strip()
            account_hash = sha256(f"{code}:{pin}".encode()).hexdigest()[:16]
            await self.async_set_unique_id(account_hash)
            self._abort_if_unique_id_configured()

            client = EepropertyClient(
                async_get_clientsession(self.hass), code=code, pin=pin
            )
            try:
                await client.async_get_data()
            except Eeproperty2FARequired:
                errors["base"] = "2fa"
            except EepropertyAuthError:
                errors["base"] = "auth"
            except EepropertyError:
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(
                    title=NAME,
                    data={CONF_CODE: code, CONF_PIN: pin},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_SCHEMA,
            errors=errors,
        )
