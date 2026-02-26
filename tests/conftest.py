# tests/conftest.py  ← compartido entre unit e integration
import pytest
import sqlite3
from datetime import date
from src.bienstar.db.connection import apply_schema, get_connection, initialize_db
from pathlib import Path

@pytest.fixture
def db():
    """
    BD SQLite en memoria, schema completo, datos mínimos para los tests.
    Se crea y destruye por cada test — aislamiento total garantizado.
    """
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    apply_schema(conn)

    conn.executescript("""
        -- Persona 1: hijo de empleado activo, edad elegible
        INSERT INTO persona VALUES (1,'12345678-9','Juan Pérez','2012-06-15','MASCULINO',NULL,NULL);
        INSERT INTO empleado VALUES (1,1,'PLANTA','2010-01-01',1,NULL);
        INSERT INTO persona VALUES (2,'98765432-1','Pedro Pérez','2012-03-10','MASCULINO',NULL,NULL);
        INSERT INTO hijo VALUES (1,1,2);

        -- Persona 2: hijo de empleado INACTIVO, misma edad elegible
        INSERT INTO persona VALUES (3,'11111111-1','Ana Gómez','1980-04-20','FEMENINO',NULL,NULL);
        INSERT INTO empleado VALUES (2,3,'CONTRATA','2015-03-01',0,'2023-12-31');
        INSERT INTO persona VALUES (4,'22222222-2','Luis Gómez','2013-07-01','MASCULINO',NULL,NULL);
        INSERT INTO hijo VALUES (2,2,4);
    """)
    yield conn
    conn.close()