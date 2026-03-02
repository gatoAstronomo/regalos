# tests/unit/conftest.py  ← fixtures de datos para unit tests
import sqlite3
import pytest

# ─────────────────────────────────────────────────────────────────────────────
# FIXTURES DE DATOS — componibles, cada uno agrega su capa
# Dependen del fixture `db` del conftest raíz (pytest lo resuelve solo)
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def db_con_empleados(db):
    """
    Agrega el set base de empleados y personas sobre la BD vacía.

    Personas registradas:
        123456785 → Juan Pérez, empleado ACTIVO,  PLANTA,   FONASA
        111111111 → Ana Gómez,  empleado INACTIVO, CONTRATA, CONSALUD
    """
    db.executescript("""
        INSERT INTO persona (
            per_id, per_rut, per_nombre, per_fecha_nac,
            per_sexo, per_salud, per_direccion, per_comuna
        ) VALUES
            (1, '123456785', 'JUAN PÉREZ', '1975-03-20',
             'MASCULINO', 'FONASA',    NULL, NULL),
            (3, '111111111', 'ANA GÓMEZ', '1980-04-20',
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
        987654325 → Pedro Pérez, 2012, hijo de Juan (emp activo)  → ELEGIBLE
        222222222 → Luis Gómez,  2013, hijo de Ana  (emp inactivo) → NO elegible
        333333333 → Carlos Pérez,2005, hijo de Juan (>14 años)    → NO elegible
    """
    db_con_empleados.executescript("""
        INSERT INTO persona (
            per_id, per_rut, per_nombre, per_fecha_nac,
            per_sexo, per_salud, per_direccion, per_comuna
        ) VALUES
            (2, '987654325', 'PEDRO PÉREZ',  '2012-03-10', 'MASCULINO', NULL, NULL, NULL),
            (4, '222222222', 'LUIS GÓMEZ',   '2013-07-01', 'MASCULINO', NULL, NULL, NULL),
            (5, '333333333', 'CARLOS PÉREZ', '2005-01-15', 'MASCULINO', NULL, NULL, NULL);

        INSERT INTO hijo (hij_id, emp_id, per_id) VALUES
            (1, 1, 2),
            (2, 2, 4),
            (3, 1, 5);
    """)
    yield db_con_empleados


@pytest.fixture
def db_con_hijo_limite_edad(db_con_hijos):
    """
    Extiende db_con_hijos con un hijo que cumple exactamente 15 años
    en el año de proceso (2026), para testear el límite de elegibilidad.

    Hijo adicional:
        666000001 → Sofía Pérez, nac 2011-06-01, hijo de Juan (emp activo)
                    → cumple 15 al 31-dic-2026 → NO elegible (RF-MVP-04)
    """
    db_con_hijos.executescript("""
        INSERT INTO persona (
            per_id, per_rut, per_nombre, per_fecha_nac,
            per_sexo, per_salud, per_direccion, per_comuna
        ) VALUES
            (6, '666000005', 'SOFÍA PÉREZ', '2011-06-01', 'FEMENINO', NULL, NULL, NULL);

        INSERT INTO hijo (hij_id, emp_id, per_id) VALUES
            (4, 1, 6);
    """)
    yield db_con_hijos


@pytest.fixture
def db_con_cargas(db_con_empleados):
    """
    Agrega cargas familiares sobre la capa de empleados.
    Independiente de db_con_hijos — una carga no es un hijo navidad.

    Cargas registradas:
        per_id=6, RUT 444444444 → María Pérez, cónyuge de Juan, vigente
        per_id=7, RUT 555555555 → Rosa Gómez,  hija de Ana,     terminada 2023
    """
    db_con_empleados.executescript("""
        INSERT INTO persona (
            per_id, per_rut, per_nombre, per_fecha_nac,
            per_sexo, per_salud, per_direccion, per_comuna
        ) VALUES
            (6, '444444444', 'MARÍA PÉREZ', '1977-08-22', 'FEMENINO', NULL, NULL, NULL),
            (7, '555555555', 'ROSA GÓMEZ',  '2010-11-03', 'FEMENINO', NULL, NULL, NULL);

        INSERT INTO carga_familiar (
            cf_id, emp_id, per_id, cf_tipo_relacion,
            cf_fecha_inicio, cf_fecha_termino, cf_condicion_especial
        ) VALUES
            (1, 1, 6, 'CONYUGE',  '2005-06-01', NULL,         NULL),
            (2, 2, 7, 'HIJO',     '2011-01-01', '2023-12-31', NULL);
    """)
    yield db_con_empleados