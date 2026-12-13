import asyncio

import pytest
from eeproperty.api import (
    Eeproperty2FARequired,
    EepropertyAuthError,
    EepropertyClient,
)


class FakeResponse:
    def __init__(self, status, payload):
        self.status = status
        self._payload = payload

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return None

    def raise_for_status(self):
        return None

    async def json(self, content_type=None):
        return self._payload


class ScriptedSession:
    """Rejoue des réponses dans l'ordre et mémorise les requêtes."""

    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = []

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs.get("headers", {}).get("X-Token")))
        status, payload = self._responses.pop(0)
        return FakeResponse(status, payload)


def run(coro):
    return asyncio.run(coro)


def test_login_stores_token_and_uses_it():
    session = ScriptedSession([(200, {"token": "t1"}), (200, {"ok": True})])
    client = EepropertyClient(session, "abc", "1234")

    result = run(client._get_with_relogin("https://example.test/data"))

    assert result == {"ok": True}
    assert session.calls[0][0] == "POST"
    assert session.calls[1][2] == "t1"


def test_expired_token_triggers_one_relogin():
    session = ScriptedSession(
        [
            (200, {"token": "old"}),
            (401, {}),
            (200, {"token": "new"}),
            (200, {"ok": True}),
        ]
    )
    client = EepropertyClient(session, "abc", "1234")

    result = run(client._get_with_relogin("https://example.test/data"))

    assert result == {"ok": True}
    assert session.calls[-1][2] == "new"


def test_second_401_after_relogin_is_an_auth_error():
    session = ScriptedSession(
        [
            (200, {"token": "old"}),
            (401, {}),
            (200, {"token": "new"}),
            (401, {}),
        ]
    )
    client = EepropertyClient(session, "abc", "1234")

    with pytest.raises(EepropertyAuthError):
        run(client._get_with_relogin("https://example.test/data"))


def test_login_without_token_but_with_user_id_means_2fa():
    session = ScriptedSession([(200, {"userId": 42})])
    client = EepropertyClient(session, "abc", "1234")

    with pytest.raises(Eeproperty2FARequired):
        run(client.async_login())


def test_login_without_token_or_user_id_is_an_auth_error():
    session = ScriptedSession([(200, {})])
    client = EepropertyClient(session, "abc", "1234")

    with pytest.raises(EepropertyAuthError):
        run(client.async_login())
