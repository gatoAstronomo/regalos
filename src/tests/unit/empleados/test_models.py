# tests/unit/empleados/test_models.py
import sqlite3
import pytest
from datetime import date
from bienstar.empleados.models import EmpleadoActivoRead, HijoElegibleRead, NuevoEmpleadoInput, NuevoHijoInput
from bienstar.core.result import Err, ErrorCodigo



# ─────────────────────────────────────────────────────────────────────────────
# EmpleadoActivoRead
# ─────────────────────────────────────────────────────────────────────────────

EMPLEADO_ROW_BASE = {
    "emp_id":           1,
    "per_rut":         "11111111-1",
    "per_nombre":       "JUAN PÉREZ",
    "per_fecha_nac":    "1975-03-20",
    "per_sexo":         "MASCULINO",
    "per_salud":        "FONASA",
    "emp_tipo_contrato": "PLANTA",
    "emp_fecha_inicio": "2010-01-01",
}

class TestEmpleadoActivoReadDesdeRow:
    def test_parsea_fechas_como_date(self, hacer_row):
        """
        Contrato crítico: fecha_nac y fecha_inicio deben ser date, no str.
        Si llegan como str, los cálculos de edad fallan silenciosamente.
        """
        row = hacer_row({**EMPLEADO_ROW_BASE})
        emp = EmpleadoActivoRead.desde_row(row)
        assert isinstance(emp.fecha_nac, date)
        assert isinstance(emp.fecha_inicio, date)

    def test_salud_none_cuando_null(self, hacer_row):
        datos = {**EMPLEADO_ROW_BASE, "per_salud": None}
        emp = EmpleadoActivoRead.desde_row(hacer_row(datos))
        assert emp.salud is None

    def test_nombre_salud_display_sin_salud(self, hacer_row):
        datos = {**EMPLEADO_ROW_BASE, "per_salud": None}
        emp = EmpleadoActivoRead.desde_row(hacer_row(datos))
        assert emp.nombre_salud_display == "Sin registrar"

    def test_nombre_salud_display_con_salud(self, hacer_row):
        emp = EmpleadoActivoRead.desde_row(hacer_row(EMPLEADO_ROW_BASE))
        assert emp.nombre_salud_display == "FONASA"

    def test_es_inmutable(self, hacer_row):
        emp = EmpleadoActivoRead.desde_row(hacer_row(EMPLEADO_ROW_BASE))
        with pytest.raises(Exception):
            emp.nombre = "otro"  # type: ignore


class TestEmpleadoActivoReadEdad:
    """
    RN-MVP-06: edad calculada, nunca almacenada.
    La propiedad .edad debe coincidir con los años cumplidos reales.
    """
    def test_edad_correcta_cumpleanos_pasado_este_año(self, hacer_row):
        """Persona que ya cumplió años este año."""
        hoy = date.today()
        # Nacido hace exactamente 40 años menos un día: ya cumplió
        fecha = date(hoy.year - 40, hoy.month, hoy.day)
        if hoy.day > 1:
            fecha = date(hoy.year - 40, hoy.month, hoy.day - 1)
        datos = {**EMPLEADO_ROW_BASE, "per_fecha_nac": fecha.isoformat()}
        emp = EmpleadoActivoRead.desde_row(hacer_row(datos))
        assert emp.edad == 40

    def test_edad_correcta_cumpleanos_pendiente(self, hacer_row, monkeypatch):
        """Persona que aún no cumple años en el año de referencia → 29, no 30."""
        from bienstar.core.fechas import calcular_edad

        fecha = date(1996, 6, 15)
        monkeypatch.setattr(
            "bienstar.empleados.models.edad_hoy",
            lambda fn: calcular_edad(fn, date(2026, 3, 1)),
        )
        datos = {**EMPLEADO_ROW_BASE, "per_fecha_nac": fecha.isoformat()}
        emp = EmpleadoActivoRead.desde_row(hacer_row(datos))
        # El 2026-03-01 aún no cumple 30 (cumple el 2026-06-15) → 29
        assert emp.edad == 29


# ─────────────────────────────────────────────────────────────────────────────
# HijoElegibleRead
# ─────────────────────────────────────────────────────────────────────────────

HIJO_ROW_BASE = {
    "per_rut":              "98765432-1",
    "per_nombre":           "PEDRO PÉREZ",
    "per_fecha_nac":        "2012-03-10",
    "per_sexo":             "MASCULINO",
    "edad_en_año_regalo":   12,       # CONTEXTO ELEGIBILIDAD: edad al 31-dic
    "nombre_empleado":      "JUAN PÉREZ",
    "rut_empleado":         "12345678-9",
}


class TestHijoElegibleDesdeRow:
    def test_edad_es_int(self, hacer_row):
        """
        SQLite puede retornar edad_en_año_regalo como float si el cálculo
        tiene división. Debe castearse a int explícitamente.
        Contexto: edad al 31-dic del año proceso (elegibilidad, RN-MVP-05).
        """
        datos = {**HIJO_ROW_BASE, "edad_en_año_regalo": 12.0}
        hijo = HijoElegibleRead.desde_row(hacer_row(datos))
        assert isinstance(hijo.edad_en_año_regalo, int)
        assert hijo.edad_en_año_regalo == 12

    def test_sexo_display_masculino(self, hacer_row):
        hijo = HijoElegibleRead.desde_row(hacer_row(HIJO_ROW_BASE))
        assert hijo.sexo_display == "M"

    def test_sexo_display_femenino(self, hacer_row):
        datos = {**HIJO_ROW_BASE, "per_sexo": "FEMENINO"}
        hijo = HijoElegibleRead.desde_row(hacer_row(datos))
        assert hijo.sexo_display == "F"

    def test_parsea_fecha_nac_como_date(self, hacer_row):
        hijo = HijoElegibleRead.desde_row(hacer_row(HIJO_ROW_BASE))
        assert isinstance(hijo.fecha_nac, date)


# ─────────────────────────────────────────────────────────────────────────────
# NuevoEmpleadoInput.crear() — validación del comando de escritura
#
# Estos tests viven aquí y NO en test_services.py porque registrar_empleado()
# recibe un NuevoEmpleadoInput ya construido: si el objeto existe, es válido.
# El servicio no tiene capa de validación propia para estos casos.
# ─────────────────────────────────────────────────────────────────────────────

NUEVO_EMPLEADO_DEFAULTS = {
    "rut":           "16530195-1",
    "nombre":        "JUAN PÉREZ",
    "fecha_nac":     "1990-05-15",
    "sexo":          "MASCULINO",
    "tipo_contrato": "PLANTA",
    "fecha_inicio":  "2020-01-01",
}


class TestNuevoEmpleadoInputCrear:

    def test_datos_validos_retorna_ok(self):
        resultado = NuevoEmpleadoInput.crear(**NUEVO_EMPLEADO_DEFAULTS)
        assert resultado.ok
        assert isinstance(resultado.valor, NuevoEmpleadoInput)

    def test_rut_invalido_retorna_err(self):
        resultado = NuevoEmpleadoInput.crear(**{**NUEVO_EMPLEADO_DEFAULTS, "rut": "12345678-9"})
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.RUT_INVALIDO

    def test_nombre_vacio_retorna_err(self):
        resultado = NuevoEmpleadoInput.crear(**{**NUEVO_EMPLEADO_DEFAULTS, "nombre": ""})
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.CAMPO_REQUERIDO

    def test_tipo_contrato_invalido_retorna_err(self):
        resultado = NuevoEmpleadoInput.crear(**{**NUEVO_EMPLEADO_DEFAULTS, "tipo_contrato": "HONORARIO"})
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_fecha_nac_futura_retorna_err(self):
        resultado = NuevoEmpleadoInput.crear(**{**NUEVO_EMPLEADO_DEFAULTS, "fecha_nac": "2099-01-01"})
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_sexo_invalido_retorna_err(self):
        resultado = NuevoEmpleadoInput.crear(**{**NUEVO_EMPLEADO_DEFAULTS, "sexo": "X"})
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_fecha_formato_invalido_retorna_err(self):
        resultado = NuevoEmpleadoInput.crear(**{**NUEVO_EMPLEADO_DEFAULTS, "fecha_nac": "15/05/1990"})
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_rut_normalizado_sin_puntos(self):
        """limpiar_rut() elimina puntos y guión: "50.000.000-7" → "50000007" (RF-MVP-01)."""
        resultado = NuevoEmpleadoInput.crear(**{**NUEVO_EMPLEADO_DEFAULTS, "rut": "50.000.000-7"})
        assert resultado.ok
        assert "." not in resultado.valor.rut
        assert "-" not in resultado.valor.rut

    def test_nombre_normalizado_upper(self):
        resultado = NuevoEmpleadoInput.crear(**{**NUEVO_EMPLEADO_DEFAULTS, "nombre": "juan pérez"})
        assert resultado.ok
        assert resultado.valor.nombre == "JUAN PÉREZ"


# ─────────────────────────────────────────────────────────────────────────────
# Normalización de espacios múltiples en nombre
# ─────────────────────────────────────────────────────────────────────────────

NUEVO_HIJO_DEFAULTS = {
    "rut":       "50.000.000-7",
    "nombre":    "PEDRO PÉREZ",
    "fecha_nac": "2015-05-10",
    "sexo":      "MASCULINO",
}


class TestNormalizacionEspaciosNombre:
    """
    Operadores no técnicos suelen copiar/pegar nombres desde planillas
    con espacios extra entre palabras o al inicio/final del campo.
    El sistema debe almacenar siempre un único espacio entre palabras.

    Aplica a: NuevoEmpleadoInput, NuevoHijoInput
    (ActualizarEmpleadoInput y ActualizarHijoInput se cubren en test_actualizar_models.py)
    """

    @pytest.mark.parametrize("entrada,esperado", [
        ("JUAN  PÉREZ",                    "JUAN PÉREZ"),          # doble espacio
        ("JUAN   PÉREZ   González",        "JUAN PÉREZ GONZÁLEZ"), # múltiples internos
        ("  JUAN PÉREZ  ",                 "JUAN PÉREZ"),          # espacios al inicio y final
        ("  JUAN   PÉREZ   GONZÁLEZ  ",    "JUAN PÉREZ GONZÁLEZ"), # combinado
        ("JUAN\tPÉREZ",                    "JUAN PÉREZ"),          # tabulador
        ("juan   pérez",                   "JUAN PÉREZ"),          # minúsculas + espacios dobles
    ])
    def test_nuevo_empleado_nombre_espacio_unico(self, entrada, esperado):
        """
        NuevoEmpleadoInput collapsa espacios internos y normaliza a mayúsculas.
        El nombre almacenado en BD nunca debe tener espacios dobles.
        """
        resultado = NuevoEmpleadoInput.crear(**{**NUEVO_EMPLEADO_DEFAULTS, "nombre": entrada})
        assert resultado.ok, f"Entrada válida rechazada: {entrada!r}"
        assert resultado.valor.nombre == esperado, (
            f"Entrada: {entrada!r} → esperado {esperado!r}, "
            f"obtenido {resultado.valor.nombre!r}"
        )

    @pytest.mark.parametrize("entrada,esperado", [
        ("CAMILA  VÁSQUEZ",             "CAMILA VÁSQUEZ"),
        ("  CAMILA   VÁSQUEZ   ROJAS",  "CAMILA VÁSQUEZ ROJAS"),
        ("camila   vásquez",            "CAMILA VÁSQUEZ"),
    ])
    def test_nuevo_hijo_nombre_espacio_unico(self, entrada, esperado):
        """
        NuevoHijoInput aplica la misma normalización que el empleado.
        """
        resultado = NuevoHijoInput.crear(**{**NUEVO_HIJO_DEFAULTS, "nombre": entrada})
        assert resultado.ok, f"Entrada válida rechazada: {entrada!r}"
        assert resultado.valor.nombre == esperado