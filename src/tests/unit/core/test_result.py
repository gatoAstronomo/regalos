import pytest
import sqlite3
from bienstar.core.result import Ok, Err, ErrorCodigo, buscar_uno, listar_todos
from bienstar.empleados.models import EmpleadoActivoRead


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


class TestBuscarUno:
    def test_retorna_ok_cuando_existe(self, db_con_empleados):
        resultado = buscar_uno(
            db_con_empleados,
            "SELECT * FROM v_empleados_activos WHERE per_rut = ?",
            ("123456785",),
            EmpleadoActivoRead.desde_row,
            "Empleado no encontrado",
        )
        assert resultado.ok == True
        assert resultado.valor.rut == "123456785"

    def test_retorna_err_cuando_no_existe(self, db_con_empleados):
        resultado = buscar_uno(
            db_con_empleados,
            "SELECT * FROM v_empleados_activos WHERE per_rut = ?",
            ("000000009",),
            EmpleadoActivoRead.desde_row,
            "Empleado 000000009 no encontrado",
        )
        assert not resultado
        assert resultado.codigo == ErrorCodigo.NO_ENCONTRADO
        assert "000000009" in resultado.mensaje

    def test_retorna_err_bd_ante_sql_invalido(self, db_con_empleados):
        resultado = buscar_uno(
            db_con_empleados,
            "SELECT * FROM tabla_inexistente WHERE x = ?",
            ("x",),
            EmpleadoActivoRead.desde_row,
            "no importa",
        )
        assert not resultado
        assert resultado.codigo == ErrorCodigo.ERROR_BD


class TestListarTodos:
    def test_retorna_lista_cuando_hay_datos(self, db_con_empleados):
        empleados = listar_todos(
            db_con_empleados,
            "SELECT * FROM v_empleados_activos",
            (),
            EmpleadoActivoRead.desde_row,
        )
        assert isinstance(empleados, list)
        assert len(empleados) >= 1
        assert all(isinstance(e, EmpleadoActivoRead) for e in empleados)

    def test_retorna_lista_vacia_sin_datos(self, db_con_empleados):
        """Lista vacía es resultado válido — NO es un error."""
        empleados = listar_todos(
            db_con_empleados,
            "SELECT * FROM v_empleados_activos WHERE per_rut = ?",
            ("rut_inexistente",),
            EmpleadoActivoRead.desde_row,
        )
        assert empleados == []

    def test_propaga_excepcion_bd_ante_sql_invalido(self, db_con_empleados):
        """
        Comportamiento documentado: listar_todos NO silencia errores de BD.
        Una tabla inexistente propaga sqlite3.OperationalError para que
        el llamador lo maneje. A diferencia de buscar_uno, NO devuelve Err.
        """
        with pytest.raises(sqlite3.OperationalError):
            listar_todos(
                db_con_empleados,
                "SELECT * FROM tabla_inexistente",
                (),
                EmpleadoActivoRead.desde_row,
            )