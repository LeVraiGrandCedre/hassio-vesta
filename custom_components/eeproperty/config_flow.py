"""Configuration de l'intégration eeproperty."""

from __future__ import annotations

from collections.abc import Mapping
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

STEP_REAUTH_SCHEMA = vol.Schema({vol.Required(CONF_PIN): str})


class EepropertyConfigFlow(ConfigFlow, domain=DOMAIN):
    """Demande le code immeuble et le code personnel."""

    VERSION = 1

    async def _async_validate(self, code: str, pin: str) -> str | None:
        """Teste les identifiants. Retourne la clé d'erreur, ou None si OK."""
        client = EepropertyClient(
            async_get_clientsession(self.hass), code=code, pin=pin
        )
        try:
            await client.async_get_data()
        except Eeproperty2FARequired:
            return "2fa"
        except EepropertyAuthError:
            return "auth"
        except EepropertyError:
            return "cannot_connect"
        return None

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

            error = await self._async_validate(code, pin)
            if error is None:
                return self.async_create_entry(
                    title=NAME,
                    data={CONF_CODE: code, CONF_PIN: pin},
                )
            errors["base"] = error

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_SCHEMA,
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Point d'entrée de la reconnexion (token ou code refusé)."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Redemande uniquement le code personnel ; le code immeuble est conservé."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            pin = str(user_input[CONF_PIN]).strip()
            error = await self._async_validate(entry.data[CONF_CODE], pin)
            if error is None:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_PIN: pin}
                )
            errors["base"] = error

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=STEP_REAUTH_SCHEMA,
            errors=errors,
        )
