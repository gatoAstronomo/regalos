import pytest
from src.bienstar.db.connection import get_test_connection
from src.bienstar.core.result import Err, ErrorCodigo, Ok, Result
from src.bienstar.empleados.models import NuevoEmpleadoCmd
from src.bienstar.empleados.services import registrar_empleado


@pytest.fixture
def db(monkeypatch):
    """
    BD en memoria aislada por test.
    monkeypatch reemplaza get_connection() para que el service
    use esta BD en lugar de la real.
    """
    conn = get_test_connection()
    import src.bienstar.empleados.services as svc
    monkeypatch.setattr(svc, "get_connection", lambda: conn)
    yield conn
    conn.close()


def cmd_valido(**kwargs) -> NuevoEmpleadoCmd:
    """Comando base válido — sobreescribir campos para casos negativos."""
    defaults = {
        "rut":           "12345678-9",   # ← ajustar a un RUT real válido
        "nombre":        "Juan Pérez",
        "fecha_nac":     "1990-05-15",
        "sexo":          "MASCULINO",
        "tipo_contrato": "PLANTA",
        "fecha_inicio":  "2020-01-01",
    }
    return NuevoEmpleadoCmd(**{**defaults, **kwargs})


class TestRegistrarEmpleado:

    def test_registro_exitoso_retorna_ok(self, db):
        resultado = registrar_empleado(cmd_valido())
        assert resultado.ok
        assert resultado.valor.emp_id > 0
        assert resultado.valor.per_id > 0

    def test_registro_persiste_en_persona_y_empleado(self, db):
        registrar_empleado(cmd_valido())
        persona  = db.execute("SELECT COUNT(*) FROM persona").fetchone()[0]
        empleado = db.execute("SELECT COUNT(*) FROM empleado").fetchone()[0]
        assert persona == 1
        assert empleado == 1

    def test_rut_duplicado_retorna_err(self, db):
        registrar_empleado(cmd_valido())
        resultado = registrar_empleado(cmd_valido())  # mismo RUT
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.RUT_DUPLICADO

    def test_rut_duplicado_no_crea_persona_huerfana(self, db):
        """Verifica que el rollback funciona: 0 personas nuevas en fallo."""
        registrar_empleado(cmd_valido())
        registrar_empleado(cmd_valido())
        count = db.execute("SELECT COUNT(*) FROM persona").fetchone()[0]
        assert count == 1   # solo la primera inserción

    def test_rut_invalido_no_toca_la_bd(self, db):
        resultado = registrar_empleado(cmd_valido(rut="12345678-9"))
        assert not resultado           # __bool__ False confirma que es Err
        assert isinstance(resultado, Err)          # narrowing explícito
        assert resultado.codigo == ErrorCodigo.RUT_INVALIDO

    def test_campo_requerido_vacio(self, db):
        resultado = registrar_empleado(cmd_valido(nombre=""))
        assert resultado.ok is False
        assert resultado.codigo == ErrorCodigo.CAMPO_REQUERIDO

    def test_tipo_contrato_invalido(self, db):
        resultado = registrar_empleado(cmd_valido(tipo_contrato="HONORARIO"))
        assert resultado.ok is False
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_fecha_nac_futura(self, db):
        resultado = registrar_empleado(cmd_valido(fecha_nac="2099-01-01"))
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_empleado_queda_activo_por_defecto(self, db):
        registrar_empleado(cmd_valido())
        activo = db.execute("SELECT emp_activo FROM empleado").fetchone()[0]
        assert activo == 1
