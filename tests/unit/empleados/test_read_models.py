# tests/unit/empleados/test_read_models.py
import sqlite3
import pytest
from datetime import date
from bienstar.empleados.models import EmpleadoActivo, HijoElegible


def _hacer_row(datos: dict) -> sqlite3.Row:
    """
    Fabrica un sqlite3.Row desde un dict.
    Reutilizable en todos los tests de read models.
    """
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    columnas = ", ".join(datos.keys())
    placeholders = ", ".join("?" * len(datos))
    row = conn.execute(
        f"SELECT {columnas} FROM (SELECT {placeholders})",
        list(datos.values())
    ).fetchone()
    conn.close()
    return row


# ─────────────────────────────────────────────────────────────────────────────
# EmpleadoActivo
# ─────────────────────────────────────────────────────────────────────────────

EMPLEADO_ROW_BASE = {
    "per_rut":          "12345678-9",
    "per_nombre":       "JUAN PÉREZ",
    "per_fecha_nac":    "1975-03-20",
    "per_sexo":         "MASCULINO",
    "per_salud":        "FONASA",
    "emp_tipo_contrato": "PLANTA",
    "emp_fecha_inicio": "2010-01-01",
}


class TestEmpleadoActivoDesdeRow:
    def test_parsea_fechas_como_date(self):
        """
        Contrato crítico: fecha_nac y fecha_inicio deben ser date, no str.
        Si llegan como str, los cálculos de edad fallan silenciosamente.
        """
        emp = EmpleadoActivo.desde_row(_hacer_row(EMPLEADO_ROW_BASE))
        assert isinstance(emp.fecha_nac, date)
        assert isinstance(emp.fecha_inicio, date)

    def test_salud_none_cuando_null(self):
        datos = {**EMPLEADO_ROW_BASE, "per_salud": None}
        emp = EmpleadoActivo.desde_row(_hacer_row(datos))
        assert emp.salud is None

    def test_nombre_salud_display_sin_salud(self):
        datos = {**EMPLEADO_ROW_BASE, "per_salud": None}
        emp = EmpleadoActivo.desde_row(_hacer_row(datos))
        assert emp.nombre_salud_display == "Sin registrar"

    def test_nombre_salud_display_con_salud(self):
        emp = EmpleadoActivo.desde_row(_hacer_row(EMPLEADO_ROW_BASE))
        assert emp.nombre_salud_display == "FONASA"

    def test_es_inmutable(self):
        emp = EmpleadoActivo.desde_row(_hacer_row(EMPLEADO_ROW_BASE))
        with pytest.raises(Exception):
            emp.nombre = "otro"  # type: ignore


class TestEmpleadoActivoEdad:
    """
    RN-MVP-06: edad calculada, nunca almacenada.
    La propiedad .edad debe coincidir con los años cumplidos reales.
    """
    def test_edad_correcta_cumpleanos_pasado_este_año(self):
        """Persona que ya cumplió años este año."""
        hoy = date.today()
        # Nacido hace exactamente 40 años menos un día: ya cumplió
        fecha = date(hoy.year - 40, hoy.month, hoy.day)
        if hoy.day > 1:
            fecha = date(hoy.year - 40, hoy.month, hoy.day - 1)
        datos = {**EMPLEADO_ROW_BASE, "per_fecha_nac": fecha.isoformat()}
        emp = EmpleadoActivo.desde_row(_hacer_row(datos))
        assert emp.edad == 40

    def test_edad_correcta_cumpleanos_pendiente(self):
        """Persona que aún no cumple años este año → edad - 1."""
        hoy = date.today()
        # Nacido en el futuro del año → tomorrow next month si posible
        mes_futuro = 12 if hoy.month < 12 else 1
        año_nac = hoy.year - 30 if mes_futuro > hoy.month else hoy.year - 31
        fecha = date(año_nac, mes_futuro, 1)
        datos = {**EMPLEADO_ROW_BASE, "per_fecha_nac": fecha.isoformat()}
        emp = EmpleadoActivo.desde_row(_hacer_row(datos))
        assert emp.edad == 30


# ─────────────────────────────────────────────────────────────────────────────
# HijoElegible
# ─────────────────────────────────────────────────────────────────────────────

HIJO_ROW_BASE = {
    "per_rut":         "98765432-1",
    "per_nombre":      "PEDRO PÉREZ",
    "per_fecha_nac":   "2012-03-10",
    "per_sexo":        "MASCULINO",
    "edad_actual":     12,
    "nombre_empleado": "JUAN PÉREZ",
    "rut_empleado":    "12345678-9",
}


class TestHijoElegibleDesdeRow:
    def test_edad_es_int(self):
        """
        SQLite puede retornar edad_actual como float si el cálculo
        tiene división. Debe castearse a int explícitamente.
        """
        datos = {**HIJO_ROW_BASE, "edad_actual": 12.0}
        hijo = HijoElegible.desde_row(_hacer_row(datos))
        assert isinstance(hijo.edad_actual, int)
        assert hijo.edad_actual == 12

    def test_sexo_display_masculino(self):
        hijo = HijoElegible.desde_row(_hacer_row(HIJO_ROW_BASE))
        assert hijo.sexo_display == "M"

    def test_sexo_display_femenino(self):
        datos = {**HIJO_ROW_BASE, "per_sexo": "FEMENINO"}
        hijo = HijoElegible.desde_row(_hacer_row(datos))
        assert hijo.sexo_display == "F"

    def test_parsea_fecha_nac_como_date(self):
        hijo = HijoElegible.desde_row(_hacer_row(HIJO_ROW_BASE))
        assert isinstance(hijo.fecha_nac, date)