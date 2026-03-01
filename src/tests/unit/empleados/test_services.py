import pytest
from bienstar.core.result import ErrorCodigo, Ok
from bienstar.empleados.models import NuevoEmpleadoInput
from bienstar.empleados.services import registrar_empleado


def cmd_valido(**kwargs) -> NuevoEmpleadoInput:
    """
    Comando base válido para tests — sobreescribir campos para casos negativos.
    Llama a .crear() y desenvuelve el Result. Si los datos base son inválidos
    el test falla aquí con mensaje claro, no en el assert del caso de prueba.
    """
    defaults = {
        "rut":           "16530195-1",
        "nombre":        "JUAN PÉREZ",
        "fecha_nac":     "1990-05-15",
        "sexo":          "MASCULINO",
        "tipo_contrato": "PLANTA",
        "fecha_inicio":  "2020-01-01",
        "salud":         "FONASA",
        # salud NO va aquí — no es parte de NuevoEmpleadoInput
        # se registra en persona directamente en el servicio
    }
    resultado = NuevoEmpleadoInput.crear(**{**defaults, **kwargs})
    assert resultado.ok, f"cmd_valido() produjo datos inválidos: {resultado.mensaje}"
    return resultado.valor


class TestRegistrarEmpleado:

    def test_registro_exitoso_retorna_ok(self, db):
        resultado = registrar_empleado(cmd_valido(), db)
        assert resultado.ok

    def test_registro_persiste_en_persona_y_empleado(self, db):
        registrar_empleado(cmd_valido(), db)
        persona  = db.execute("SELECT COUNT(*) FROM persona").fetchone()[0]
        empleado = db.execute("SELECT COUNT(*) FROM empleado").fetchone()[0]
        assert persona == 1
        assert empleado == 1

    def test_rut_duplicado_retorna_err(self, db):
        registrar_empleado(cmd_valido(), db)
        resultado = registrar_empleado(cmd_valido(), db)  # mismo RUT
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.RUT_DUPLICADO

    def test_rut_duplicado_no_crea_persona_huerfana(self, db):
        """Verifica que el rollback funciona: 0 personas nuevas en fallo."""
        registrar_empleado(cmd_valido(), db)
        registrar_empleado(cmd_valido(), db)
        count = db.execute("SELECT COUNT(*) FROM persona").fetchone()[0]
        assert count == 1   # solo la primera inserción

    def test_empleado_queda_activo_por_defecto(self, db):
        registrar_empleado(cmd_valido(), db)
        activo = db.execute("SELECT emp_activo FROM empleado").fetchone()[0]
        assert activo == 1
