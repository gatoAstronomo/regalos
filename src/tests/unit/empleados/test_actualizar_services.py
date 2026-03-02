# tests/unit/empleados/test_actualizar_services.py
#
# UC-04: Modificar datos de empleado o hijo — capa de servicios
#
# Escenarios críticos por contexto operativo no técnico:
#   - Actualización exitosa persiste en BD y retorna Ok
#   - Empleado/hijo inexistente → error controlado (no stacktrace)
#   - Hijo archivado → bloqueada la edición (datos obsoletos no se editan)
#   - La BD tiene triggers que también rechazan fechas futuras (capa doble)
#   - Un ID adulterado o de navegación incorrecta nunca produce excepción
# =============================================================================

import pytest
from bienstar.core.result import ErrorCodigo, Ok
from bienstar.empleados.models import ActualizarEmpleadoInput, ActualizarHijoInput
from bienstar.empleados.services import actualizar_empleado, actualizar_hijo


# ────────────────────────────────────────────────────────────────────────────
# Helpers
# ────────────────────────────────────────────────────────────────────────────

def _emp_cmd(**kwargs) -> ActualizarEmpleadoInput:
    defaults = {
        "nombre":        "JUAN PÉREZ MODIFICADO",
        "fecha_nac":     "1975-03-20",
        "sexo":          "MASCULINO",
        "tipo_contrato": "PLANTA",
        "fecha_inicio":  "2010-01-01",
    }
    r = ActualizarEmpleadoInput.crear(**{**defaults, **kwargs})
    assert r.ok, f"Helper inválido: {r.mensaje}"
    return r.valor


def _hijo_cmd(**kwargs) -> ActualizarHijoInput:
    defaults = {
        "nombre":    "PEDRO PÉREZ MODIFICADO",
        "fecha_nac": "2012-03-10",
        "sexo":      "MASCULINO",
    }
    r = ActualizarHijoInput.crear(**{**defaults, **kwargs})
    assert r.ok, f"Helper inválido: {r.mensaje}"
    return r.valor


def _archivar_hijo(db, hij_id: int) -> None:
    db.execute("UPDATE hijo SET hij_activo = 0 WHERE hij_id = ?", (hij_id,))
    db.commit()


# ────────────────────────────────────────────────────────────────────────────
# actualizar_empleado — casos exitosos
# ────────────────────────────────────────────────────────────────────────────

class TestActualizarEmpleadoExitoso:

    def test_actualizacion_retorna_ok(self, db_con_empleados):
        """emp_id=1 (Juan Pérez) existe y los datos son válidos."""
        resultado = actualizar_empleado(_emp_cmd(), emp_id=1, conn=db_con_empleados)
        assert resultado.ok

    def test_nombre_persiste_en_bd(self, db_con_empleados):
        actualizar_empleado(_emp_cmd(nombre="JUAN NUEVO NOMBRE"), emp_id=1, conn=db_con_empleados)
        row = db_con_empleados.execute(
            "SELECT per_nombre FROM persona p "
            "JOIN empleado e ON p.per_id = e.per_id "
            "WHERE e.emp_id = 1"
        ).fetchone()
        assert row["per_nombre"] == "JUAN NUEVO NOMBRE"

    def test_tipo_contrato_persiste_en_bd(self, db_con_empleados):
        actualizar_empleado(_emp_cmd(tipo_contrato="CONTRATA"), emp_id=1, conn=db_con_empleados)
        row = db_con_empleados.execute(
            "SELECT emp_tipo_contrato FROM empleado WHERE emp_id = 1"
        ).fetchone()
        assert row["emp_tipo_contrato"] == "CONTRATA"

    def test_fecha_nac_persiste_en_bd(self, db_con_empleados):
        actualizar_empleado(_emp_cmd(fecha_nac="1980-06-15"), emp_id=1, conn=db_con_empleados)
        row = db_con_empleados.execute(
            "SELECT per_fecha_nac FROM persona p "
            "JOIN empleado e ON p.per_id = e.per_id "
            "WHERE e.emp_id = 1"
        ).fetchone()
        assert row["per_fecha_nac"] == "1980-06-15"

    def test_salud_persiste_cuando_se_proporciona(self, db_con_empleados):
        actualizar_empleado(_emp_cmd(salud="CONSALUD"), emp_id=1, conn=db_con_empleados)
        row = db_con_empleados.execute(
            "SELECT per_salud FROM persona p "
            "JOIN empleado e ON p.per_id = e.per_id "
            "WHERE e.emp_id = 1"
        ).fetchone()
        assert row["per_salud"] == "CONSALUD"

    def test_actualizacion_no_altera_rut(self, db_con_empleados):
        """
        Actualizar empleado NO debe cambiar el RUT bajo ninguna circunstancia.
        El RUT es inmutable en este servicio (solo corregir_rut lo toca).
        """
        rut_original = db_con_empleados.execute(
            "SELECT per_rut FROM persona p JOIN empleado e ON p.per_id = e.per_id WHERE e.emp_id = 1"
        ).fetchone()["per_rut"]

        actualizar_empleado(_emp_cmd(), emp_id=1, conn=db_con_empleados)

        rut_posterior = db_con_empleados.execute(
            "SELECT per_rut FROM persona p JOIN empleado e ON p.per_id = e.per_id WHERE e.emp_id = 1"
        ).fetchone()["per_rut"]
        assert rut_original == rut_posterior

    def test_empleado_inactivo_puede_actualizarse(self, db_con_empleados):
        """
        Ana Gómez (emp_id=2) está inactiva pero la encargada puede
        corregir datos históricos. No debe bloquearse la actualización.
        """
        resultado = actualizar_empleado(_emp_cmd(nombre="ANA GÓMEZ CORREGIDA"), emp_id=2, conn=db_con_empleados)
        assert resultado.ok


# ────────────────────────────────────────────────────────────────────────────
# actualizar_empleado — empleado no encontrado
# ────────────────────────────────────────────────────────────────────────────

class TestActualizarEmpleadoNoEncontrado:

    def test_emp_id_inexistente_retorna_err(self, db_con_empleados):
        resultado = actualizar_empleado(_emp_cmd(), emp_id=9999, conn=db_con_empleados)
        assert not resultado.ok

    def test_emp_id_inexistente_codigo_no_encontrado(self, db_con_empleados):
        resultado = actualizar_empleado(_emp_cmd(), emp_id=9999, conn=db_con_empleados)
        assert resultado.codigo == ErrorCodigo.NO_ENCONTRADO

    def test_emp_id_zero_retorna_err(self, db_con_empleados):
        resultado = actualizar_empleado(_emp_cmd(), emp_id=0, conn=db_con_empleados)
        assert not resultado.ok

    def test_emp_inexistente_no_modifica_bd(self, db_con_empleados):
        """Un intento fallido no debe alterar ningún registro existente."""
        nombre_antes = db_con_empleados.execute(
            "SELECT per_nombre FROM persona p JOIN empleado e ON p.per_id = e.per_id WHERE e.emp_id = 1"
        ).fetchone()["per_nombre"]

        actualizar_empleado(_emp_cmd(nombre="INTENTO FALLIDO"), emp_id=9999, conn=db_con_empleados)

        nombre_despues = db_con_empleados.execute(
            "SELECT per_nombre FROM persona p JOIN empleado e ON p.per_id = e.per_id WHERE e.emp_id = 1"
        ).fetchone()["per_nombre"]
        assert nombre_antes == nombre_despues


# ────────────────────────────────────────────────────────────────────────────
# actualizar_hijo — casos exitosos
# ────────────────────────────────────────────────────────────────────────────

class TestActualizarHijoExitoso:

    def test_actualizacion_retorna_ok(self, db_con_hijos):
        """hij_id=1 (Pedro Pérez) existe y los datos son válidos."""
        resultado = actualizar_hijo(_hijo_cmd(), hij_id=1, conn=db_con_hijos)
        assert resultado.ok

    def test_nombre_hijo_persiste_en_bd(self, db_con_hijos):
        actualizar_hijo(_hijo_cmd(nombre="PEDRO NOMBRE NUEVO"), hij_id=1, conn=db_con_hijos)
        row = db_con_hijos.execute(
            "SELECT per_nombre FROM persona p "
            "JOIN hijo h ON p.per_id = h.per_id "
            "WHERE h.hij_id = 1"
        ).fetchone()
        assert row["per_nombre"] == "PEDRO NOMBRE NUEVO"

    def test_sexo_hijo_persiste_en_bd(self, db_con_hijos):
        actualizar_hijo(_hijo_cmd(sexo="FEMENINO"), hij_id=1, conn=db_con_hijos)
        row = db_con_hijos.execute(
            "SELECT per_sexo FROM persona p "
            "JOIN hijo h ON p.per_id = h.per_id "
            "WHERE h.hij_id = 1"
        ).fetchone()
        assert row["per_sexo"] == "FEMENINO"

    def test_fecha_nac_hijo_persiste_en_bd(self, db_con_hijos):
        actualizar_hijo(_hijo_cmd(fecha_nac="2013-07-20"), hij_id=1, conn=db_con_hijos)
        row = db_con_hijos.execute(
            "SELECT per_fecha_nac FROM persona p "
            "JOIN hijo h ON p.per_id = h.per_id "
            "WHERE h.hij_id = 1"
        ).fetchone()
        assert row["per_fecha_nac"] == "2013-07-20"

    def test_actualizacion_no_altera_rut_hijo(self, db_con_hijos):
        """RUT del hijo no debe cambiar al actualizar datos personales."""
        rut_original = db_con_hijos.execute(
            "SELECT per_rut FROM persona p JOIN hijo h ON p.per_id = h.per_id WHERE h.hij_id = 1"
        ).fetchone()["per_rut"]

        actualizar_hijo(_hijo_cmd(), hij_id=1, conn=db_con_hijos)

        rut_posterior = db_con_hijos.execute(
            "SELECT per_rut FROM persona p JOIN hijo h ON p.per_id = h.per_id WHERE h.hij_id = 1"
        ).fetchone()["per_rut"]
        assert rut_original == rut_posterior


# ────────────────────────────────────────────────────────────────────────────
# actualizar_hijo — hijo archivado → bloqueado
# ────────────────────────────────────────────────────────────────────────────

class TestActualizarHijoArchivado:

    def test_hijo_archivado_retorna_err(self, db_con_hijos):
        """
        CRÍTICO: Un hijo archivado (hij_activo=0) no debe poder editarse.
        Editar datos de un registro archivado causaría inconsistencia
        histórica. La encargada debería restaurar (si procede) antes de editar.
        """
        _archivar_hijo(db_con_hijos, 1)
        resultado = actualizar_hijo(_hijo_cmd(), hij_id=1, conn=db_con_hijos)
        assert not resultado.ok

    def test_hijo_archivado_codigo_valor_invalido(self, db_con_hijos):
        _archivar_hijo(db_con_hijos, 1)
        resultado = actualizar_hijo(_hijo_cmd(), hij_id=1, conn=db_con_hijos)
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_hijo_archivado_no_modifica_bd(self, db_con_hijos):
        """El intento fallido no debe alterar el registro archivado."""
        nombre_antes = db_con_hijos.execute(
            "SELECT per_nombre FROM persona p JOIN hijo h ON p.per_id = h.per_id WHERE h.hij_id = 1"
        ).fetchone()["per_nombre"]

        _archivar_hijo(db_con_hijos, 1)
        actualizar_hijo(_hijo_cmd(nombre="INTENTO"), hij_id=1, conn=db_con_hijos)

        nombre_despues = db_con_hijos.execute(
            "SELECT per_nombre FROM persona p JOIN hijo h ON p.per_id = h.per_id WHERE h.hij_id = 1"
        ).fetchone()["per_nombre"]
        assert nombre_antes == nombre_despues


# ────────────────────────────────────────────────────────────────────────────
# actualizar_hijo — hijo no encontrado
# ────────────────────────────────────────────────────────────────────────────

class TestActualizarHijoNoEncontrado:

    def test_hij_id_inexistente_retorna_err(self, db_con_hijos):
        resultado = actualizar_hijo(_hijo_cmd(), hij_id=9999, conn=db_con_hijos)
        assert not resultado.ok

    def test_hij_id_inexistente_codigo_no_encontrado(self, db_con_hijos):
        resultado = actualizar_hijo(_hijo_cmd(), hij_id=9999, conn=db_con_hijos)
        assert resultado.codigo == ErrorCodigo.NO_ENCONTRADO

    def test_hij_id_zero_retorna_err(self, db_con_hijos):
        resultado = actualizar_hijo(_hijo_cmd(), hij_id=0, conn=db_con_hijos)
        assert not resultado.ok


# ────────────────────────────────────────────────────────────────────────────
# Protección de la segunda capa: trigger de BD rechaza fecha futura
# ────────────────────────────────────────────────────────────────────────────

class TestProteccionDobleCapa:

    def test_fecha_nac_futura_rechazada_antes_de_bd(self, db_con_hijos):
        """
        La primera capa (ActualizarHijoInput) rechaza fecha futura.
        Este test verifica que el rechazo ocurre EN EL MODELO, no en la BD.
        Es decir, la validación de negocio precede al acceso a datos.
        """
        r = ActualizarHijoInput.crear(
            nombre="PEDRO",
            fecha_nac="2099-01-01",
            sexo="MASCULINO",
        )
        # Si llegaramos a llamar actualizar_hijo con esta fecha, la BD
        # también la rechazaría vía trigger. La primera línea de defensa
        # es el modelo. Verificamos que el modelo rechaza primero.
        assert not r.ok
        assert r.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_empleado_fecha_nac_futura_rechazada_antes_de_bd(self, db_con_empleados):
        """Idéntico para ActualizarEmpleadoInput."""
        r = ActualizarEmpleadoInput.crear(
            nombre="JUAN",
            fecha_nac="2099-01-01",
            sexo="MASCULINO",
            tipo_contrato="PLANTA",
            fecha_inicio="2020-01-01",
        )
        assert not r.ok
        assert r.codigo == ErrorCodigo.VALOR_INVALIDO
