# tests/unit/conftest.py  ← fixtures de datos para unit tests
import sqlite3
import pytest


# ─────────────────────────────────────────────────────────────────────────────
# FIXTURES DE DATOS — componibles, cada uno agrega su capa
# Dependen del fixture `db` del conftest raíz (pytest lo resuelve solo)
# ─────────────────────────────────────────────────────────────────────────────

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

@pytest.fixture
def db_con_empleados(db):
    """
    Agrega el set base de empleados y personas sobre la BD vacía.

    Personas registradas:
        12345678-5 → Juan Pérez, empleado ACTIVO,  PLANTA,   FONASA
        11111111-1 → Ana Gómez,  empleado INACTIVO, CONTRATA, CONSALUD
    """
    db.executescript("""
        INSERT INTO persona (
            per_id, per_rut, per_nombre, per_fecha_nac,
            per_sexo, per_salud, per_direccion, per_comuna
        ) VALUES
            (1, '12345678-5', 'JUAN PÉREZ', '1975-03-20',
             'MASCULINO', 'FONASA',    NULL, NULL),
            (3, '11111111-1', 'ANA GÓMEZ', '1980-04-20',
             'FEMENINO',  'CONSALUD',  NULL, NULL);

        INSERT INTO empleado (
            emp_id, per_id, emp_tipo_contrato,
            emp_fecha_inicio, emp_activo, emp_fecha_baja
        ) VALUES
            (1, 1, 'PLANTA',    '2010-01-01', 1, NULL),
            (2, 3, 'CONTRATA',  '2015-03-01', 0, '2023-12-31');
    """)
    yield db


@pytest.fixture
def db_con_hijos(db_con_empleados):
    """
    Agrega hijos sobre la capa de empleados.
    Depende de db_con_empleados — pytest compone la cadena automáticamente.

    Hijos registrados:
        98765432-5 → Pedro Pérez, 2012, hijo de Juan (emp activo)  → ELEGIBLE
        22222222-2 → Luis Gómez,  2013, hijo de Ana  (emp inactivo) → NO elegible
        33333333-3 → Carlos Pérez,2005, hijo de Juan (>14 años)    → NO elegible
    """
    db_con_empleados.executescript("""
        INSERT INTO persona (
            per_id, per_rut, per_nombre, per_fecha_nac,
            per_sexo, per_salud, per_direccion, per_comuna
        ) VALUES
            (2, '98765432-5', 'PEDRO PÉREZ',  '2012-03-10', 'MASCULINO', NULL, NULL, NULL),
            (4, '22222222-2', 'LUIS GÓMEZ',   '2013-07-01', 'MASCULINO', NULL, NULL, NULL),
            (5, '33333333-3', 'CARLOS PÉREZ', '2005-01-15', 'MASCULINO', NULL, NULL, NULL);

        INSERT INTO hijo (hij_id, emp_id, per_id) VALUES
            (1, 1, 2),
            (2, 2, 4),
            (3, 1, 5);
    """)
    yield db_con_empleados


@pytest.fixture
def db_con_cargas(db_con_empleados):
    """
    Agrega cargas familiares sobre la capa de empleados.
    Independiente de db_con_hijos — una carga no es un hijo navidad.

    Cargas registradas:
        per_id=6, RUT 44444444-4 → María Pérez, cónyuge de Juan, vigente
        per_id=7, RUT 55555555-5 → Rosa Gómez,  hija de Ana,     terminada 2023
    """
    db_con_empleados.executescript("""
        INSERT INTO persona (
            per_id, per_rut, per_nombre, per_fecha_nac,
            per_sexo, per_salud, per_direccion, per_comuna
        ) VALUES
            (6, '44444444-4', 'MARÍA PÉREZ', '1977-08-22', 'FEMENINO', NULL, NULL, NULL),
            (7, '55555555-5', 'ROSA GÓMEZ',  '2010-11-03', 'FEMENINO', NULL, NULL, NULL);

        INSERT INTO carga_familiar (
            cf_id, emp_id, per_id, cf_tipo_relacion,
            cf_fecha_inicio, cf_fecha_termino, cf_condicion_especial
        ) VALUES
            (1, 1, 6, 'CONYUGE',  '2005-06-01', NULL,         NULL),
            (2, 2, 7, 'HIJO',     '2011-01-01', '2023-12-31', NULL);
    """)
    yield db_con_empleados