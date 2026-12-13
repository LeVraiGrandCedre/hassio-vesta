"""Coordinateur de polling eeproperty."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    EepropertyAuthError,
    EepropertyClient,
    EepropertyData,
    EepropertyError,
)
from .const import DEFAULT_UPDATE_INTERVAL, DOMAIN
from .events import detect_machine_events

_LOGGER = logging.getLogger(__name__)


class EepropertyCoordinator(DataUpdateCoordinator[EepropertyData]):
    """Interroge l'API et émet les événements de machines."""

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: EepropertyClient,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=DEFAULT_UPDATE_INTERVAL,
        )
        self.config_entry = entry
        self.client = client

    async def _async_update_data(self) -> EepropertyData:
        try:
            data = await self.client.async_get_data()
        except EepropertyAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except EepropertyError as err:
            raise UpdateFailed(str(err)) from err

        self._fire_machine_events(data)
        return data

    def _fire_machine_events(self, data: EepropertyData) -> None:
        """Émet les fins de cycle et les machines redevenues libres."""
        if self.data is None:
            return

        for event in detect_machine_events(self.data.machines, data.machines):
            machine = event.machine
            self.hass.bus.async_fire(
                event.event_type,
                {
                    "machine": machine.name,
                    "machine_type": machine.machine_type,
                    "number": machine.number,
                    "room": machine.room,
                    "cost_per_cycle": machine.cost_per_cycle,
                    "status": machine.status,
                },
            )
            _LOGGER.debug("Événement %s : %s", event.event_type, machine.name)
