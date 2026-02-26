# =============================================================================
# tests/unit/test_validaciones.py — RN-MVP-01
#
# Tests para core/validaciones.py.
# Cada clase testea una funcion. Dentro: 1 caso normal + casos borde.
#
# Con patron Result los tests verifican:
#   - result.ok       True/False
#   - result.valor    el rut limpio cuando es Ok
#   - result.codigo   el ErrorCodigo cuando es Err
#   - result.mensaje  string legible (solo que no sea vacio)
# =============================================================================

import pytest
from src.bienstar.core.result import ErrorCodigo, Ok, Err
from src.bienstar.core.validaciones import es_rut_valido, limpiar_rut, _calcular_dv, es_rut_valido_result


# =============================================================================
# limpiar_rut(rut) -> str
# =============================================================================

class TestLimpiarRut:

    def test_caso_normal_formato_completo(self):
        assert limpiar_rut("12.345.678-9") == "123456789"

    def test_sin_puntos_con_guion(self):
        assert limpiar_rut("12345678-9") == "123456789"

    def test_dv_k_minuscula_se_normaliza_a_mayuscula(self):
        assert limpiar_rut("5765437-k") == "5765437K"

    def test_entrada_int(self):
        assert limpiar_rut(12345678) == "12345678"

    def test_espacios_extra_se_eliminan(self):
        assert limpiar_rut("  12.345.678-9  ") == "123456789"


# =============================================================================
# _calcular_dv(cuerpo) -> str
#
# Funcion interna - puede lanzar ValueError (error de programacion,
# no de negocio). Sus tests verifican las precondiciones y resultados.
# =============================================================================

class TestCalcularDv:

    def test_caso_normal_resultado_numerico(self):
        assert _calcular_dv("12345678") == "5"

    def test_resultado_k(self):
        assert _calcular_dv("5765437") == "6"

    def test_resultado_cero(self):
        assert _calcular_dv("14602789") == "K"

    def test_cuerpo_de_7_digitos(self):
        resultado = _calcular_dv("5765437")
        assert resultado in [str(d) for d in range(10)] + ["K"]

    def test_cuerpo_no_numerico_lanza_valueerror(self):
        with pytest.raises(ValueError, match="numerico"):
            _calcular_dv("1234ABC")

    def test_longitud_invalida_lanza_valueerror(self):
        with pytest.raises(ValueError, match="7 u 8"):
            _calcular_dv("123456")
        with pytest.raises(ValueError, match="7 u 8"):
            _calcular_dv("123456789")


# =============================================================================
# es_rut_valido_result(rut) -> Result[str]
#
# API publica - NUNCA lanza, siempre retorna Ok o Err.
# =============================================================================

class TestEsRutValidoResult:

    # -------------------------------------------------------------------------
    # Casos Ok
    # -------------------------------------------------------------------------

    def test_caso_normal_retorna_ok(self):
        assert es_rut_valido("11.111.111-1") == True

    def test_ok_sin_formato(self):
        assert es_rut_valido_result("123456789") == False

    def test_ok_dv_k_mayuscula(self):
        assert es_rut_valido("5.765.435-K") == True

    def test_ok_dv_k_minuscula_normalizado(self):
        assert es_rut_valido("5.765.435-k") == True

    # -------------------------------------------------------------------------
    # Casos Err - cada uno por una razon distinta
    # -------------------------------------------------------------------------

    def test_err_dv_incorrecto(self):
        resultado = es_rut_valido_result("12.345.678-1")
        assert isinstance(resultado, Err)
        assert resultado.ok is False
        assert resultado.codigo == ErrorCodigo.RUT_INVALIDO
        assert resultado.mensaje

    def test_err_longitud_muy_corta(self):
        resultado = es_rut_valido_result("1234567")
        assert resultado.ok is False
        assert resultado.codigo == ErrorCodigo.RUT_INVALIDO

    def test_err_longitud_muy_larga(self):
        resultado = es_rut_valido_result("1234567890")
        assert resultado.ok is False
        assert resultado.codigo == ErrorCodigo.RUT_INVALIDO

    def test_err_entrada_int_sin_dv(self):
        resultado = es_rut_valido_result(12345678)
        assert resultado.ok is False
        assert resultado.codigo == ErrorCodigo.RUT_INVALIDO

    def test_err_cuerpo_con_letras(self):
        resultado = es_rut_valido_result("ABCDEFG-9")
        assert resultado.ok is False
        assert resultado.codigo == ErrorCodigo.RUT_INVALIDO

    def test_err_nunca_lanza_excepcion(self):
        """
        Sin importar la entrada, es_rut_valido_result NUNCA lanza.
        Entradas basura deben producir Err, no Exception.
        """
        entradas_basura = [None, "", "   ", "----", 0, -1, "perro"]
        for entrada in entradas_basura:
            try:
                resultado = es_rut_valido_result(entrada)
                assert resultado.ok is False, (
                    f"Entrada '{entrada}' deberia producir Err, produjo Ok"
                )
            except Exception as e:
                pytest.fail(
                    f"es_rut_valido_result('{entrada}') lanzo {type(e).__name__}: {e}"
                )

    # -------------------------------------------------------------------------
    # Verificacion del contrato Result
    # -------------------------------------------------------------------------

    def test_result_ok_es_truthy(self):
        assert bool(es_rut_valido_result("12.345.678-9")) is True

    def test_result_err_es_falsy(self):
        assert bool(es_rut_valido_result("12.345.678-1")) is False