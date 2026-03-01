# =============================================================================
# tests/unit/empleados/test_baja_y_registro_hijo.py
#
# TDD — FASE RED: Tests escritos ANTES de la implementación.
# Fallarán hasta que existan en empleados/services.py:
#   - registrar_hijo(cmd, emp_id, conn)
#   - dar_de_baja_empleado(emp_id, fecha_baja, conn)
#
# TRAZABILIDAD:
#
# registrar_hijo:
#   RF-MVP-03  → Hijo tiene RUT único, nombre, fecha_nac, sexo
#   RN-MVP-01  → RUT con DV válido
#   RN-MVP-02  → RUT único en todo el sistema (tabla persona)
#   RN-MVP-04  → Un hijo solo asociado a un empleado (UNIQUE per_id en hijo)
#   RNF-MVP-03 → Transacción atómica: persona + hijo en una sola operación
#
# dar_de_baja_empleado:
#   RF-MVP-02  → Soft delete: emp_activo=FALSE, emp_fecha_baja registrada
#   RN-MVP-11  → Empleado archivado: sus hijos no generan elegibilidad nueva
#   RN-MVP-12  → NUNCA eliminar físicamente; persona permanece en BD
#   RNF-MVP-01 → Confirmación antes de la acción (la UI la pide; el servicio
#                retorna Err si el empleado ya está dado de baja)
# =============================================================================
import pytest
import sqlite3
from datetime import date

from bienstar.core.result import ErrorCodigo
from bienstar.empleados.models import NuevoHijoInput       # ← RED hasta crear
from bienstar.empleados.services import (                  # ← RED hasta crear
    registrar_hijo,
    dar_de_baja_empleado,
)
from bienstar.regalos.services import obtener_hijos_elegibles


# ---------------------------------------------------------------------------
# Helpers de test
# ---------------------------------------------------------------------------

def _cmd_hijo(**kwargs) -> NuevoHijoInput:
    """Construye un NuevoHijoInput válido. Falla alto y claro si los datos base son inválidos."""
    defaults = {
        "rut":       "98765432-5",
        "nombre":    "PEDRO PÉREZ",
        "fecha_nac": "2012-06-15",
        "sexo":      "MASCULINO",
    }
    resultado = NuevoHijoInput.crear(**{**defaults, **kwargs})
    assert resultado.ok, f"_cmd_hijo() produjo datos inválidos: {resultado.mensaje}"
    return resultado.valor


# ===========================================================================
# UC-02: registrar_hijo
# ===========================================================================

class TestRegistrarHijo:

    def test_registro_exitoso_retorna_ok(self, db_con_empleados):
        """Camino feliz: hijo registrado bajo empleado activo."""
        resultado = registrar_hijo(_cmd_hijo(), emp_id=1, conn=db_con_empleados)
        assert resultado.ok

    def test_registro_persiste_en_persona_y_hijo(self, db_con_empleados):
        """
        RNF-MVP-03: transacción atómica.
        Si se inserta en persona pero falla en hijo, debe hacer rollback.
        Este test verifica que AMBAS tablas reciben la inserción correcta.
        """
        registrar_hijo(_cmd_hijo(), emp_id=1, conn=db_con_empleados)
        # db_con_empleados ya tenía 2 personas; ahora debe haber 3
        total_personas = db_con_empleados.execute(
            "SELECT COUNT(*) FROM persona"
        ).fetchone()[0]
        total_hijos = db_con_empleados.execute(
            "SELECT COUNT(*) FROM hijo"
        ).fetchone()[0]
        assert total_personas == 3, "Debe existir una persona nueva para el hijo"
        assert total_hijos    == 1, "Debe existir exactamente un registro en hijo"

    def test_rut_duplicado_retorna_err_rut_duplicado(self, db_con_empleados):
        """
        RN-MVP-02: RUT único en todo el sistema.
        El mismo RUT no puede registrarse dos veces, ni siquiera en hijo/persona.
        """
        registrar_hijo(_cmd_hijo(), emp_id=1, conn=db_con_empleados)
        resultado = registrar_hijo(_cmd_hijo(), emp_id=1, conn=db_con_empleados)
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.RUT_DUPLICADO

    def test_rut_duplicado_no_crea_persona_huerfana(self, db_con_empleados):
        """
        RNF-MVP-03: rollback total. Si el RUT está duplicado,
        NO debe quedar una persona sin fila en hijo.
        """
        registrar_hijo(_cmd_hijo(), emp_id=1, conn=db_con_empleados)
        registrar_hijo(_cmd_hijo(), emp_id=1, conn=db_con_empleados)  # duplicado
        # Solo debe haber 3 personas (2 originales + 1 hijo exitoso)
        total = db_con_empleados.execute(
            "SELECT COUNT(*) FROM persona"
        ).fetchone()[0]
        assert total == 3

    def test_empleado_inexistente_retorna_err(self, db_con_empleados):
        """
        RF-MVP-03: hijo debe estar asociado a un empleado que existe.
        FK emp_id → empleado debe proteger esta regla.
        """
        resultado = registrar_hijo(_cmd_hijo(), emp_id=99999, conn=db_con_empleados)
        assert not resultado.ok

    def test_persona_ya_registrada_como_hijo_de_otro_empleado(self, db_con_empleados):
        """
        RN-MVP-04: UNIQUE per_id en tabla hijo.
        Un hijo no puede estar asociado a dos empleados simultáneamente.
        Escenario: ambos padres trabajan en la municipalidad.
        """
        registrar_hijo(_cmd_hijo(), emp_id=1, conn=db_con_empleados)
        # Intentar registrar el mismo hijo (mismo RUT) bajo otro empleado
        resultado = registrar_hijo(_cmd_hijo(), emp_id=2, conn=db_con_empleados)
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.RUT_DUPLICADO

    def test_hijo_de_empleado_inactivo_se_puede_registrar(self, db_con_empleados):
        """
        RF-MVP-03: el registro de un hijo no requiere que el empleado esté activo.
        RN-MVP-11 solo aplica a ELEGIBILIDAD (no aparecer en consultas),
        no al registro histórico de datos.
        emp_id=2 (ANA GÓMEZ) está INACTIVO en el fixture.
        """
        resultado = registrar_hijo(_cmd_hijo(), emp_id=2, conn=db_con_empleados)
        assert resultado.ok


# ===========================================================================
# UC-05: dar_de_baja_empleado
# ===========================================================================

class TestDarDeBajaEmpleado:

    def test_baja_exitosa_retorna_ok(self, db_con_empleados):
        resultado = dar_de_baja_empleado(
            emp_id=1, fecha_baja="2026-03-01", conn=db_con_empleados
        )
        assert resultado.ok

    def test_baja_pone_activo_en_false(self, db_con_empleados):
        """RF-MVP-02: campo emp_activo pasa a FALSE (0)."""
        dar_de_baja_empleado(emp_id=1, fecha_baja="2026-03-01", conn=db_con_empleados)
        activo = db_con_empleados.execute(
            "SELECT emp_activo FROM empleado WHERE emp_id=1"
        ).fetchone()[0]
        assert activo == 0

    def test_baja_registra_fecha(self, db_con_empleados):
        """RF-MVP-02: emp_fecha_baja queda registrada."""
        dar_de_baja_empleado(emp_id=1, fecha_baja="2026-03-01", conn=db_con_empleados)
        fecha = db_con_empleados.execute(
            "SELECT emp_fecha_baja FROM empleado WHERE emp_id=1"
        ).fetchone()[0]
        assert fecha == "2026-03-01"

    def test_empleado_dado_de_baja_desaparece_de_vista_activos(self, db_con_empleados):
        """
        RF-MVP-02: vistas por defecto muestran solo empleados activos.
        Tras la baja, el empleado no debe aparecer en v_empleados_activos.
        """
        dar_de_baja_empleado(emp_id=1, fecha_baja="2026-03-01", conn=db_con_empleados)
        row = db_con_empleados.execute(
            "SELECT * FROM v_empleados_activos WHERE per_rut='123456785'"
        ).fetchone()
        assert row is None, "Empleado dado de baja no debe aparecer en v_empleados_activos"

    def test_persona_permanece_en_bd_despues_de_baja(self, db_con_empleados):
        """
        RN-MVP-12: soft delete obligatorio.
        La fila en persona NO se elimina físicamente. Solo el empleado queda inactivo.
        """
        dar_de_baja_empleado(emp_id=1, fecha_baja="2026-03-01", conn=db_con_empleados)
        persona = db_con_empleados.execute(
            "SELECT per_id FROM persona WHERE per_rut='123456785'"
        ).fetchone()
        assert persona is not None, "RN-MVP-12: persona NO debe eliminarse físicamente"

    def test_hijos_de_empleado_inactivo_no_son_elegibles(self, db_con_hijos):
        """
        RN-MVP-11: empleado archivado → sus hijos NO generan elegibilidad.
        Este es el test más crítico del módulo de regalos para un sistema gubernamental.
        Un empleado dado de baja NO debe generar beneficios para sus hijos.
        db_con_hijos tiene: Pedro Pérez (hijo del emp_id=1, activo) → elegible
        Después de dar de baja al emp_id=1, Pedro no debe aparecer en listar_hijos_elegibles.
        """
        año = date.today().year
        # Verificar que Pedro ES elegible ANTES de la baja
        elegibles_antes = obtener_hijos_elegibles(db_con_hijos, año)
        ruts_antes = [r["per_rut"] for r in elegibles_antes]
        assert "987654325" in ruts_antes, "Pedro debe ser elegible antes de la baja"

        # Dar de baja al empleado padre
        dar_de_baja_empleado(emp_id=1, fecha_baja="2026-03-01", conn=db_con_hijos)

        # Verificar que Pedro ya NO es elegible DESPUÉS de la baja
        elegibles_despues = obtener_hijos_elegibles(db_con_hijos, año)
        ruts_despues = [r["per_rut"] for r in elegibles_despues]
        assert "987654325" not in ruts_despues, (
            "RN-MVP-11: hijos de empleado inactivo NO deben ser elegibles. "
            "Esto es crítico para un sistema gubernamental de beneficios."
        )

    def test_fecha_baja_anterior_a_inicio_retorna_err(self, db_con_empleados):
        """
        RNF-MVP-03 + chk_fecha_baja en BD.
        La fecha de baja no puede ser anterior a la fecha de ingreso.
        emp_id=1 tiene fecha_inicio='2010-01-01'.
        """
        resultado = dar_de_baja_empleado(
            emp_id=1, fecha_baja="2009-12-31", conn=db_con_empleados
        )
        assert not resultado.ok

    def test_empleado_no_encontrado_retorna_err(self, db_con_empleados):
        """RNF-MVP-01: mensaje de error claro para el operador."""
        resultado = dar_de_baja_empleado(
            emp_id=99999, fecha_baja="2026-03-01", conn=db_con_empleados
        )
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.NO_ENCONTRADO

    def test_dar_de_baja_empleado_ya_inactivo_retorna_err(self, db_con_empleados):
        """
        RNF-MVP-01: idempotencia defensiva.
        Si el empleado ya está inactivo, el sistema debe indicarlo
        en lugar de actualizar silenciosamente.
        emp_id=2 (ANA GÓMEZ) ya está inactiva en el fixture.
        """
        resultado = dar_de_baja_empleado(
            emp_id=2, fecha_baja="2026-03-01", conn=db_con_empleados
        )
        assert not resultado.ok
