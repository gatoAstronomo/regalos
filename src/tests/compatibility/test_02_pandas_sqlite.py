# =============================================================================
# TEST 02 — Lectura de SQLite con pandas
# Prueba: read_sql_query, tipos de datos, NaN handling, encoding
# =============================================================================
import pytest
import pandas as pd
import sqlite3
import numpy as np


class TestPandasLecturaSQLite:
    """Verificar que pandas lee correctamente desde SQLite."""

    def test_read_sql_basico(self, db_file):
        """read_sql_query debe retornar un DataFrame correctamente tipado."""
        conn = sqlite3.connect(db_file)
        df = pd.read_sql_query("SELECT * from empleados", conn)
        conn.close()

        assert isinstance(df, pd.DataFrame)
        assert len(df) == 5
        assert "rut" in df.columns
        assert "nombre" in df.columns

    def test_columnas_correctas(self, db_file):
        """El DataFrame debe contener todas las columnas del schema."""
        conn = sqlite3.connect(db_file)
        df = pd.read_sql_query("SELECT * from empleados", conn)
        conn.close()

        columnas_esperadas = {
            "id", "rut", "nombre", "apellido_p", "apellido_m",
            "departamento", "cargo", "email", "telefono", "activo", "fecha_ingreso"
        }
        assert columnas_esperadas.issubset(set(df.columns))

    def test_null_valores_como_nan(self, db_file):
        """SQLite NULL debe leerse como NaN en pandas (no como string 'None')."""
        conn = sqlite3.connect(db_file)
        df = pd.read_sql_query("SELECT * from empleados", conn)
        conn.close()

        # Valentina Torres tiene apellido_m = NULL
        valentina = df[df["nombre"] == "Valentina"]
        assert not valentina.empty

        # El valor debe ser NaN, no la cadena 'None' o None
        val_apellido_m = valentina["apellido_m"].values[0]
        assert pd.isna(val_apellido_m), \
            f"Se esperaba NaN, se obtuvo: {val_apellido_m!r}"

    def test_tipos_numericos(self, db_file):
        """Columnas INTEGER y REAL deben tener dtype numérico en pandas."""
        conn = sqlite3.connect(db_file)
        df = pd.read_sql_query("SELECT * FROM regalos", conn)
        conn.close()

        assert pd.api.types.is_integer_dtype(df["entregado"]) or \
               pd.api.types.is_float_dtype(df["entregado"]), \
               "entregado debe ser numérico"
        assert pd.api.types.is_float_dtype(df["valor"]), \
               "valor debe ser float"

    def test_join_con_pandas(self, db_file):
        """Lectura de un JOIN complejo desde pandas."""
        conn = sqlite3.connect(db_file)
        df = pd.read_sql_query("""
            SELECT
                e.nombre || ' ' || e.apellido_p AS empleado,
                e.departamento,
                h.nombre                         AS hijo,
                h.fecha_nacimiento,
                r.valor,
                r.entregado
            FROM regalos r
            JOIN hijos     h ON h.id = r.hijo_id
            JOIN empleados e ON e.id = h.empleado_id
            WHERE r.periodo_id = 1
        """, conn)
        conn.close()

        assert len(df) == 5  # 5 regalos registrados
        assert "empleado" in df.columns
        assert "hijo" in df.columns
        assert df["valor"].sum() == 130000.00

    def test_pandas_con_params(self, db_file):
        """Lectura parametrizada para evitar SQL injection."""
        conn = sqlite3.connect(db_file)
        # pandas read_sql_query soporta params como lista
        df = pd.read_sql_query(
            "SELECT * from empleados WHERE departamento = ?",
            conn,
            params=["Finanzas"]
        )
        conn.close()

        assert len(df) == 2  # María González y Valentina Torres
        assert all(df["departamento"] == "Finanzas")

    def test_encoding_caracteres_especiales(self, db_file):
        """Nombres con tildes y ñ deben leerse correctamente (UTF-8)."""
        conn = sqlite3.connect(db_file)
        df = pd.read_sql_query("SELECT nombre from empleados", conn)
        conn.close()

        nombres = df["nombre"].tolist()
        assert "María" in nombres,    "Tilde en 'María' debe preservarse"
        assert "Valentina" in nombres

    def test_fecha_como_string(self, db_file):
        """SQLite almacena fechas como TEXT; pandas las lee como string por defecto."""
        conn = sqlite3.connect(db_file)
        df = pd.read_sql_query("SELECT fecha_ingreso from empleados", conn)
        conn.close()

        # Las fechas son strings ISO 8601 (YYYY-MM-DD)
        primera_fecha = df["fecha_ingreso"].iloc[0]
        assert isinstance(primera_fecha, str)
        # Verificar que se pueden convertir a datetime
        df["fecha_ingreso_dt"] = pd.to_datetime(df["fecha_ingreso"])
        assert pd.api.types.is_datetime64_any_dtype(df["fecha_ingreso_dt"])

    def test_conexion_con_context_manager(self, db_file):
        """La conexión debe funcionar con context manager (with statement)."""
        with sqlite3.connect(db_file) as conn:
            df = pd.read_sql_query("SELECT COUNT(*) as total FROM hijos", conn)
        assert df["total"].iloc[0] == 7