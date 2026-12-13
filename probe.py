#!/usr/bin/env python3
"""Test en lecture seule de l'API mobile eeproperty.

N'affiche ni les identifiants, ni le token, ni le contenu de userLabel.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

APP_VERSION = "1.8.2"
LOGIN_API = "https://login.eeproperty.com/api/v3/mobile"
VESTA_API = "https://vesta.eeproperty.com/api/v3/mobile"


def load_env() -> None:
    env_file = Path(__file__).resolve().parent / ".env"
    if not env_file.exists():
        return
    for raw_line in env_file.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def api(method: str, url: str, body: dict | None = None, token: str | None = None) -> dict:
    headers = {
        "Accept": "application/json",
        "Accept-Language": "fr",
        "X-App-Version": APP_VERSION,
    }
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    if token:
        headers["X-Token"] = token
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        try:
            payload = json.load(exc)
        except ValueError:
            payload = {}
        status = payload.get("status", "inconnu")
        message = payload.get("message", exc.reason)
        raise RuntimeError(f"HTTP {exc.code}, statut API {status}: {message}") from None


def main() -> int:
    load_env()
    code = os.environ.get("EEPROPERTY_CODE", "")
    pin = os.environ.get("EEPROPERTY_PIN", "")
    if not code or not pin:
        print("Renseigne EEPROPERTY_CODE et EEPROPERTY_PIN dans le fichier .env.")
        return 2

    try:
        login = api(
            "POST",
            f"{LOGIN_API}/user/login",
            {"code": code.upper(), "pin": pin},
        )
        token = login.get("token")
        if not token:
            if login.get("userId") is not None:
                print("A2F requise pour ce compte : le test automatique s'arrête ici.")
                return 3
            print("Réponse de login sans token ; champs reçus :", sorted(login))
            return 4

        user_payload = api("GET", f"{LOGIN_API}/user/refresh-data", token=token)
        machines_payload = api("GET", f"{VESTA_API}/machines", token=token)
    except RuntimeError as exc:
        print(f"Erreur : {exc}")
        return 1

    user = user_payload.get("user") or {}
    balance = user.get("balance")
    if isinstance(balance, (int, float)):
        print(f"Solde : {balance / 100:.2f} CHF")
    else:
        print("Solde : champ absent")
    print("Services :", json.dumps(user.get("services"), ensure_ascii=False))

    machines = machines_payload.get("machines")
    if not isinstance(machines, list):
        print("Réponse machines inattendue :", sorted(machines_payload))
        return 5

    print(f"\n{len(machines)} machine(s) :")
    for machine in machines:
        sanitized = dict(machine)
        if "userLabel" in sanitized:
            sanitized["userLabel"] = "<présent>"
        print(json.dumps(sanitized, ensure_ascii=False, sort_keys=True))

    print("\nLecture terminée. Aucun identifiant ni token n'a été affiché.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
