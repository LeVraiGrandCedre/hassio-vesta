import asyncio

import pytest

from eeproperty.api import EepropertyClient, EepropertyConnectionError


class TimeoutResponse:
    status = 200

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return None

    def raise_for_status(self):
        return None

    async def json(self, content_type=None):
        raise asyncio.TimeoutError


class TimeoutSession:
    def request(self, *args, **kwargs):
        return TimeoutResponse()


def test_response_body_timeout_is_a_domain_error():
    client = EepropertyClient(TimeoutSession(), "CODE", "1234")

    async def run():
        with pytest.raises(EepropertyConnectionError):
            await client._request("GET", "https://example.test")

    asyncio.run(run())
