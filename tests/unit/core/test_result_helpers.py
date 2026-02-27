# tests/unit/core/test_result_helpers.py
import pytest
from src.bienstar.core.result import ErrorCodigo, buscar_uno, listar_todos
from src.bienstar.empleados.models import EmpleadoActivo


class TestBuscarUno:
    def test_retorna_ok_cuando_existe(self, db_con_empleados):
        resultado = buscar_uno(
            db_con_empleados,
            "SELECT * FROM v_empleados_activos WHERE per_rut = ?",
            ("12345678-5",),
            EmpleadoActivo.desde_row,
            "Empleado no encontrado",
        )
        assert resultado.ok == True
        assert resultado.valor.rut == "12345678-5"

    def test_retorna_err_cuando_no_existe(self, db_con_empleados):
        resultado = buscar_uno(
            db_con_empleados,
            "SELECT * FROM v_empleados_activos WHERE per_rut = ?",
            ("00000000-0",),
            EmpleadoActivo.desde_row,
            "Empleado 00000000-0 no encontrado",
        )
        assert not resultado
        assert resultado.codigo == ErrorCodigo.NO_ENCONTRADO
        assert "00000000-0" in resultado.mensaje

    def test_retorna_err_bd_ante_sql_invalido(self, db_con_empleados):
        resultado = buscar_uno(
            db_con_empleados,
            "SELECT * FROM tabla_inexistente WHERE x = ?",
            ("x",),
            EmpleadoActivo.desde_row,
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
            EmpleadoActivo.desde_row,
        )
        assert isinstance(empleados, list)
        assert len(empleados) >= 1
        assert all(isinstance(e, EmpleadoActivo) for e in empleados)

    def test_retorna_lista_vacia_sin_datos(self, db_con_empleados):
        """Lista vacía es resultado válido — NO es un error."""
        empleados = listar_todos(
            db_con_empleados,
            "SELECT * FROM v_empleados_activos WHERE per_rut = ?",
            ("rut_inexistente",),
            EmpleadoActivo.desde_row,
        )
        assert empleados == []