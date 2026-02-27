import pytest
from src.bienstar.core.result import Ok, Err, ErrorCodigo


class TestOk:
    def test_es_truthy(self):
        assert Ok(42)

    def test_ok_es_true(self):
        assert Ok("dato").ok is True

    def test_valor_accesible(self):
        assert Ok([1, 2, 3]).valor == [1, 2, 3]

    def test_inmutable(self):
        """Ok es frozen — no debe permitir reasignación."""
        resultado = Ok(10)
        with pytest.raises(Exception):
            resultado.valor = 99  # type: ignore

class TestErr:
    def test_es_falsy(self):
        assert not Err(ErrorCodigo.RUT_INVALIDO, "mensaje")

    def test_ok_es_false(self):
        assert Err(ErrorCodigo.CAMPO_REQUERIDO, "x").ok is False

    def test_mensaje_accesible(self):
        err = Err(ErrorCodigo.RUT_INVALIDO, "RUT inválido: 12345678-0")
        assert "12345678-0" in err.mensaje

    def test_codigo_accesible(self):
        err = Err(ErrorCodigo.RUT_DUPLICADO, "ya existe")
        assert err.codigo == ErrorCodigo.RUT_DUPLICADO

    def test_inmutable(self):
        err = Err(ErrorCodigo.ERROR_BD, "fallo")
        with pytest.raises(Exception):
            err.mensaje = "otro"  # type: ignore


class TestPatronGuarda:
    """
    Verifica el patrón idiomático de consumo.
    Si esto falla, TODA la capa de servicio usa el patrón incorrectamente.
    """
    def test_patron_if_resultado(self):
        resultado = Ok("dato")
        if resultado:
            valor = resultado.valor
        else:
            valor = None
        assert valor == "dato"

    def test_patron_if_err(self):
        resultado = Err(ErrorCodigo.NO_ENCONTRADO, "no existe")
        if resultado:
            valor = resultado.valor
        else:
            valor = resultado.mensaje
        assert valor == "no existe"