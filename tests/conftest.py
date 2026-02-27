# tests/conftest.py
import pytest
import sqlite3
from src.bienstar.db.connection import apply_schema


@pytest.fixture
def db():
    """
    BD SQLite en memoria, schema completo, datos mínimos para los tests.
    Se crea y destruye por cada test — aislamiento total garantizado.

    Personas registradas:
        RUT 12345678-9  → empleado ACTIVO (Juan Pérez)
        RUT 98765432-1  → hijo elegible de Juan Pérez (Pedro, 2012, activo)
        RUT 11111111-1  → empleado INACTIVO (Ana Gómez)
        RUT 22222222-2  → hijo de Ana Gómez (Luis, 2013, inactivo por empleado)
        RUT 33333333-3  → hijo MAYOR DE 14 de Juan Pérez (Carlos, 2005, no elegible por edad)
    """
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    apply_schema(conn)

    conn.executescript("""
        -- ----------------------------------------------------------------
        -- Empleado ACTIVO: Juan Pérez
        -- ----------------------------------------------------------------
        INSERT INTO persona (
            per_id, per_rut, per_nombre, per_fecha_nac,
            per_sexo, per_salud, per_direccion, per_comuna
        ) VALUES (
            1, '12345678-9', 'JUAN PÉREZ', '1975-03-20',
            'MASCULINO', 'FONASA', NULL, NULL
        );
        INSERT INTO empleado (
            emp_id, per_id, emp_tipo_contrato,
            emp_fecha_inicio, emp_activo, emp_fecha_baja
        ) VALUES (
            1, 1, 'PLANTA', '2010-01-01', 1, NULL
        );

        -- ----------------------------------------------------------------
        -- Hijo ELEGIBLE de Juan Pérez
        -- RN-MVP-05: edad <= 14, empleado activo
        -- Nacido 2012 → ~12 años en 2024 → elegible
        -- ----------------------------------------------------------------
        INSERT INTO persona (
            per_id, per_rut, per_nombre, per_fecha_nac,
            per_sexo, per_salud, per_direccion, per_comuna
        ) VALUES (
            2, '98765432-1', 'PEDRO PÉREZ', '2012-03-10',
            'MASCULINO', NULL, NULL, NULL
        );
        INSERT INTO hijo (hij_id, emp_id, per_id) VALUES (1, 1, 2);

        -- ----------------------------------------------------------------
        -- Hijo MAYOR DE 14 de Juan Pérez
        -- RN-MVP-05: edad > 14 → NO elegible aunque empleado esté activo
        -- Nacido 2005 → ~19 años en 2024 → no elegible
        -- ----------------------------------------------------------------
        INSERT INTO persona (
            per_id, per_rut, per_nombre, per_fecha_nac,
            per_sexo, per_salud, per_direccion, per_comuna
        ) VALUES (
            5, '33333333-3', 'CARLOS PÉREZ', '2005-01-15',
            'MASCULINO', NULL, NULL, NULL
        );
        INSERT INTO hijo (hij_id, emp_id, per_id) VALUES (3, 1, 5);

        -- ----------------------------------------------------------------
        -- Empleado INACTIVO: Ana Gómez
        -- ----------------------------------------------------------------
        INSERT INTO persona (
            per_id, per_rut, per_nombre, per_fecha_nac,
            per_sexo, per_salud, per_direccion, per_comuna
        ) VALUES (
            3, '11111111-1', 'ANA GÓMEZ', '1980-04-20',
            'FEMENINO', 'CONSALUD', NULL, NULL
        );
        INSERT INTO empleado (
            emp_id, per_id, emp_tipo_contrato,
            emp_fecha_inicio, emp_activo, emp_fecha_baja
        ) VALUES (
            2, 3, 'CONTRATA', '2015-03-01', 0, '2023-12-31'
        );

        -- ----------------------------------------------------------------
        -- Hijo de empleado INACTIVO
        -- RN-MVP-11: aunque tiene edad válida, empleado inactivo → no elegible
        -- Nacido 2013 → ~11 años en 2024
        -- ----------------------------------------------------------------
        INSERT INTO persona (
            per_id, per_rut, per_nombre, per_fecha_nac,
            per_sexo, per_salud, per_direccion, per_comuna
        ) VALUES (
            4, '22222222-2', 'LUIS GÓMEZ', '2013-07-01',
            'MASCULINO', NULL, NULL, NULL
        );
        INSERT INTO hijo (hij_id, emp_id, per_id) VALUES (2, 2, 4);
    """)

    yield conn
    conn.close()