# config.py

import os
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
        if sys.platform == "win32":
            return Path.home() / "AppData" / "Roaming" / "bienstar"
        else:
            # Linux / macOS: ~/.local/share/bienstar  (XDG_DATA_HOME)
            xdg = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
            return xdg / "bienstar"
    return Path(__file__).parent.parent.parent

APP_DIR: Path = _resolver_app_dir()
DATA_DIR: Path = APP_DIR / "data"
DB_NAME: str = "bienstar.db"
DB_PATH: Path = DATA_DIR / DB_NAME