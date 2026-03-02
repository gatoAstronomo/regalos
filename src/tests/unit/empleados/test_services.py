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

    def test_rut_duplicado_activo_retorna_err(self, db):
        registrar_empleado(cmd_valido(), db)
        resultado = registrar_empleado(cmd_valido(), db)  # mismo RUT, empleado activo
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.RUT_DUPLICADO

    def test_rut_duplicado_activo_no_crea_persona_huerfana(self, db):
        """Verifica que no se insertan filas nuevas en fallo por duplicado activo."""
        registrar_empleado(cmd_valido(), db)
        registrar_empleado(cmd_valido(), db)
        count = db.execute("SELECT COUNT(*) FROM persona").fetchone()[0]
        assert count == 1   # solo la primera inserción

    def test_reactivar_empleado_inactivo_retorna_ok(self, db):
        """Caso B: dar de baja + re-registrar debe reactivar con datos nuevos."""
        from bienstar.empleados.services import dar_de_baja_empleado
        primer = registrar_empleado(cmd_valido(), db)
        emp_id_original = primer.valor.emp_id
        dar_de_baja_empleado(emp_id_original, "2026-01-01", db)

        resultado = registrar_empleado(
            cmd_valido(nombre="JUAN PÉREZ ACTUALIZADO", tipo_contrato="CONTRATA"),
            db,
        )
        assert resultado.ok
        assert resultado.valor.emp_id == emp_id_original  # mismo emp_id conservado
        assert resultado.valor.nombre == "JUAN PÉREZ ACTUALIZADO"
        assert resultado.valor.tipo_contrato == "CONTRATA"

    def test_reactivar_empleado_inactivo_queda_activo_en_bd(self, db):
        """Caso B: el registro en empleado queda con emp_activo=1 tras reactivación."""
        from bienstar.empleados.services import dar_de_baja_empleado
        primer = registrar_empleado(cmd_valido(), db)
        dar_de_baja_empleado(primer.valor.emp_id, "2026-01-01", db)
        registrar_empleado(cmd_valido(), db)

        row = db.execute("SELECT emp_activo, emp_fecha_baja FROM empleado").fetchone()
        assert row["emp_activo"] == 1
        assert row["emp_fecha_baja"] is None

    def test_reactivar_conserva_fila_unica_en_empleado(self, db):
        """Caso B: no se crea un segundo registro de empleado, se reutiliza el existente."""
        from bienstar.empleados.services import dar_de_baja_empleado
        primer = registrar_empleado(cmd_valido(), db)
        dar_de_baja_empleado(primer.valor.emp_id, "2026-01-01", db)
        registrar_empleado(cmd_valido(), db)

        count = db.execute("SELECT COUNT(*) FROM empleado").fetchone()[0]
        assert count == 1

    def test_empleado_queda_activo_por_defecto(self, db):
        registrar_empleado(cmd_valido(), db)
        activo = db.execute("SELECT emp_activo FROM empleado").fetchone()[0]
        assert activo == 1
