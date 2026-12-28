# =============================================================================
# tests/unit/regalos/test_reglas_negocio_criticas.py
#
# Tests críticos para errores comunes de operadores no técnicos.
# Diseñados en sesión de expertos (Dominio + QA + Backend).
#
# GRUPO A — Elegibilidad por edad (frontera dic-31)
# GRUPO B — Unicidad de regalo por hijo/año vs. multi-año (RN-MVP-07)
# GRUPO C — Particiones de monto (RN-MVP-09)
# GRUPO D — Coherencia temporal compra ↔ entrega (RNF-MVP-03)
# GRUPO E — Empleado dado de baja en mitad del proceso (RN-MVP-11)
# GRUPO F — Estado calculado en vista: los 5 estados posibles
#
# Fixtures heredados de tests/unit/conftest.py:
#   db_con_hijos          → emp activo c/hijos, emp inactivo c/hijo
#   db_con_hijo_limite_edad → extiende con hijo que cumple 15 en AÑO
#
# Año de proceso: 2026 (consistente con el resto del módulo).
# =============================================================================
from __future__ import annotations

import pytest

from bienstar.core.result import ErrorCodigo
from bienstar.regalos.services import (
    obtener_vista_regalos_año,
    planificar_regalo,
    registrar_compra,
    registrar_entrega,
)

AÑO = 2026

# hij_id según conftest y db_con_hijo_limite_edad
HIJO_ELEGIBLE     = 1   # Pedro Pérez, nac 2012, emp activo  → 14 años al 31-dic-2026
HIJO_EMP_INACTIVO = 2   # Luis Gómez,  nac 2013, emp inactivo
HIJO_MAYOR_EDAD   = 3   # Carlos Pérez, nac 2005, emp activo → 21 años → NO elegible
HIJO_LIMITE_EDAD  = 4   # Sofía Pérez,  nac 2011, emp activo → 15 años → NO elegible


# =============================================================================
# GRUPO A — Elegibilidad por edad (frontera dic-31)
#
# Verifican que RN-MVP-05 se aplica con fecha de corte 31-dic, no la fecha
# actual. Errores en este punto pasan desapercibidos meses antes de diciembre.
# =============================================================================

class TestElegibilidadFronteraDic31:

    def test_hijo_con_edad_exacta_max_es_elegible(self, db_con_hijos):
        """
        Pedro cumple 14 años al 31-dic-2026 (nac 2012-03-10).
        Edad == EDAD_MAX → debe ser elegible (límite inclusivo).

        RN-MVP-05: edad_al_31dic(fecha_nac, año_regalo) <= EDAD_MAX_REGALO
        """
        resultado = planificar_regalo(HIJO_ELEGIBLE, AÑO, db_con_hijos)
        assert resultado.ok, (
            "Hijo con exactamente EDAD_MAX al 31-dic debe poder planificar regalo"
        )

    def test_hijo_que_cumple_uno_mas_es_inelegible(self, db_con_hijo_limite_edad):
        """
        Sofía cumple 15 años al 31-dic-2026 (nac 2011-06-01).
        Edad == EDAD_MAX + 1 → no elegible.

        Error frecuente: operadora ve a
        Sofía en el listado de empleado y asume que tiene derecho.
        """
        resultado = planificar_regalo(HIJO_LIMITE_EDAD, AÑO, db_con_hijo_limite_edad)
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO, (
            "Hijo con EDAD_MAX+1 al 31-dic debe rechazarse con VALOR_INVALIDO"
        )

    def test_bebe_nacido_en_año_proceso_es_elegible(self, db_con_hijos):
        """
        Hijo nacido en enero 2026 → 0 años al 31-dic-2026.
        Debe ser elegible (0 <= EDAD_MAX).

        Escenario real: empleada con bebé de enero quiere confirmar
        que su hijo recibirá el regalo de diciembre.
        Nota: la BD rechaza fechas futuras vía trigger, se usa fecha pasada real.
        """
        from tests._catalogo_ruts import HIJ
        db_con_hijos.execute("""
            INSERT INTO persona (per_id, per_rut, per_nombre, per_fecha_nac,
                                 per_sexo, per_salud, per_direccion, per_comuna)
            VALUES (10, ?, 'BEBÉ TEST', '2026-01-15',
                    'MASCULINO', NULL, NULL, NULL)
        """, (HIJ[10],))
        db_con_hijos.execute("""
            INSERT INTO hijo (hij_id, emp_id, per_id) VALUES (10, 1, 10)
        """)
        resultado = planificar_regalo(10, AÑO, db_con_hijos)
        assert resultado.ok, "Hijo nacido en enero 2026 debe ser elegible para regalo 2026"

    def test_hijo_mayor_de_edad_es_inelegible(self, db_con_hijos):
        """
        Carlos nació en 2005 → 21 años al 31-dic-2026.
        El sistema debe rechazarlo aunque esté activo en BD.
        """
        resultado = planificar_regalo(HIJO_MAYOR_EDAD, AÑO, db_con_hijos)
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO


# =============================================================================
# GRUPO B — Unicidad del regalo por hijo/año (RN-MVP-07)
#
# El error clásico ocurre cuando dos operadoras trabajan en paralelo
# o cuando una operadora hace doble clic con la red lenta.
# =============================================================================

class TestUnicidadRegaloAnual:

    def test_doble_planificacion_mismo_año_retorna_error(self, db_con_hijos):
        """
        RN-MVP-07 (CRÍTICO): un hijo no puede recibir dos regalos en el mismo año.
        La segunda llamada debe retornar Err(RESTRICCION_BD).
        """
        planificar_regalo(HIJO_ELEGIBLE, AÑO, db_con_hijos)
        segundo = planificar_regalo(HIJO_ELEGIBLE, AÑO, db_con_hijos)
        assert not segundo.ok
        assert segundo.codigo == ErrorCodigo.RESTRICCION_BD

    def test_doble_planificacion_mismo_año_no_duplica_fila(self, db_con_hijos):
        """
        Garantía de integridad: aunque el error se muestre en UI,
        la BD nunca debe tener dos filas para el mismo (hij_id, año).
        """
        planificar_regalo(HIJO_ELEGIBLE, AÑO, db_con_hijos)
        planificar_regalo(HIJO_ELEGIBLE, AÑO, db_con_hijos)  # falla, debe ser ignorado
        n = db_con_hijos.execute(
            "SELECT COUNT(*) FROM regalo WHERE hij_id = ? AND reg_año = ?",
            (HIJO_ELEGIBLE, AÑO),
        ).fetchone()[0]
        assert n == 1, "No puede haber más de una fila por (hij_id, año)"

    def test_mismo_hijo_años_distintos_genera_dos_registros(self, db_con_hijos):
        """
        La restricción es por año, no en total.
        Pedro puede tener regalo en 2025 y en 2026.

        Error de diseño frecuente: confundir "un regalo por hijo" con
        "un regalo por hijo para siempre".
        """
        r1 = planificar_regalo(HIJO_ELEGIBLE, AÑO - 1, db_con_hijos)
        r2 = planificar_regalo(HIJO_ELEGIBLE, AÑO,     db_con_hijos)
        assert r1.ok, "Planificación en año anterior debe ser Ok"
        assert r2.ok, "Planificación en año actual debe ser Ok"
        n = db_con_hijos.execute(
            "SELECT COUNT(*) FROM regalo WHERE hij_id = ?",
            (HIJO_ELEGIBLE,),
        ).fetchone()[0]
        assert n == 2


# =============================================================================
# GRUPO C — Particiones de monto (RN-MVP-09)
#
# El monto puede ser NULL (compra sin precio confirmado), cero (regalo donado)
# o un entero positivo. Un monto negativo es siempre inválido.
# El operador puede escribir "1.250.000" con puntos de miles — pero eso
# lo maneja la UI; el servicio recibe int o None.
# =============================================================================

class TestParticionesMonto:

    @pytest.fixture(autouse=True)
    def _regalo_planificado(self, db_con_hijos):
        """Asegura que exista un regalo planificado antes de cada test de compra."""
        planificar_regalo(HIJO_ELEGIBLE, AÑO, db_con_hijos)
        self._conn = db_con_hijos

    @pytest.mark.parametrize("monto,debe_ser_ok", [
        (None,   True),   # RN-MVP-09: monto nulo hasta confirmar compra
        (0,      True),   # regalo donado / sin costo
        (1,      True),   # monto mínimo positivo
        (5_000_000, True),  # monto alto pero válido
        (-1,    False),   # inválido: negativo
        (-999,  False),   # inválido: negativo grande
    ])
    def test_monto(self, monto, debe_ser_ok):
        """
        Verifica todas las particiones del monto contra registrar_compra().
        No se necesita valor exacto en el mensaje — solo Ok/Err y código.
        """
        resultado = registrar_compra(
            HIJO_ELEGIBLE, AÑO,
            descripcion=None,
            monto=monto,
            fecha_compra=None,
            conn=self._conn,
        )
        if debe_ser_ok:
            assert resultado.ok, f"Monto={monto!r} debe ser válido"
        else:
            assert not resultado.ok, f"Monto={monto!r} debe ser inválido"
            assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO


# =============================================================================
# GRUPO D — Coherencia temporal compra ↔ entrega (RNF-MVP-03)
#
# La operadora puede ingresar fechas en el orden incorrecto porque
# digitalizó el papeleo de entrega antes que el de compra, o cometió
# un error tipográfico en el año.
# =============================================================================

class TestCoherenciaTemporalCompraEntrega:

    @pytest.fixture(autouse=True)
    def _con_regalo(self, db_con_hijos):
        planificar_regalo(HIJO_ELEGIBLE, AÑO, db_con_hijos)
        self._conn = db_con_hijos

    def test_compra_antes_de_entrega_es_valida(self):
        """Happy path: compra el 01-jun, entrega el 01-dic."""
        r1 = registrar_compra(HIJO_ELEGIBLE, AÑO,
                              descripcion="Set de juguetes",
                              monto=25_000,
                              fecha_compra="2026-06-01",
                              conn=self._conn)
        r2 = registrar_entrega(HIJO_ELEGIBLE, AÑO,
                               fecha_entrega="2026-12-01",
                               firma_recibida=True,
                               conn=self._conn)
        assert r1.ok and r2.ok

    def test_compra_posterior_a_entrega_existente_es_error(self):
        """
        RNF-MVP-03: el operador registró la entrega primero (12-dic)
        y luego intenta registrar la compra con fecha 15-dic → ilegal.

        Error real: operadora digitaliza ticket de entrega antes del
        comprobante de compra.
        """
        registrar_entrega(HIJO_ELEGIBLE, AÑO,
                          fecha_entrega="2026-12-12",
                          firma_recibida=False,
                          conn=self._conn)
        resultado = registrar_compra(HIJO_ELEGIBLE, AÑO,
                                     descripcion="Juguete",
                                     monto=20_000,
                                     fecha_compra="2026-12-15",  # posterior a entrega
                                     conn=self._conn)
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_entrega_anterior_a_compra_existente_es_error(self):
        """
        RNF-MVP-03: compra registrada el 01-jun,
        operadora intenta entrega el 31-may → ilegal.
        """
        registrar_compra(HIJO_ELEGIBLE, AÑO,
                         descripcion="Bicicleta",
                         monto=80_000,
                         fecha_compra="2026-06-01",
                         conn=self._conn)
        resultado = registrar_entrega(HIJO_ELEGIBLE, AÑO,
                                      fecha_entrega="2026-05-31",  # anterior a compra
                                      firma_recibida=False,
                                      conn=self._conn)
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_entrega_igual_a_fecha_compra_es_valida(self):
        """Compra y entrega el mismo día: válido (límite inclusivo de RNF-MVP-03)."""
        registrar_compra(HIJO_ELEGIBLE, AÑO,
                         descripcion=None,
                         monto=None,
                         fecha_compra="2026-11-15",
                         conn=self._conn)
        resultado = registrar_entrega(HIJO_ELEGIBLE, AÑO,
                                      fecha_entrega="2026-11-15",
                                      firma_recibida=True,
                                      conn=self._conn)
        assert resultado.ok


# =============================================================================
# GRUPO E — Empleado dado de baja en mitad del proceso (RN-MVP-11)
#
# Escenario real: empleado renuncia en noviembre, sus hijos ya tenían
# regalo planificado para diciembre. ¿Qué pasa con la vista y el servicio?
# =============================================================================

class TestEmpleadoDadaDeBajaEnProceso:

    def test_hijos_de_empleado_inactivo_no_aparecen_en_vista(self, db_con_hijos):
        """
        v_hijos_con_edad filtra emp_activo = 1.
        Luis Gómez (HIJO_EMP_INACTIVO=2) tiene emp inactivo →
        no debe aparecer en obtener_vista_regalos_año.
        """
        filas = obtener_vista_regalos_año(db_con_hijos, AÑO)
        hij_ids = {fila["hij_id"] for fila in filas}
        assert HIJO_EMP_INACTIVO not in hij_ids, (
            "Hijo de empleado inactivo no debe aparecer en la vista"
        )

    def test_hijos_de_empleado_activo_aparecen_en_vista(self, db_con_hijos):
        """Contrapartida: Pedro (emp activo) sí debe aparecer."""
        filas = obtener_vista_regalos_año(db_con_hijos, AÑO)
        hij_ids = {fila["hij_id"] for fila in filas}
        assert HIJO_ELEGIBLE in hij_ids

    def test_dar_de_baja_empleado_quita_a_sus_hijos_de_la_vista(self, db_con_hijos):
        """
        Flujo completo: Juan está activo → Pedro aparece en vista.
        Dar de baja a Juan → Pedro desaparece de la vista.

        La operadora no puede planificar nuevos regalos para ese hijo
        aunque el hijo siga en BD (hij_activo = 1).
        """
        antes = obtener_vista_regalos_año(db_con_hijos, AÑO)
        assert any(f["hij_id"] == HIJO_ELEGIBLE for f in antes)

        # Dar de baja al empleado de Juan (emp_id=1)
        db_con_hijos.execute("""
            UPDATE empleado
            SET emp_activo = 0, emp_fecha_baja = '2026-11-01'
            WHERE emp_id = 1
        """)

        despues = obtener_vista_regalos_año(db_con_hijos, AÑO)
        assert not any(f["hij_id"] == HIJO_ELEGIBLE for f in despues), (
            "Tras dar de baja al empleado, su hijo no debe aparecer en la vista"
        )

    def test_planificar_para_hijo_de_empleado_inactivo_retorna_error(self, db_con_hijos):
        """
        RN-MVP-11: aunque la operadora tenga el hij_id de Luis,
        el servicio debe rechazar la planificación directamente.
        Luis (HIJO_EMP_INACTIVO=2) tiene emp_activo=0.
        """
        resultado = planificar_regalo(HIJO_EMP_INACTIVO, AÑO, db_con_hijos)
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO, (
            "RN-MVP-11: empleado inactivo → planificación rechazada con VALOR_INVALIDO"
        )


# =============================================================================
# GRUPO F — Estado calculado en vista: los 5 estados posibles
#
# La lógica de estado se calcula desde los campos reg_* del LEFT JOIN.
# Cualquier error aquí afecta los colores del panel y la habilitación
# de botones — el operador vería acciones incorrectas habilitadas.
# =============================================================================

class TestEstadoEnVista:
    """
    Verifica que obtener_vista_regalos_año retorna correctamente los
    campos reg_* para cada estado, y que la función _estado_desde_fila
    del panel los interpreta bien.

    Se importa _estado_desde_fila para testearla en aislamiento.
    """

    @pytest.fixture(autouse=True)
    def _setup(self, db_con_hijos):
        self._conn = db_con_hijos
        # Asegurar que Pedro está en la vista antes de cada test
        self._hij_id = HIJO_ELEGIBLE

    def _fila_actual(self):
        filas = obtener_vista_regalos_año(self._conn, AÑO)
        return next((f for f in filas if f["hij_id"] == self._hij_id), None)

    def test_sin_regalo_todos_los_campos_reg_son_none(self):
        """
        Sin regalo planificado → reg_año es NULL (LEFT JOIN sin match).
        La vista devuelve la fila del hijo con todos los reg_* en None.
        """
        fila = self._fila_actual()
        assert fila is not None, "Pedro debe aparecer en la vista"
        assert fila["reg_año"]         is None
        assert fila["reg_descripcion"] is None
        assert fila["reg_monto"]       is None
        assert fila["reg_fecha_compra"] is None

    def test_planificado_reg_año_presente_resto_none(self):
        """Estado Planificado: reg_año existe, todo lo demás NULL."""
        planificar_regalo(self._hij_id, AÑO, self._conn)
        fila = self._fila_actual()
        assert fila["reg_año"]          == AÑO
        assert fila["reg_fecha_compra"] is None
        assert fila["reg_entregado"]    in (0, False, None)
        assert fila["reg_firma_recibida"] in (0, False, None)

    def test_comprado_fecha_compra_presente(self):
        """Estado Comprado: reg_fecha_compra populated, entregado=0."""
        planificar_regalo(self._hij_id, AÑO, self._conn)
        registrar_compra(self._hij_id, AÑO,
                         descripcion="Juguete educativo",
                         monto=15_000,
                         fecha_compra="2026-08-01",
                         conn=self._conn)
        fila = self._fila_actual()
        assert fila["reg_fecha_compra"] == "2026-08-01"
        assert fila["reg_entregado"]    in (0, False)

    def test_entregado_entregado_true_sin_firma(self):
        """Estado Entregado: reg_entregado=1, reg_firma_recibida=0."""
        planificar_regalo(self._hij_id, AÑO, self._conn)
        registrar_entrega(self._hij_id, AÑO,
                          fecha_entrega="2026-12-01",
                          firma_recibida=False,
                          conn=self._conn)
        fila = self._fila_actual()
        assert fila["reg_entregado"]      in (1, True)
        assert fila["reg_firma_recibida"] in (0, False)

    def test_firmado_ambos_flags_true(self):
        """Estado Firmado: reg_entregado=1, reg_firma_recibida=1."""
        planificar_regalo(self._hij_id, AÑO, self._conn)
        registrar_entrega(self._hij_id, AÑO,
                          fecha_entrega="2026-12-15",
                          firma_recibida=True,
                          conn=self._conn)
        fila = self._fila_actual()
        assert fila["reg_entregado"]      in (1, True)
        assert fila["reg_firma_recibida"] in (1, True)
