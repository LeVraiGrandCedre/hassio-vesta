"""Intégration eeproperty pour Home Assistant."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import EepropertyClient
from .const import CONF_CODE, CONF_PIN
from .coordinator import EepropertyCoordinator

PLATFORMS: list[Platform] = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Initialise le coordinateur et les capteurs."""
    client = EepropertyClient(
        async_get_clientsession(hass),
        code=entry.data[CONF_CODE],
        pin=entry.data[CONF_PIN],
    )
    coordinator = EepropertyCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Décharge les plateformes."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
