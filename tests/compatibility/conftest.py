# =============================================================================
# conftest.py — Fixtures compartidas para toda la suite de tests
# =============================================================================
import pytest
import sqlite3
import os
import sys
import tempfile
from pathlib import Path

# Asegurar modo headless para PyQt6 antes de cualquier import
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

# =============================================================================
# FIXTURE: QApplication (singleton por sesión)
# =============================================================================
@pytest.fixture(scope="session")
def qapp():
    """
    QApplication singleton para toda la sesión de tests.
    PyQt6 exige que exista exactamente UNA instancia por proceso.
    scope="session" garantiza que no se cree más de una.
    """
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    yield app


# =============================================================================
# FIXTURE: Base de datos SQLite en memoria (por test)
# =============================================================================
# =============================================================================
# FIXTURE: Base de datos SQLite en memoria (por test)
# =============================================================================
@pytest.fixture
def db_memory():
    """
    Crea una base de datos SQLite en memoria con el esquema del MVP.
    Se destruye automáticamente al finalizar cada test.
    """
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row  # Acceso por nombre de columna
    # CRÍTICO: PRAGMA debe activarse ANTES de crear el schema.
    # SQLite deshabilita FK por defecto para compatibilidad histórica.
    # Sin esto, ON DELETE CASCADE no funciona en ningún test.
    conn.execute("PRAGMA foreign_keys = ON")
    _crear_schema(conn)
    _insertar_datos_prueba(conn)
    yield conn
    conn.close()


# =============================================================================
# FIXTURE: Base de datos SQLite en archivo temporal (por test)
# =============================================================================
@pytest.fixture
def db_file(tmp_path):
    """
    Crea una base de datos SQLite en un archivo temporal.
    Útil para probar persistencia y lectura con pandas.
    """
    db_path = tmp_path / "test_regalos.db"
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    _crear_schema(conn)
    _insertar_datos_prueba(conn)
    conn.commit()
    conn.close()
    yield str(db_path)


# =============================================================================
# FIXTURE: Directorio temporal para archivos Excel
# =============================================================================
@pytest.fixture
def excel_dir(tmp_path):
    """Directorio temporal para archivos .xlsx generados en tests."""
    return tmp_path


# =============================================================================
# Helpers internos
# =============================================================================
def _crear_schema(conn: sqlite3.Connection):
    """Crea el esquema relacional del MVP."""
    conn.executescript("""
        -- -------------------------------------------------------
        -- TABLA: empleados
        -- -------------------------------------------------------
        CREATE TABLE IF NOT EXISTS empleados (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            rut             TEXT NOT NULL UNIQUE,
            nombre          TEXT NOT NULL,
            apellido_p      TEXT NOT NULL,
            apellido_m      TEXT,
            departamento    TEXT NOT NULL,
            cargo           TEXT,
            email           TEXT,
            telefono        TEXT,
            activo          INTEGER NOT NULL DEFAULT 1,
            fecha_ingreso   TEXT NOT NULL  -- formato ISO: YYYY-MM-DD
        );

        -- -------------------------------------------------------
        -- TABLA: hijos
        -- -------------------------------------------------------
        CREATE TABLE IF NOT EXISTS hijos (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            empleado_id     INTEGER NOT NULL,
            nombre          TEXT NOT NULL,
            apellido_p      TEXT NOT NULL,
            apellido_m      TEXT,
            fecha_nacimiento TEXT NOT NULL,  -- YYYY-MM-DD
            rut             TEXT,
            FOREIGN KEY (empleado_id) REFERENCES empleados(id)
                ON DELETE CASCADE
        );

        -- -------------------------------------------------------
        -- TABLA: periodos (año de planificación de regalos)
        -- -------------------------------------------------------
        CREATE TABLE IF NOT EXISTS periodos (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            anio            INTEGER NOT NULL UNIQUE,
            descripcion     TEXT,
            presupuesto     REAL,
            activo          INTEGER NOT NULL DEFAULT 1
        );

        -- -------------------------------------------------------
        -- TABLA: regalos (entrega planificada/realizada)
        -- -------------------------------------------------------
        CREATE TABLE IF NOT EXISTS regalos (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            hijo_id         INTEGER NOT NULL,
            periodo_id      INTEGER NOT NULL,
            descripcion     TEXT,
            valor           REAL,
            entregado       INTEGER NOT NULL DEFAULT 0,
            fecha_entrega   TEXT,  -- YYYY-MM-DD, NULL si no entregado
            receptor        TEXT,  -- Quién firmó/retiró
            -- CASCADE: si se elimina un hijo, sus regalos desaparecen también.
            -- Sin esto, el CASCADE de empleados→hijos falla al llegar aquí.
            FOREIGN KEY (hijo_id)    REFERENCES hijos(id)    ON DELETE CASCADE,
            FOREIGN KEY (periodo_id) REFERENCES periodos(id) ON DELETE RESTRICT,
            UNIQUE (hijo_id, periodo_id)  -- Un regalo por hijo por año
        );
    """)
    conn.commit()


def _insertar_datos_prueba(conn: sqlite3.Connection):
    """Inserta datos de prueba realistas (estilo municipalidad chilena)."""
    conn.executescript("""
        -- Periodo activo
        INSERT INTO periodos (anio, descripcion, presupuesto, activo)
        VALUES (2024, 'Navidad 2024', 500000.00, 1);

        INSERT INTO periodos (anio, descripcion, presupuesto, activo)
        VALUES (2023, 'Navidad 2023', 480000.00, 0);

        -- Empleados
        INSERT INTO empleados (rut, nombre, apellido_p, apellido_m, departamento,
                               cargo, email, activo, fecha_ingreso)
        VALUES
            ('12345678-9', 'María',    'González',  'Pérez',   'Finanzas',
             'Analista',    'mgonzalez@muni.cl',  1, '2018-03-15'),
            ('9876543-2',  'Juan',     'Martínez',  'López',   'Bienestar',
             'Encargado',   'jmartinez@muni.cl',  1, '2015-07-01'),
            ('11111111-1', 'Carmen',   'Rodríguez', 'Silva',   'RRHH',
             'Jefa',        'crodriguez@muni.cl', 1, '2012-01-10'),
            ('22222222-2', 'Pedro',    'Soto',      'Muñoz',   'Obras',
             'Inspector',   'psoto@muni.cl',      1, '2020-09-20'),
            ('33333333-3', 'Valentina','Torres',    NULL,      'Finanzas',
             'Contadora',   'vtorres@muni.cl',    0, '2019-04-05');

        -- Hijos (edades variadas para probar regla de negocio < 14 años)
        INSERT INTO hijos (empleado_id, nombre, apellido_p, apellido_m,
                           fecha_nacimiento, rut)
        VALUES
            -- Hijos de María González (id=1)
            (1, 'Sofía',    'González', 'Rojas',  '2015-06-12', NULL),  -- 8 años → elegible
            (1, 'Matías',   'González', 'Rojas',  '2017-11-30', NULL),  -- 6 años → elegible

            -- Hijos de Juan Martínez (id=2)
            (2, 'Isabella', 'Martínez', 'Castro', '2012-03-22', NULL),  -- 12 años → elegible
            (2, 'Lucas',    'Martínez', 'Castro', '2008-08-15', NULL),  -- 15 años → NO elegible

            -- Hijos de Carmen Rodríguez (id=3)
            (3, 'Emilia',   'Rodríguez','Núñez',  '2020-01-05', NULL),  -- 4 años → elegible
            (3, 'Diego',    'Rodríguez','Núñez',  '2016-07-18', NULL),  -- 7 años → elegible

            -- Hijos de Pedro Soto (id=4) - ninguno elegible
            (4, 'Andrés',   'Soto',     'Vera',   '2005-12-01', NULL);  -- 18 años → NO elegible

        -- Regalos (algunos entregados, algunos pendientes)
        INSERT INTO regalos (hijo_id, periodo_id, descripcion, valor,
                             entregado, fecha_entrega, receptor)
        VALUES
            (1, 1, 'Juguete educativo', 25000.00, 1, '2024-12-15', 'María González'),
            (2, 1, 'Juguete educativo', 25000.00, 0, NULL,         NULL),
            (3, 1, 'Set de arte',       30000.00, 1, '2024-12-15', 'Juan Martínez'),
            (5, 1, 'Muñeca',           22000.00, 0, NULL,         NULL),
            (6, 1, 'Lego básico',      28000.00, 1, '2024-12-18', 'Carmen Rodríguez');
    """)
    conn.commit()