"""Capteurs eeproperty."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .api import latest_use, monthly_summary
from .const import (
    DOMAIN,
    MACHINE_ICONS,
    MACHINE_STATUSES,
    NAME,
    STATUS_OWN,
)
from .coordinator import EepropertyCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Ajoute le solde puis une entité par machine."""
    coordinator: EepropertyCoordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def async_add_new_machines() -> None:
        new_entities = []
        for machine in coordinator.data.machines:
            if machine.key in known:
                continue
            known.add(machine.key)
            new_entities.append(MachineSensor(coordinator, machine.key))
        if new_entities:
            async_add_entities(new_entities)

    async_add_entities([
        BalanceSensor(coordinator),
        LastCycleSensor(coordinator),
        MonthlyCostSensor(coordinator),
        MonthlyCyclesSensor(coordinator),
    ])
    async_add_new_machines()
    entry.async_on_unload(coordinator.async_add_listener(async_add_new_machines))


class EepropertyBaseEntity(CoordinatorEntity[EepropertyCoordinator]):
    """Base commune avec le même appareil HA."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: EepropertyCoordinator) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=NAME,
            manufacturer="eeproperty SA",
            model="Vesta",
            configuration_url="https://login.eeproperty.com",
        )


class BalanceSensor(EepropertyBaseEntity, SensorEntity):
    """Solde du compte en CHF."""

    _attr_name = "Solde"
    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_native_unit_of_measurement = "CHF"
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:wallet"

    def __init__(self, coordinator: EepropertyCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_balance"

    @property
    def native_value(self) -> float | None:
        balance = self.coordinator.data.balance_cents
        return round(balance / 100, 2) if balance is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"services": self.coordinator.data.services}


class MachineSensor(EepropertyBaseEntity, SensorEntity):
    """État d'une machine Vesta.

    libre      : disponible
    vous       : votre cycle est en cours
    autre      : occupée par un autre résident
    indisponible / erreur : hors service
    """

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = MACHINE_STATUSES
    _attr_should_poll = False

    def __init__(self, coordinator: EepropertyCoordinator, machine_key: str) -> None:
        super().__init__(coordinator)
        self._machine_key = machine_key
        machine = self._machine
        self._attr_unique_id = (
            f"{coordinator.config_entry.entry_id}_machine_{machine_key}"
        )
        self._attr_name = machine.name if machine else machine_key
        self._attr_icon = (
            MACHINE_ICONS.get(machine.machine_type, "mdi:washing-machine")
            if machine
            else "mdi:washing-machine"
        )

    @property
    def _machine(self):
        for machine in self.coordinator.data.machines:
            if machine.key == self._machine_key:
                return machine
        return None

    @property
    def available(self) -> bool:
        return super().available and self._machine is not None

    @property
    def native_value(self) -> str | None:
        machine = self._machine
        return machine.status if machine else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        machine = self._machine
        if machine is None:
            return {}
        return {
            "machine_type": machine.machine_type,
            "room": machine.room,
            "number": machine.number,
            "remaining_time": machine.remaining_time,
            "cost_per_cycle": (
                round(machine.cost_per_cycle / 100, 2)
                if isinstance(machine.cost_per_cycle, (int, float))
                else machine.cost_per_cycle
            ),
            "pricing": machine.pricing,
            "raw_state": machine.state,
            "is_mine": machine.status == STATUS_OWN,
        }


class LastCycleSensor(EepropertyBaseEntity, SensorEntity):
    """Dernière utilisation d'une machine."""

    _attr_name = "Dernier cycle"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:history"

    def __init__(self, coordinator: EepropertyCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_last_cycle"

    @property
    def _activity(self):
        return latest_use(self.coordinator.data.activities)

    @property
    def native_value(self) -> datetime | None:
        activity = self._activity
        return activity.date if activity else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        activity = self._activity
        if activity is None:
            return {}
        return {
            "machine": activity.machine,
            "activity": activity.activity,
            "duration_seconds": activity.duration,
            "duration_minutes": (
                round(activity.duration / 60, 1)
                if activity.duration is not None
                else None
            ),
            "cost_chf": (
                round(activity.cost_cents / 100, 2)
                if activity.cost_cents is not None
                else None
            ),
            "balance_after_chf": (
                round(activity.balance_cents / 100, 2)
                if activity.balance_cents is not None
                else None
            ),
        }


class MonthlySummarySensor(EepropertyBaseEntity, SensorEntity):
    """Base des capteurs calculés sur le mois courant."""

    def __init__(self, coordinator: EepropertyCoordinator, suffix: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{suffix}"

    @property
    def _summary(self):
        return monthly_summary(self.coordinator.data.activities, dt_util.now())


class MonthlyCostSensor(MonthlySummarySensor):
    """Coût total des cycles du mois courant."""

    _attr_name = "Coût buanderie ce mois"
    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_native_unit_of_measurement = "CHF"
    _attr_suggested_display_precision = 2
    _attr_icon = "mdi:cash-multiple"

    def __init__(self, coordinator: EepropertyCoordinator) -> None:
        super().__init__(coordinator, "monthly_cost")

    @property
    def native_value(self) -> float:
        return round(self._summary.cost_cents / 100, 2)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        now = dt_util.now()
        return {
            "cycle_count": self._summary.cycle_count,
            "month": now.strftime("%Y-%m"),
        }


class MonthlyCyclesSensor(MonthlySummarySensor):
    """Nombre de cycles du mois courant."""

    _attr_name = "Cycles buanderie ce mois"
    _attr_native_unit_of_measurement = "cycles"
    _attr_icon = "mdi:counter"

    def __init__(self, coordinator: EepropertyCoordinator) -> None:
        super().__init__(coordinator, "monthly_cycles")

    @property
    def native_value(self) -> int:
        return self._summary.cycle_count

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"cost_chf": round(self._summary.cost_cents / 100, 2)}
