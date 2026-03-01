# src/tests/conftest.py
import os
import sqlite3
import pytest
from typing import Callable
from bienstar.db.connection import apply_schema, configurar_conexion

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture                          # scope=function — aislamiento total
def db():
    """BD SQLite en memoria, schema aplicado, sin datos."""
    conn = sqlite3.connect(":memory:")
    conn = configurar_conexion(conn)
    conn = apply_schema(conn)
    yield conn
    conn.close()


@pytest.fixture
def hacer_row():
    """
    Fábrica de sqlite3.Row sintéticos.
    No requiere schema ni tablas reales — útil para read models y mappers.
    """
    conns = []

    def _factory(datos: dict) -> sqlite3.Row:
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conns.append(conn)
        aliases = ", ".join(f'? AS "{k}"' for k in datos.keys())
        return conn.execute(f"SELECT {aliases}", list(datos.values())).fetchone()

    yield _factory

    for conn in conns:
        conn.close()