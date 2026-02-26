# config.py

import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# RN-MVP-05
# ---------------------------------------------------------------------------
EDAD_MAX_REGALO: int = 14

# ---------------------------------------------------------------------------
# Rutas
# ---------------------------------------------------------------------------
def _resolver_app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path.home() / "AppData" / "Roaming" / "bienstar"
    return Path(__file__).parent.parent.parent

APP_DIR: Path = _resolver_app_dir()
DATA_DIR: Path = APP_DIR / "data"
DB_NAME: str = "bienstar.db"
DB_PATH: Path = DATA_DIR / DB_NAME