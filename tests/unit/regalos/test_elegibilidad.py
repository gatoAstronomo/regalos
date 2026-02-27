# =============================================================================
# tests/unit/regalos/test_elegibilidad.py
#
# Cubre todos los casos borde discutidos:
#   - Día exacto del cumpleaños
#   - Día anterior y posterior al cumpleaños
#   - Cambio de año (mismo niño, distinto año de regalo)
#   - Configurabilidad de edad_max (RN-MVP-05)
#   - Que NO se usen floats ni divisiones de días
# =============================================================================

import pytest
from datetime import date
from src.bienstar.regalos.services import calcular_edad, es_elegible_regalo_anual


# ---------------------------------------------------------------------------
# calcular_edad — sin floats, sin ambigüedad de cumpleaños
# ---------------------------------------------------------------------------

class TestCalcularEdad:

    def test_dia_antes_del_cumpleanos_retorna_edad_anterior(self):
        """El día antes de cumplir 15 aún tiene 14."""
        fecha_nac = date(2009, 6, 15)
        referencia = date(2024, 6, 14)
        assert calcular_edad(fecha_nac, referencia) == 14

    def test_dia_exacto_del_cumpleanos(self):
        """El día del cumpleaños ya cuenta como la nueva edad."""
        fecha_nac = date(2009, 6, 15)
        referencia = date(2024, 6, 15)
        assert calcular_edad(fecha_nac, referencia) == 15

    def test_dia_despues_del_cumpleanos(self):
        """El día después sigue siendo la nueva edad."""
        fecha_nac = date(2009, 6, 15)
        referencia = date(2024, 6, 16)
        assert calcular_edad(fecha_nac, referencia) == 15

    def test_cumpleanos_29_febrero_en_año_no_bisiesto(self):
        """Caso extremo: nacido el 29/02, calculado en año no bisiesto."""
        fecha_nac = date(2000, 2, 29)
        referencia = date(2023, 3, 1)   # ya pasó el 28/02 en año no bisiesto
        assert calcular_edad(fecha_nac, referencia) == 23

    def test_retorna_entero_no_float(self):
        """La función NUNCA debe retornar un float."""
        resultado = calcular_edad(date(2010, 1, 1), date(2024, 6, 15))
        assert isinstance(resultado, int)


# ---------------------------------------------------------------------------
# es_elegible_regalo_anual — lógica de RN-MVP-05
# ---------------------------------------------------------------------------

class TestElegibilidadRegaloAnual:

    @pytest.mark.parametrize("fecha_nac, año, esperado, descripcion", [
        # Casos límite exactos
        (date(2010, 1, 1),   2024, True,  "cumple exactamente 14 en año del regalo"),
        (date(2010, 12, 31), 2024, True,  "cumple 14 el último día del año"),
        (date(2010, 6, 15),  2024, True,  "cumple 14 a mitad del año"),

        # Sobre el límite
        (date(2009, 6, 15),  2024, False, "cumple 15 en año del regalo"),
        (date(2009, 1, 1),   2024, False, "cumple 15 en enero del año del regalo"),

        # Holgado
        (date(2015, 3, 10),  2024, True,  "cumple 9, muy por debajo del límite"),
        (date(2022, 12, 31), 2024, True,  "cumple 2, bebé"),

        # Mismo niño, distintos años — RN-MVP-05 por año calendario
        (date(2010, 6, 15),  2024, True,  "niño en 2024: cumple 14, elegible"),
        (date(2010, 6, 15),  2025, False, "mismo niño en 2025: cumple 15, no elegible"),
    ])
    def test_elegibilidad_parametrizada(
        self, fecha_nac, año, esperado, descripcion
    ):
        assert es_elegible_regalo_anual(fecha_nac, año) == esperado, descripcion

    def test_edad_max_configurable_sobreescribe_default(self):
        """
        RN-MVP-05 es variable: cambiar edad_max cambia el resultado
        sin modificar el schema ni reiniciar la app.
        """
        fecha_nac = date(2009, 6, 15)  # cumple 15 en 2024

        assert es_elegible_regalo_anual(fecha_nac, 2024, edad_max=14) is False
        assert es_elegible_regalo_anual(fecha_nac, 2024, edad_max=15) is True
        assert es_elegible_regalo_anual(fecha_nac, 2024, edad_max=16) is True

    def test_usa_config_edad_max_por_defecto(self, monkeypatch):
        """Cuando no se pasa edad_max, debe leerlo desde config."""
        import src.bienstar.config as cfg
        monkeypatch.setattr(cfg, "EDAD_MAX_REGALO", 10)

        fecha_nac = date(2013, 6, 15)  # cumple 11 en 2024
        assert es_elegible_regalo_anual(fecha_nac, 2024) is False

        monkeypatch.setattr(cfg, "EDAD_MAX_REGALO", 11)
        assert es_elegible_regalo_anual(fecha_nac, 2024) is True

    def test_no_usa_division_de_dias(self):
        """
        Verifica indirectamente que no hay float: el niño nacido el
        31/12/2009 cumple 14 en 2023 (no 14.99...).
        Si se usara days/365.25 el resultado podría ser 14 o 13 según el día.
        """
        fecha_nac = date(2009, 12, 31)
        # En 2023 cumple exactamente 14 → elegible
        assert es_elegible_regalo_anual(fecha_nac, 2023) is True
        # En 2024 cumple exactamente 15 → no elegible
        assert es_elegible_regalo_anual(fecha_nac, 2024) is False

# tests/unit/regalos/test_elegibilidad.py

# tests/unit/regalos/test_elegibilidad.py
from src.bienstar.regalos.services import obtener_hijos_elegibles


class TestObtenerHijosElegibles:
    """
    Cubre RN-MVP-05: hijo elegible si edad <= 14 Y empleado activo.
    Cubre RN-MVP-11: empleado inactivo no genera elegibilidad.
    """

    def test_retorna_hijo_de_empleado_activo_con_edad_valida(self, db):
        """
        RN-MVP-05: hijo con edad <= 14 y empleado activo debe aparecer.
        Pedro Pérez (98765432-1), nacido 2012, empleado Juan activo.
        """
        hijos = obtener_hijos_elegibles(db, año_regalo=2024)
        ruts = [h["per_rut"] for h in hijos]
        assert "98765432-1" in ruts

    def test_excluye_hijo_de_empleado_inactivo(self, db):
        """
        RN-MVP-11: hijo con edad válida pero empleado inactivo NO aparece.
        Luis Gómez (22222222-2), nacido 2013, empleado Ana inactiva.
        """
        hijos = obtener_hijos_elegibles(db, año_regalo=2024)
        ruts = [h["per_rut"] for h in hijos]
        assert "22222222-2" not in ruts

    def test_excluye_hijo_mayor_de_14(self, db):
        """
        RN-MVP-05: hijo mayor de 14 años NO aparece aunque empleado esté activo.
        Carlos Pérez (33333333-3), nacido 2005, ~19 años en 2024.
        """
        hijos = obtener_hijos_elegibles(db, año_regalo=2024)
        ruts = [h["per_rut"] for h in hijos]
        assert "33333333-3" not in ruts

    def test_total_elegibles_es_exactamente_uno(self, db):
        """
        Guarda de regresión: solo Pedro Pérez es elegible en el fixture.
        Si este número cambia, alguna RN fue modificada o el fixture tiene un error.
        """
        hijos = obtener_hijos_elegibles(db, año_regalo=2024)
        assert len(hijos) == 1

    def test_estructura_del_resultado(self, db):
        """
        Contrato de datos: el resultado debe exponer los campos
        que la UI necesita para mostrar la tabla de elegibles.
        """
        hijos = obtener_hijos_elegibles(db, año_regalo=2024)
        assert len(hijos) == 1
        hijo = hijos[0]

        campos_requeridos = {
            "per_rut",
            "per_nombre",
            "per_fecha_nac",
            "per_sexo",
            "edad_actual",
            "nombre_empleado",
        }
        campos_presentes = set(hijo.keys())
        assert campos_requeridos <= campos_presentes, (
            f"Faltan campos en el resultado: {campos_requeridos - campos_presentes}"
        )