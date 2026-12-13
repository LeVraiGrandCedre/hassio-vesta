"""Charge les modules sans exécuter __init__.py (dépendances HA)."""

import sys
import types
from pathlib import Path

COMPONENT_DIR = Path(__file__).parents[1] / "custom_components" / "eeproperty"

package = types.ModuleType("eeproperty")
package.__path__ = [str(COMPONENT_DIR)]
sys.modules.setdefault("eeproperty", package)
