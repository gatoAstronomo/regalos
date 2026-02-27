# tests/conftest.py
# tests/conftest.py  ← raíz: solo infraestructura pura, sin datos de negocio
import pytest
import sqlite3
from src.bienstar.db.connection import apply_schema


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
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    apply_schema(conn)
    yield conn
    conn.close()


@pytest.fixture
def hacer_row():
    """
    Fábrica de sqlite3.Row sintéticos desde dict.
    Para tests de read models que no necesitan BD real.

    Uso:
        def test_algo(hacer_row):
            row = hacer_row({"per_rut": "12345678-9", "edad_actual": 12})
            modelo = MiModelo.desde_row(row)
    """
    def _hacer(datos: dict) -> sqlite3.Row:
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        columnas     = ", ".join(f'"{k}"' for k in datos.keys())
        placeholders = ", ".join("?" * len(datos))
        row = conn.execute(
            f"SELECT {columnas} FROM (SELECT {placeholders})",
            list(datos.values())
        ).fetchone()
        conn.close()
        return row
    return _hacer