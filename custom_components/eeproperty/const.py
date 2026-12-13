"""Constantes de l'intégration eeproperty."""

from datetime import timedelta

DOMAIN = "eeproperty"
NAME = "eeproperty"
VERSION = "0.2.0"

CONF_CODE = "code"
CONF_PIN = "pin"

LOGIN_API = "https://login.eeproperty.com/api/v3/mobile"
VESTA_API = "https://vesta.eeproperty.com/api/v3/mobile"
APP_VERSION = "1.8.2"

DEFAULT_UPDATE_INTERVAL = timedelta(seconds=60)
REQUEST_TIMEOUT = 20

EVENT_MACHINE_FINISHED = f"{DOMAIN}_machine_finished"
EVENT_MACHINE_AVAILABLE = f"{DOMAIN}_machine_available"

STATUS_FREE = "libre"
STATUS_OWN = "vous"
STATUS_OTHER = "autre"
STATUS_UNAVAILABLE = "indisponible"
STATUS_ERROR = "erreur"

MACHINE_STATUSES = [
    STATUS_FREE,
    STATUS_OWN,
    STATUS_OTHER,
    STATUS_UNAVAILABLE,
    STATUS_ERROR,
]

MACHINE_TYPE_NAMES = {
    "WASHER": "Lave-linge",
    "DRYER": "Sèche-linge",
    "WASHERDRYER": "Lave-linge séchant",
    "DRYINGROOM": "Séchoir",
    "UNKNOWN": "Machine",
}

MACHINE_ICONS = {
    "WASHER": "mdi:washing-machine",
    "DRYER": "mdi:tumble-dryer",
    "WASHERDRYER": "mdi:washing-machine",
    "DRYINGROOM": "mdi:hanger",
    "UNKNOWN": "mdi:washing-machine",
}
