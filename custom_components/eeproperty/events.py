"""Transitions de machines, indépendantes de Home Assistant."""

from __future__ import annotations

from dataclasses import dataclass

from .api import Machine
from .const import (
    EVENT_MACHINE_AVAILABLE,
    EVENT_MACHINE_FINISHED,
    STATUS_FREE,
    STATUS_OTHER,
    STATUS_OWN,
)


@dataclass(slots=True)
class MachineEvent:
    """Un événement à émettre sur le bus HA."""

    event_type: str
    machine: Machine


def detect_machine_events(
    previous: list[Machine], current: list[Machine]
) -> list[MachineEvent]:
    """Détecte les fins de cycle de l'utilisateur."""
    old_machines = {machine.key: machine for machine in previous}
    events: list[MachineEvent] = []
    for machine in current:
        old = old_machines.get(machine.key)
        if old is None:
            continue
        if old.status == STATUS_OWN and machine.status in (STATUS_FREE, STATUS_OTHER):
            events.append(MachineEvent(EVENT_MACHINE_FINISHED, machine))
        elif old.status == STATUS_OTHER and machine.status == STATUS_FREE:
            events.append(MachineEvent(EVENT_MACHINE_AVAILABLE, machine))
    return events
