"""Client de l'API mobile privée eeproperty."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import aiohttp

from .const import (
    APP_VERSION,
    LOGIN_API,
    MACHINE_TYPE_NAMES,
    REQUEST_TIMEOUT,
    STATUS_ERROR,
    STATUS_FREE,
    STATUS_OTHER,
    STATUS_OWN,
    STATUS_UNAVAILABLE,
    VESTA_API,
)


class EepropertyError(Exception):
    """Erreur générale de l'API eeproperty."""


class EepropertyAuthError(EepropertyError):
    """Identifiants refusés ou token invalide."""


class Eeproperty2FARequired(EepropertyError):
    """Le compte exige un code de sécurité supplémentaire."""


class EepropertyConnectionError(EepropertyError):
    """Erreur réseau ou réponse inattendue."""


@dataclass(slots=True)
class Machine:
    """Une machine Vesta."""

    key: str
    number: Any
    machine_type: str
    room: str | None
    state: str
    user_label: str | None
    status: str
    cost_per_cycle: Any = None
    pricing: str | None = None
    remaining_time: Any = None
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def name(self) -> str:
        type_name = MACHINE_TYPE_NAMES.get(self.machine_type, self.machine_type.title())
        room = f"{self.room} " if self.room else ""
        return f"{room}{type_name} {self.number}".strip()


@dataclass(slots=True)
class LaundryActivity:
    """Une ligne de l'historique Vesta."""

    date: datetime
    command: str
    activity: str
    machine: str | None
    duration: int | None
    cost_cents: float | int | None
    balance_cents: float | int | None
    raw: dict[str, Any] = field(default_factory=dict)


def parse_activity_date(value: Any) -> datetime:
    """Parse une date API, naïve et locale chez eeproperty."""
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, ZoneInfo("Europe/Zurich"))
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=ZoneInfo("Europe/Zurich"))
    return parsed.astimezone(ZoneInfo("Europe/Zurich"))


def parse_activity(raw: dict[str, Any]) -> LaundryActivity:
    """Construit une activité depuis la réponse /uses."""
    duration = raw.get("duration")
    cost = raw.get("cost")
    balance = raw.get("balance")
    return LaundryActivity(
        date=parse_activity_date(raw["date"]),
        command=str(raw.get("command") or ""),
        activity=str(raw.get("activity") or ""),
        machine=raw.get("machine"),
        duration=int(duration) if isinstance(duration, (int, float)) else None,
        cost_cents=cost if isinstance(cost, (int, float)) else None,
        balance_cents=balance if isinstance(balance, (int, float)) else None,
        raw=raw,
    )


@dataclass(slots=True)
class MonthlySummary:
    """Synthèse des cycles du mois courant."""

    cost_cents: float | int
    cycle_count: int


def monthly_summary(
    activities: list[LaundryActivity], now: datetime
) -> MonthlySummary:
    """Additionne les cycles du mois courant, dans le fuseau de `now`.

    Seules les utilisations réelles (`command == "1"`) comptent, pour le coût
    comme pour le nombre de cycles.
    """
    local_now = now.astimezone(ZoneInfo("Europe/Zurich"))
    cycles = [
        activity
        for activity in activities
        if activity.command == "1"
        and activity.date.year == local_now.year
        and activity.date.month == local_now.month
    ]
    return MonthlySummary(
        cost_cents=sum(activity.cost_cents or 0 for activity in cycles),
        cycle_count=len(cycles),
    )


def latest_use(activities: list[LaundryActivity]) -> LaundryActivity | None:
    """Retourne la dernière utilisation réelle d'une machine."""
    return max(
        (activity for activity in activities if activity.command == "1"),
        key=lambda activity: activity.date,
        default=None,
    )


@dataclass(slots=True)
class EepropertyData:
    """Instantané des données du compte."""

    balance_cents: float | int | None
    services: dict[str, Any]
    machines: list[Machine]
    activities: list[LaundryActivity] = field(default_factory=list)


def classify_machine(state: str | None, user_label: str | None) -> str:
    """Traduit l'état brut de l'app en état exploitable par HA."""
    if state == "ACTIVATED":
        return STATUS_OWN if user_label else STATUS_OTHER
    if state in ("DEACTIVATED", "OUTDATED", "UNDEFINED"):
        return STATUS_FREE
    if state == "ERROR":
        return STATUS_ERROR
    return STATUS_UNAVAILABLE


def parse_machine(raw: dict[str, Any]) -> Machine:
    """Construit une Machine depuis la réponse /machines."""
    machine_type = str(raw.get("type") or "UNKNOWN")
    room = raw.get("room")
    number = raw.get("number")
    user_label = raw.get("userLabel")
    if user_label == "":
        user_label = None
    state = raw.get("state")
    key = f"{room or ''}|{machine_type}|{number}"
    return Machine(
        key=key,
        number=number,
        machine_type=machine_type,
        room=room,
        state=str(state or ""),
        user_label=user_label,
        status=classify_machine(state, user_label),
        cost_per_cycle=raw.get("costPerCycle"),
        pricing=raw.get("pricing"),
        remaining_time=raw.get("remainingTime"),
        raw=raw,
    )


class EepropertyClient:
    """Client read-only avec renouvellement automatique du token."""

    def __init__(self, session: aiohttp.ClientSession, code: str, pin: str) -> None:
        self._session = session
        self._code = code
        self._pin = pin
        self._token: str | None = None

    async def _request(
        self,
        method: str,
        url: str,
        *,
        body: dict[str, Any] | None = None,
        token: str | None = None,
    ) -> dict[str, Any]:
        headers = {
            "Accept": "application/json",
            "Accept-Language": "fr",
            "X-App-Version": APP_VERSION,
            "Cache-Control": "no-cache, no-store, must-revalidate",
        }
        if token:
            headers["X-Token"] = token
        try:
            async with self._session.request(
                method,
                url,
                json=body,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT),
            ) as response:
                if response.status == 401:
                    raise EepropertyAuthError("Identifiants ou token refusés")
                response.raise_for_status()
                try:
                    payload = await response.json(content_type=None)
                except ValueError as err:
                    raise EepropertyConnectionError("Réponse non JSON") from err
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise EepropertyConnectionError(str(err)) from err
        if not isinstance(payload, dict):
            raise EepropertyConnectionError("Réponse API inattendue")
        return payload

    async def async_login(self) -> None:
        """Ouvre une session et conserve le token en mémoire."""
        payload = await self._request(
            "POST",
            f"{LOGIN_API}/user/login",
            body={"code": self._code.upper(), "pin": self._pin},
        )
        token = payload.get("token")
        if token:
            self._token = str(token)
            return
        if payload.get("userId") is not None:
            raise Eeproperty2FARequired("Authentification à deux facteurs requise")
        raise EepropertyAuthError("Réponse de login sans token")

    async def _get_with_relogin(self, url: str) -> dict[str, Any]:
        if not self._token:
            await self.async_login()
        try:
            return await self._request("GET", url, token=self._token)
        except EepropertyAuthError:
            await self.async_login()
            return await self._request("GET", url, token=self._token)

    async def async_get_data(self) -> EepropertyData:
        """Lit le compte et les machines Vesta."""
        user_payload = await self._get_with_relogin(f"{LOGIN_API}/user/refresh-data")
        user = user_payload.get("user") or {}
        services = user.get("services") or {}

        machines: list[Machine] = []
        activities: list[LaundryActivity] = []
        if services.get("vesta"):
            machines_payload = await self._get_with_relogin(f"{VESTA_API}/machines")
            machines = [
                parse_machine(raw)
                for raw in machines_payload.get("machines") or []
                if isinstance(raw, dict)
            ]

            history_payload = await self._get_with_relogin(
                f"{VESTA_API}/uses?length=100"
            )
            for raw in history_payload.get("activities") or []:
                if not isinstance(raw, dict):
                    continue
                try:
                    activities.append(parse_activity(raw))
                except (KeyError, TypeError, ValueError):
                    continue

        balance = user.get("balance")
        return EepropertyData(
            balance_cents=balance if isinstance(balance, (int, float)) else None,
            services=services,
            machines=machines,
            activities=activities,
        )
