import sqlite3
from pathlib import Path

from src.bienstar.core.validaciones import es_rut_valido_sqlite
from src.bienstar.db.schema import Schema


def get_connection(db_path: Path) -> sqlite3.Connection:
    """
    Retorna una conexión SQLite configurada con:
      - foreign keys habilitados
      - row_factory para acceso por nombre de columna
      - UDF es_rut_valido registrada para queries ad-hoc (RN-MVP-01)

    La UDF permite escribir:
        SELECT * FROM persona WHERE es_rut_valido(per_rut) = 1
    pero NO puede usarse en CONSTRAINT CHECK del DDL (limitación de SQLite).
    La validación antes del INSERT ocurre en la capa de servicio.
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.create_function("es_rut_valido", 1, es_rut_valido_sqlite)
    return conn


def apply_schema(conn: sqlite3.Connection) -> None:
    """
    Aplica el DDL sobre una conexión existente.
    Uso principal: fixtures de tests con BD en memoria (:memory:).
    """
    schema = Schema(name="bienestar_mvp", version=1)
    with conn:
        conn.executescript(schema.create_schema)


def initialize_db(db_path: Path) -> None:
    """
    Crea las tablas si no existen. Seguro de llamar múltiples veces.
    Uso principal: arranque de la aplicación en producción.
    """
    conn = get_connection(db_path)
    apply_schema(conn)
    conn.close()