from eeproperty.api import parse_machine
from eeproperty.const import EVENT_MACHINE_AVAILABLE, EVENT_MACHINE_FINISHED
from eeproperty.events import detect_machine_events


def machine(state, user_label=None):
    return parse_machine({
        "number": 1,
        "type": "WASHER",
        "room": None,
        "state": state,
        "userLabel": user_label,
        "costPerCycle": 170,
        "pricing": "TIME",
    })


def test_own_cycle_finishing_emits_finished_event():
    previous = [machine("ACTIVATED", "me")]
    current = [machine("DEACTIVATED")]

    events = detect_machine_events(previous, current)

    assert len(events) == 1
    assert events[0].event_type == EVENT_MACHINE_FINISHED
    assert events[0].machine.name == "Lave-linge 1"


def test_other_person_cycle_finishing_emits_available_event():
    previous = [machine("ACTIVATED")]
    current = [machine("DEACTIVATED")]

    events = detect_machine_events(previous, current)

    assert len(events) == 1
    assert events[0].event_type == EVENT_MACHINE_AVAILABLE
    assert events[0].machine.name == "Lave-linge 1"
