# db/connection.py

import sqlite3
from pathlib import Path
from bienstar.core.rut import es_rut_valido_sqlite
from bienstar.db.schema import Schema
from bienstar import config  # ← config.py ya existe en tu estructura


def configurar_conexion(conn: sqlite3.Connection) -> sqlite3.Connection:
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
    return configurar_conexion(conn)

def apply_schema(conn: sqlite3.Connection) -> sqlite3.Connection:
    """
    Aplica DDL sobre una conexión existente.
    Uso: fixtures de tests, o initialize_db().
    """
    schema = Schema(name="bienestar_mvp", version=1)
    with conn:
        conn.executescript(schema.create_schema)
        _apply_migrations(conn)
    return conn


def _apply_migrations(conn: sqlite3.Connection) -> None:
    """
    Migraciones incrementales para bases de datos existentes.
    Cada ALTER TABLE verifica si la columna ya existe antes de añadirla,
    por lo que es seguro llamar múltiples veces (idempotente).
    """
    # Migración: hij_activo (soft delete de hijos, UC-04c)
    cols_hijo = {row[1] for row in conn.execute("PRAGMA table_info(hijo)")}
    if "hij_activo" not in cols_hijo:
        conn.execute(
            "ALTER TABLE hijo ADD COLUMN hij_activo BOOLEAN DEFAULT 1 NOT NULL"
        )

    # Migración: per_salud en persona
    cols_persona = {row[1] for row in conn.execute("PRAGMA table_info(persona)")}
    if "per_salud" not in cols_persona:
        conn.execute("ALTER TABLE persona ADD COLUMN per_salud TEXT NULL")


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