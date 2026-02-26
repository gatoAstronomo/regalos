# db/connection.py

import sqlite3
from pathlib import Path
from src.bienstar.core.validaciones import es_rut_valido_sqlite
from src.bienstar.db.schema import Schema
from src.bienstar import config  # ← config.py ya existe en tu estructura


def _configurar_conexion(conn: sqlite3.Connection) -> sqlite3.Connection:
    """Aplica configuración común a cualquier conexión."""
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.create_function("es_rut_valido", 1, es_rut_valido_sqlite)
    return conn


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    """
    Retorna conexión configurada. Si no se pasa db_path usa config.DB_PATH.
    Usar como context manager garantiza commit/rollback atómico:

        with get_connection() as conn:
            conn.execute(...)   # ← COMMIT al salir, ROLLBACK en excepción
    """
    path = db_path or config.DB_PATH
    conn = sqlite3.connect(path)
    return _configurar_conexion(conn)


def get_test_connection() -> sqlite3.Connection:
    """
    Conexión en memoria para tests. Schema aplicado automáticamente.
    No requiere cleanup de archivos.
    """
    conn = sqlite3.connect(":memory:")
    _configurar_conexion(conn)
    apply_schema(conn)
    return conn


def apply_schema(conn: sqlite3.Connection) -> None:
    """
    Aplica DDL sobre una conexión existente.
    Uso: fixtures de tests, o initialize_db().
    """
    schema = Schema(name="bienestar_mvp", version=1)
    with conn:
        conn.executescript(schema.create_schema)


def initialize_db(db_path: Path | None = None) -> None:
    """
    Crea tablas si no existen. Seguro de llamar múltiples veces.
    Cierra la conexión correctamente incluso si apply_schema falla.
    """
    path = db_path or config.DB_PATH
    conn = get_connection(path)
    try:
        apply_schema(conn)
    finally:
        conn.close()  # ← garantizado incluso en excepción