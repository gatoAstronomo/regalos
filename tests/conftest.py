import pytest
import sqlite3
from src.bienstar.db.connection import apply_schema
from src.bienstar.db.connection import configurar_conexion  # ← función interna reutilizada

# ─────────────────────────────────────────────────────────────────────────────
# INFRAESTRUCTURA BASE
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def db():
    """
    BD SQLite en memoria con schema completo aplicado.
    SIN datos — cada test o fixture de datos agrega lo que necesita.
    Scope: function (default) — aislamiento total entre tests.
    """
    conn = sqlite3.connect(":memory:")  # ":memory:" o un path temporal
    conn = configurar_conexion(conn)
    conn = apply_schema(conn)
    yield conn
    conn.close()

@pytest.fixture
def hacer_row():
    """
    Fábrica de sqlite3.Row sintéticos desde dict.
    Para tests de read models que no necesitan BD real.
    """
    def _hacer(datos: dict) -> sqlite3.Row:
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        # Cada key se convierte en alias: ? AS "per_rut", ? AS "per_nombre", ...
        columnas_con_alias = ", ".join(f'? AS "{k}"' for k in datos.keys())
        row = conn.execute(
            f"SELECT {columnas_con_alias}",
            list(datos.values())
        ).fetchone()
        conn.close()
        return row
    return _hacer