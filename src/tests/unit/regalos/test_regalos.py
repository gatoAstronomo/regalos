from datetime import date
import pytest
from bienstar.regalos.services import calcular_edad, es_elegible_regalo_anual
from bienstar.config import EDAD_MAX_REGALO


AÑO_PROCESO = 2024
FECHA_CORTE = date(AÑO_PROCESO, 12, 31)


# ─── calcular_edad ───────────────────────────────────────────────────────────

class TestCalcularEdad:
    """Verifica la primitiva de cálculo de edad exacta."""

    @pytest.mark.parametrize("fecha_nac,referencia,esperado", [
        # Cumpleaños exactamente en la referencia
        (date(2010, 6, 15), date(2024, 6, 15), 14),
        # Un día antes de cumplir
        (date(2010, 6, 15), date(2024, 6, 14), 13),
        # Un día después de cumplir
        (date(2010, 6, 15), date(2024, 6, 16), 14),
        # Nacido el 31-dic → cumple años el último segundo del año
        (date(2010, 12, 31), date(2024, 12, 31), 14),
        # Nacido el 1-ene → cumplió en el primer día
        (date(2010, 1, 1),  date(2024, 12, 31), 14),
    ])
    def test_tabla_de_casos(self, fecha_nac, referencia, esperado):
        assert calcular_edad(fecha_nac, referencia) == esperado

    def test_retorna_int(self):
        resultado = calcular_edad(date(2010, 6, 15), date(2024, 12, 31))
        assert isinstance(resultado, int)


# ─── es_elegible_regalo_anual ────────────────────────────────────────────────

class TestEsElegibleRegaloAnual:
    """
    Verifica la RN-MVP-05 usando dic-31 como fecha de corte.
    Todos los casos de frontera se evalúan en ese punto.
    """

    @pytest.mark.parametrize("fecha_nac,esperado,descripcion", [
        # Frontera superior: cumple 14 el 31-dic → último segundo, aún elegible
        (date(AÑO_PROCESO - EDAD_MAX_REGALO, 12, 31), True,
         "cumple 14 el mismísimo 31-dic → elegible"),

        # Cumple 14 en enero → llevaba todo el año con 13
        (date(AÑO_PROCESO - EDAD_MAX_REGALO, 1, 15), True,
         "cumplió 14 en enero → elegible todo el año"),

        # Cumple 15 en enero → ya tiene 15 al 31-dic
        (date(AÑO_PROCESO - EDAD_MAX_REGALO - 1, 1, 1), False,
         "cumple 15 en enero → no elegible"),

        # Recién nacido ese año
        (date(AÑO_PROCESO, 6, 1), True,
         "recién nacido → edad 0 → elegible"),

        # Adulto (error de datos)
        (date(AÑO_PROCESO - 25, 3, 10), False,
         "adulto en el registro → no elegible"),
    ])
    def test_frontera_dic31(self, fecha_nac, esperado, descripcion):
        resultado = es_elegible_regalo_anual(fecha_nac, AÑO_PROCESO)
        assert resultado is esperado, descripcion

    def test_usa_edad_max_por_defecto_desde_config(self):
        """Si no se pasa edad_max, debe leerlo de config.EDAD_MAX_REGALO."""
        fecha_exacta_limite = date(AÑO_PROCESO - EDAD_MAX_REGALO, 7, 1)
        assert es_elegible_regalo_anual(fecha_exacta_limite, AÑO_PROCESO) is True

    def test_acepta_edad_max_personalizada(self):
        """El parámetro edad_max sobreescribe config — útil para futuros cambios de RN."""
        fecha_nac = date(AÑO_PROCESO - 10, 6, 1)  # 10 años
        assert es_elegible_regalo_anual(fecha_nac, AÑO_PROCESO, edad_max=9)  is False
        assert es_elegible_regalo_anual(fecha_nac, AÑO_PROCESO, edad_max=10) is True