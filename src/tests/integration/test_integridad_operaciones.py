# =============================================================================
# tests/integration/test_integridad_operaciones.py
#
# PROPÓSITO: Verificar que las operaciones de corrección (UC-04, UC-04b, UC-04c)
# no producen inconsistencias en la BD. Estos tests surgen del análisis de los
# escenarios de error del operador identificados en el análisis de casos de uso.
#
# ESCENARIOS CUBIERTOS:
#
#   1. HIJO ARCHIVADO (UC-04c archivar_hijo):
#      - Hijo archivado desaparece de v_hijos_con_edad → no genera elegibilidad
#      - Archivar bloqueado si tiene regalos entregados/firmados
#      - Regalos planificados/comprados no bloquean el archivado
#      - Hij_activo=1 por defecto en la BD
#
#   2. REASIGNACIÓN DE HIJO (UC-04b reasignar_hijo):
#      - Hijo reasignado aparece bajo nuevo empleado en v_hijos_con_edad
#      - Reasignación bloqueada si tiene regalos entregados/firmados
#      - Regalos planificados se conservan tras reasignación
#      - Hijo archivado no puede reasignarse
#
#   3. CORRECCIÓN DE RUT (UC-04 corregir_rut):
#      - RUT se actualiza correctamente si no hay regalos consolidados
#      - Corrección bloqueada si hijo tiene regalos entregados o firmados
#      - RUT duplicado retorna error claro
#
#   4. VISTA v_hijos_con_edad (schema):
#      - Hijo activo bajo empleado activo → aparece
#      - Hijo archivado (hij_activo=0) → NO aparece
#      - Hijo activo bajo empleado inactivo → NO aparece (RN-MVP-11)
#
# TRAZABILIDAD:
#   RF-MVP-02  → soft delete; registros nunca se eliminan físicamente
#   RF-MVP-03  → hijo permanece en sistema indefinidamente
#   RN-MVP-04  → un hijo asociado a un empleado a la vez
#   RN-MVP-11  → empleado archivado → sin elegibilidad para hijos
#   RN-MVP-12  → soft delete obligatorio
#   UC-04b     → reasignar_hijo
#   UC-04c     → archivar_hijo
# =============================================================================
import sqlite3
import pytest

from tests._catalogo_ruts import EMP, HIJ
from bienstar.core.result import ErrorCodigo
from bienstar.empleados.services import (
    archivar_hijo,
    corregir_rut,
    reasignar_hijo,
)
from bienstar.regalos.services import planificar_regalo


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _crear_empleado(db: sqlite3.Connection, rut: str, activo: bool = True) -> tuple[int, int]:
    """Crea persona + empleado. Retorna (per_id, emp_id)."""
    cur = db.execute(
        """INSERT INTO persona (per_rut, per_nombre, per_fecha_nac, per_sexo)
           VALUES (?, 'EMPLEADO TEST', '1980-01-01', 'MASCULINO')""",
        (rut,),
    )
    per_id = cur.lastrowid
    cur = db.execute(
        """INSERT INTO empleado (per_id, emp_tipo_contrato, emp_fecha_inicio, emp_activo)
           VALUES (?, 'PLANTA', '2010-01-01', ?)""",
        (per_id, 1 if activo else 0),
    )
    db.commit()
    return per_id, cur.lastrowid


def _crear_hijo(
    db: sqlite3.Connection,
    emp_id: int,
    rut: str,
    fecha_nac: str = "2014-01-01",
) -> tuple[int, int]:
    """Crea persona + hijo. Retorna (per_id, hij_id)."""
    cur = db.execute(
        """INSERT INTO persona (per_rut, per_nombre, per_fecha_nac, per_sexo)
           VALUES (?, 'HIJO TEST', ?, 'MASCULINO')""",
        (rut, fecha_nac),
    )
    per_id = cur.lastrowid
    cur = db.execute(
        "INSERT INTO hijo (emp_id, per_id) VALUES (?, ?)", (emp_id, per_id)
    )
    db.commit()
    return per_id, cur.lastrowid


def _planificar(db: sqlite3.Connection, hij_id: int, año: int = 2026) -> None:
    """
    Inserta un regalo directamente en la BD (bypass de elegibilidad).
    Intencional: permite crear estados de test con hijos inelegibles o
    archivados sin que las reglas de servicio lo impidan.
    """
    db.execute(
        "INSERT INTO regalo (hij_id, reg_año) VALUES (?, ?)", (hij_id, año)
    )
    db.commit()


def _entregar(db: sqlite3.Connection, hij_id: int, año: int = 2026) -> None:
    db.execute(
        """UPDATE regalo SET reg_entregado=1, reg_fecha_entrega='2026-12-20'
           WHERE hij_id=? AND reg_año=?""",
        (hij_id, año),
    )
    db.commit()


def _firmar(db: sqlite3.Connection, hij_id: int, año: int = 2026) -> None:
    db.execute(
        "UPDATE regalo SET reg_firma_recibida=1 WHERE hij_id=? AND reg_año=?",
        (hij_id, año),
    )
    db.commit()


def _hijos_en_vista(db: sqlite3.Connection) -> list[int]:
    """Retorna lista de hij_id visibles en v_hijos_con_edad."""
    return [
        r[0]
        for r in db.execute("SELECT hij_id FROM v_hijos_con_edad").fetchall()
    ]


# ===========================================================================
# VISTA: v_hijos_con_edad — garantías de visibilidad
# ===========================================================================

class TestVistaHijosConEdad:
    """
    Verifica que la vista muestra exactamente los hijos que deben aparecer
    según las reglas de elegibilidad de base de datos.
    """

    def test_hijo_activo_bajo_empleado_activo_aparece(self, db):
        """Condición base: ambos activos → visible en vista."""
        _, emp_id = _crear_empleado(db, EMP[0])
        _, hij_id = _crear_hijo(db, emp_id, HIJ[0])

        assert hij_id in _hijos_en_vista(db)

    def test_hijo_archivado_no_aparece_en_vista(self, db):
        """
        UC-04c: hij_activo=0 → desaparece de v_hijos_con_edad.
        Es la garantía crítica que hace que archivar_hijo bloquee la elegibilidad.
        """
        _, emp_id = _crear_empleado(db, EMP[1])
        _, hij_id = _crear_hijo(db, emp_id, HIJ[1])

        # Antes del archivado: visible
        assert hij_id in _hijos_en_vista(db)

        db.execute("UPDATE hijo SET hij_activo=0 WHERE hij_id=?", (hij_id,))
        db.commit()

        # Después del archivado: NO visible
        assert hij_id not in _hijos_en_vista(db), (
            "Hijo archivado NO debe aparecer en v_hijos_con_edad. "
            "Si aparece, puede generar elegibilidad fantasma para regalos."
        )

    def test_hijo_activo_bajo_empleado_inactivo_no_aparece(self, db):
        """
        RN-MVP-11: empleado archivado → hijos no generan elegibilidad.
        La vista filtra e.emp_activo=1.
        """
        _, emp_id = _crear_empleado(db, EMP[2], activo=False)
        _, hij_id = _crear_hijo(db, emp_id, HIJ[2])

        assert hij_id not in _hijos_en_vista(db), (
            "Hijo de empleado inactivo NO debe aparecer en v_hijos_con_edad "
            "(RN-MVP-11)."
        )

    def test_hij_activo_default_es_1(self, db):
        """
        Garantía de schema: la inserción de un hijo tiene hij_activo=1
        por defecto sin necesidad de especificarlo.
        """
        _, emp_id = _crear_empleado(db, EMP[3])
        _, hij_id = _crear_hijo(db, emp_id, HIJ[3])

        activo = db.execute(
            "SELECT hij_activo FROM hijo WHERE hij_id=?", (hij_id,)
        ).fetchone()[0]
        assert activo == 1


# ===========================================================================
# UC-04c: archivar_hijo
# ===========================================================================

class TestArchivarHijo:

    def test_archivar_exitoso(self, db):
        """Camino feliz: hijo sin regalos se archiva correctamente."""
        _, emp_id = _crear_empleado(db, EMP[4])
        _, hij_id = _crear_hijo(db, emp_id, HIJ[4])

        resultado = archivar_hijo(hij_id, db)

        assert resultado.ok
        activo = db.execute(
            "SELECT hij_activo FROM hijo WHERE hij_id=?", (hij_id,)
        ).fetchone()[0]
        assert activo == 0

    def test_archivar_elimina_de_vista(self, db):
        """
        Consecuencia crítica: tras archivar, el hijo no aparece en
        v_hijos_con_edad y su empleado no puede planificar su regalo.
        """
        _, emp_id = _crear_empleado(db, EMP[5])
        _, hij_id = _crear_hijo(db, emp_id, HIJ[5])

        archivar_hijo(hij_id, db)

        assert hij_id not in _hijos_en_vista(db)

    def test_archivar_con_regalo_planificado_es_valido(self, db):
        """
        Regalo planificado (no entregado) no bloquea el archivado.
        El operador puede corregir el error antes de que el proceso avance.
        """
        _, emp_id = _crear_empleado(db, EMP[6])
        _, hij_id = _crear_hijo(db, emp_id, HIJ[6])
        _planificar(db, hij_id)

        resultado = archivar_hijo(hij_id, db)
        assert resultado.ok, (
            "Un regalo planificado (no entregado) NO debe bloquear el archivado. "
            "El operador debe poder corregir errores de carga antes de que se entregue."
        )

    def test_archivar_bloqueado_con_regalo_entregado(self, db):
        """
        CRÍTICO: si el regalo ya fue entregado, el hijo es parte del
        registro oficial del beneficio. No puede desaparecer retroactivamente.
        """
        _, emp_id = _crear_empleado(db, EMP[7])
        _, hij_id = _crear_hijo(db, emp_id, HIJ[7])
        _planificar(db, hij_id)
        _entregar(db, hij_id)

        resultado = archivar_hijo(hij_id, db)

        assert not resultado.ok, (
            "UC-04c: archivar_hijo DEBE bloquearse si existe un regalo entregado. "
            "El hijo forma parte del registro oficial del beneficio."
        )
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_archivar_bloqueado_con_regalo_firmado(self, db):
        """
        CRÍTICO (RN-MVP-10): firma recibida es comprobante legal.
        Un hijo con regalo firmado NO puede archivarse.
        """
        _, emp_id = _crear_empleado(db, EMP[8])
        _, hij_id = _crear_hijo(db, emp_id, HIJ[8])
        _planificar(db, hij_id)
        _entregar(db, hij_id)
        _firmar(db, hij_id)

        resultado = archivar_hijo(hij_id, db)

        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_archivar_hijo_ya_archivado_retorna_err(self, db):
        """Idempotencia defensiva: archivar dos veces el mismo hijo es un error."""
        _, emp_id = _crear_empleado(db, EMP[9])
        _, hij_id = _crear_hijo(db, emp_id, HIJ[9])

        archivar_hijo(hij_id, db)
        resultado = archivar_hijo(hij_id, db)

        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_archivar_hijo_inexistente_retorna_err(self, db):
        resultado = archivar_hijo(99999, db)
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.NO_ENCONTRADO

    def test_hijo_archivado_no_puede_planificar_regalo(self, db):
        """
        RN-MVP-11 extendido: hijo archivado no debe poder recibir
        nuevos regalos aunque su empleado esté activo.
        planificar_regalo usa v_hijos_con_edad que filtra hij_activo=1.
        """
        _, emp_id = _crear_empleado(db, EMP[10])
        _, hij_id = _crear_hijo(db, emp_id, HIJ[10], fecha_nac="2014-01-01")

        archivar_hijo(hij_id, db)

        resultado = planificar_regalo(hij_id, 2026, db)
        assert not resultado.ok, (
            "Un hijo archivado NO debe poder generar nuevos regalos. "
            "La vista v_hijos_con_edad debe filtrarlo."
        )
        assert resultado.codigo == ErrorCodigo.NO_ENCONTRADO


# ===========================================================================
# UC-04b: reasignar_hijo
# ===========================================================================

class TestReasignarHijo:

    def test_reasignacion_exitosa(self, db):
        """
        Camino feliz: hijo sin regalos consolidados se mueve al nuevo empleado.
        Escenario: se asoció al hijo bajo el empleado incorrecto.
        """
        _, emp1_id = _crear_empleado(db, EMP[11])
        _, emp2_id = _crear_empleado(db, EMP[12])
        _, hij_id  = _crear_hijo(db, emp1_id, HIJ[11])

        resultado = reasignar_hijo(hij_id, emp2_id, db)

        assert resultado.ok
        emp_actual = db.execute(
            "SELECT emp_id FROM hijo WHERE hij_id=?", (hij_id,)
        ).fetchone()[0]
        assert emp_actual == emp2_id

    def test_reasignacion_hijo_aparece_bajo_nuevo_empleado_en_vista(self, db):
        """
        Tras la reasignación, el hijo usa la elegibilidad del nuevo empleado.
        Si el nuevo empleado está activo, el hijo aparece en v_hijos_con_edad.
        """
        _, emp1_id = _crear_empleado(db, EMP[13])
        _, emp2_id = _crear_empleado(db, EMP[14])
        _, hij_id  = _crear_hijo(db, emp1_id, HIJ[12])

        reasignar_hijo(hij_id, emp2_id, db)

        assert hij_id in _hijos_en_vista(db)

    def test_reasignacion_desde_empleado_inactivo_restaura_elegibilidad(self, db):
        """
        Escenario real: hijo estaba bajo empleado incorrecto que fue archivado.
        Reasignar al empleado correcto (activo) restaura la elegibilidad.

        RN-MVP-04: el sistema permite esta corrección porque la reasignación
        no tiene restricción de que el empleado actual esté activo.
        """
        _, emp_inactivo_id = _crear_empleado(db, EMP[15], activo=False)
        _, emp_activo_id   = _crear_empleado(db, EMP[16])
        _, hij_id          = _crear_hijo(db, emp_inactivo_id, HIJ[13])

        # Antes: no visible (empleado inactivo)
        assert hij_id not in _hijos_en_vista(db)

        reasignar_hijo(hij_id, emp_activo_id, db)

        # Después: visible (nuevo empleado activo)
        assert hij_id in _hijos_en_vista(db), (
            "Tras reasignar a empleado activo, el hijo DEBE aparecer en "
            "v_hijos_con_edad (RN-MVP-11 aplica al empleado actual, no al histórico)."
        )

    def test_reasignacion_con_regalo_planificado_conserva_regalo(self, db):
        """
        Los regalos planificados se conservan al reasignar.
        El hijo lleva su historial de regalos al nuevo empleado.
        """
        _, emp1_id = _crear_empleado(db, EMP[17])
        _, emp2_id = _crear_empleado(db, EMP[18])
        _, hij_id  = _crear_hijo(db, emp1_id, HIJ[14])
        _planificar(db, hij_id, año=2025)

        resultado = reasignar_hijo(hij_id, emp2_id, db)

        assert resultado.ok, "Regalo planificado no debe bloquear la reasignación"
        regalo = db.execute(
            "SELECT hij_id FROM regalo WHERE hij_id=? AND reg_año=2025", (hij_id,)
        ).fetchone()
        assert regalo is not None, "El regalo planificado debe conservarse tras reasignar"

    def test_reasignacion_bloqueada_con_regalo_entregado(self, db):
        """
        CRÍTICO: hijo con gift entregado forma parte del registro oficial.
        No puede moverse a otro empleado retroactivamente.
        """
        _, emp1_id = _crear_empleado(db, EMP[19])
        _, emp2_id = _crear_empleado(db, EMP[20])
        _, hij_id  = _crear_hijo(db, emp1_id, HIJ[15])
        _planificar(db, hij_id)
        _entregar(db, hij_id)

        resultado = reasignar_hijo(hij_id, emp2_id, db)

        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_reasignacion_al_mismo_empleado_es_error(self, db):
        """Operación sin sentido: error explícito en lugar de silencio."""
        _, emp_id = _crear_empleado(db, EMP[21])
        _, hij_id = _crear_hijo(db, emp_id, HIJ[16])

        resultado = reasignar_hijo(hij_id, emp_id, db)

        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_reasignacion_hijo_archivado_bloqueada(self, db):
        """Un hijo archivado no puede reasignarse — primero debe desarchivarse."""
        _, emp1_id = _crear_empleado(db, EMP[22])
        _, emp2_id = _crear_empleado(db, EMP[23])
        _, hij_id  = _crear_hijo(db, emp1_id, HIJ[17])

        db.execute("UPDATE hijo SET hij_activo=0 WHERE hij_id=?", (hij_id,))
        db.commit()

        resultado = reasignar_hijo(hij_id, emp2_id, db)
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_reasignacion_empleado_destino_inexistente(self, db):
        _, emp_id = _crear_empleado(db, EMP[24])
        _, hij_id = _crear_hijo(db, emp_id, HIJ[18])

        resultado = reasignar_hijo(hij_id, 99999, db)
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.NO_ENCONTRADO


# ===========================================================================
# UC-04 extendido: corregir_rut
# ===========================================================================

class TestCorregirRut:

    def test_correccion_exitosa_sin_regalos(self, db):
        """
        Camino feliz: operadora corrigió el RUT antes de que se procesara
        ningún regalo. El RUT se actualiza in-place.
        """
        _, emp_id = _crear_empleado(db, EMP[25])
        per_id, _ = _crear_hijo(db, emp_id, HIJ[19])

        resultado = corregir_rut(per_id, HIJ[20], db)

        assert resultado.ok
        rut_actual = db.execute(
            "SELECT per_rut FROM persona WHERE per_id=?", (per_id,)
        ).fetchone()[0]
        assert rut_actual == HIJ[20]

    def test_correccion_bloqueada_con_regalo_entregado(self, db):
        """
        CRÍTICO: el RUT es parte del comprobante oficial de entrega.
        Si el regalo fue entregado, el RUT no puede cambiarse.
        """
        _, emp_id = _crear_empleado(db, EMP[26])
        per_id, hij_id = _crear_hijo(db, emp_id, HIJ[21])
        _planificar(db, hij_id)
        _entregar(db, hij_id)

        resultado = corregir_rut(per_id, HIJ[22], db)

        assert not resultado.ok, (
            "corregir_rut DEBE bloquearse si el hijo tiene regalo entregado. "
            "El RUT es parte del registro oficial del beneficio municipal."
        )
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_correccion_bloqueada_con_regalo_firmado(self, db):
        """RN-MVP-10: firma recibida es comprobante legal — RUT inmodificable."""
        _, emp_id = _crear_empleado(db, EMP[27])
        per_id, hij_id = _crear_hijo(db, emp_id, HIJ[22])
        _planificar(db, hij_id)
        _entregar(db, hij_id)
        _firmar(db, hij_id)

        resultado = corregir_rut(per_id, HIJ[23], db)

        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_correccion_permitida_con_regalo_planificado(self, db):
        """
        Regalo planificado (no entregado) no consolida el RUT.
        La encargada puede corregir el error antes de que se entregue el regalo.
        """
        _, emp_id = _crear_empleado(db, EMP[28])
        per_id, hij_id = _crear_hijo(db, emp_id, HIJ[23])
        _planificar(db, hij_id)

        resultado = corregir_rut(per_id, HIJ[24], db)

        assert resultado.ok, (
            "Regalo planificado no entrregado no debe bloquear la corrección de RUT. "
            "El operador puede corregir antes de que el proceso avance."
        )

    def test_correccion_rut_duplicado_retorna_error_claro(self, db):
        """RN-MVP-02: no puede existir el mismo RUT en dos personas."""
        _, emp_id = _crear_empleado(db, EMP[29])
        per_id_1, _ = _crear_hijo(db, emp_id, HIJ[25])
        per_id_2, _ = _crear_hijo(db, emp_id, HIJ[26])

        # Intentar que per_id_2 tome el RUT de per_id_1
        resultado = corregir_rut(per_id_2, HIJ[25], db)

        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.RUT_DUPLICADO

    def test_correccion_persona_inexistente(self, db):
        resultado = corregir_rut(99999, "888888891", db)
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.NO_ENCONTRADO

    def test_correccion_aplica_solo_a_hijos_con_regalos_no_a_empleados(self, db):
        """
        Empleados no tienen la restricción de regalos (no son hijos).
        El RUT de la persona base de un empleado puede corregirse
        aunque el empleado esté activo (no tiene regalos asociados a su per_id).
        """
        per_id, emp_id = _crear_empleado(db, EMP[30])

        resultado = corregir_rut(per_id, EMP[31], db)

        assert resultado.ok, (
            "El RUT de un empleado (sin regalos via hij→regalo) "
            "debe poder corregirse normalmente."
        )
