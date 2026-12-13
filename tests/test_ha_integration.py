"""Tests dans un vrai Home Assistant (config flow, reauth, capteurs, événements).

Nécessite pytest-homeassistant-custom-component ; ignorés sinon.
"""

import pytest

pytest.importorskip("pytest_homeassistant_custom_component")

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
)

from custom_components.eeproperty.const import (
    CONF_CODE,
    CONF_PIN,
    DOMAIN,
    EVENT_MACHINE_FINISHED,
)

LOGIN = "https://login.eeproperty.com/api/v3/mobile/user/login"
REFRESH = "https://login.eeproperty.com/api/v3/mobile/user/refresh-data"
MACHINES = "https://vesta.eeproperty.com/api/v3/mobile/machines"
USES = "https://vesta.eeproperty.com/api/v3/mobile/uses"


@pytest.fixture(autouse=True)
def _enable_custom_integrations(enable_custom_integrations):
    """Active le chargement de custom_components/ dans les tests."""


def machine(state, user_label=""):
    return {
        "number": 1,
        "type": "WASHER",
        "room": None,
        "state": state,
        "userLabel": user_label,
        "costPerCycle": 170,
        "pricing": "TIME",
    }


def mock_api(aioclient_mock, *, machines=None, login=None, login_status=200):
    aioclient_mock.clear_requests()
    aioclient_mock.post(
        LOGIN, json=login or {"token": "tok"}, status=login_status
    )
    aioclient_mock.get(
        REFRESH,
        json={"user": {"balance": 1000, "services": {"vesta": True}}},
    )
    aioclient_mock.get(
        MACHINES, json={"machines": machines or [machine("DEACTIVATED")]}
    )
    aioclient_mock.get(
        USES,
        json={
            "activities": [
                {
                    "date": "2026-12-01T10:00:00.000",
                    "command": "1",
                    "activity": "Utilisation",
                    "machine": "Lave-linge 1",
                    "duration": 1800,
                    "cost": 170,
                    "balance": 1000,
                }
            ]
        },
    )


def make_entry(pin="1234"):
    return MockConfigEntry(
        domain=DOMAIN,
        data={CONF_CODE: "ABC", CONF_PIN: pin},
        unique_id="existing",
        title="eeproperty",
    )


async def test_user_flow_creates_entry(hass: HomeAssistant, aioclient_mock):
    mock_api(aioclient_mock)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_CODE: " abc ", CONF_PIN: "1234"}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_CODE: "ABC", CONF_PIN: "1234"}


@pytest.mark.parametrize(
    ("login", "status", "error"),
    [
        ({"userId": 42}, 200, "2fa"),
        ({}, 401, "auth"),
        ({}, 500, "cannot_connect"),
    ],
)
async def test_user_flow_errors(
    hass: HomeAssistant, aioclient_mock, login, status, error
):
    mock_api(aioclient_mock, login=login, login_status=status)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_CODE: "ABC", CONF_PIN: "1234"}
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}


async def test_setup_creates_sensors(hass: HomeAssistant, aioclient_mock):
    mock_api(aioclient_mock)
    entry = make_entry()
    entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("sensor.eeproperty_solde").state == "10.0"
    assert hass.states.get("sensor.eeproperty_lave_linge_1").state == "libre"
    assert hass.states.get("sensor.eeproperty_cycles_buanderie_ce_mois") is not None


async def test_finished_event_is_fired(hass: HomeAssistant, aioclient_mock):
    mock_api(aioclient_mock, machines=[machine("ACTIVATED", "me")])
    entry = make_entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.eeproperty_lave_linge_1").state == "vous"
    events = async_capture_events(hass, EVENT_MACHINE_FINISHED)

    mock_api(aioclient_mock, machines=[machine("DEACTIVATED")])
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()

    assert len(events) == 1
    assert events[0].data["machine"] == "Lave-linge 1"
    assert hass.states.get("sensor.eeproperty_lave_linge_1").state == "libre"


async def test_refused_credentials_start_reauth(hass: HomeAssistant, aioclient_mock):
    mock_api(aioclient_mock, login_status=401)
    entry = make_entry()
    entry.add_to_hass(hass)

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [flow["context"]["source"] for flow in flows] == ["reauth"]


async def test_reauth_updates_pin(hass: HomeAssistant, aioclient_mock):
    mock_api(aioclient_mock, login_status=401)
    entry = make_entry(pin="0000")
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_PIN: "9999"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "auth"}

    mock_api(aioclient_mock)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_PIN: "9999"}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_PIN] == "9999"
    assert entry.state is ConfigEntryState.LOADED
