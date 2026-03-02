# =============================================================================
# tests/unit/regalos/test_ciclo_regalo.py
#
# TDD — FASE RED: Ciclo de vida completo de un regalo (UC-07, UC-08, UC-09).
# Fallarán hasta que existan en regalos/services.py:
#   - planificar_regalo(hij_id, año, conn)
#   - registrar_compra(hij_id, año, *, descripcion, monto, fecha_compra, conn)
#   - registrar_entrega(hij_id, año, *, fecha_entrega, firma_recibida, conn)
# Y en regalos/models.py:
#   - RegaloRead(desde_row)
#
# TRAZABILIDAD:
#
# UC-07 planificar_regalo:
#   RF-MVP-04  → hijo elegible: edad ≤14 al 31-dic Y empleado activo
#   RF-MVP-05  → estado inicial = Planificado; monto y descripción vacíos son válidos
#   RN-MVP-05  → elegibilidad calculada con dic-31, no la fecha actual
#   RN-MVP-07  → UNIQUE (hij_id, reg_año): un regalo por hijo por año
#   RN-MVP-11  → hijo de empleado inactivo NO puede generar nuevos regalos
#
# UC-08 registrar_compra:
#   RF-MVP-05  → descripción texto libre, monto entero (pesos CL), fecha_compra opcional
#   RN-MVP-08  → descripción sin validación de formato (texto libre)
#   RN-MVP-09  → monto NULL hasta que se complete; monto negativo inválido
#   RNF-MVP-03 → fecha_compra ≤ fecha_entrega (si entrega ya existe)
#
# UC-09 registrar_entrega:
#   RF-MVP-05  → estado Entregado: entregado=TRUE + fecha_entrega
#   RN-MVP-10  → firma_recibida registrada explícitamente (requiere confirmación)
#   RNF-MVP-03 → fecha_entrega ≥ fecha_compra (si compra ya existe)
#
# ESTADOS DEL CICLO DE VIDA (RF-MVP-05):
#   Planificado → Comprado → Entregado → Firmado
#   Nota: el sistema permite registrar estados fuera de orden (ej: entregado
#   antes de comprado) cuando el operador lo requiera.
# =============================================================================
import pytest
from datetime import date

from bienstar.core.result import ErrorCodigo
from bienstar.regalos.services import (       # ← RED hasta crear
    planificar_regalo,
    registrar_compra,
    registrar_entrega,
)
from bienstar.regalos.models import RegaloRead  # ← RED hasta crear regalos/models.py

# Año de proceso fijo para todos los tests de este archivo
AÑO = 2026

# hij_id=1 (PEDRO PÉREZ,  nac 2012, emp activo)   → ELEGIBLE en AÑO=2026 (14 años al dic-31)
# hij_id=2 (LUIS GÓMEZ,   nac 2013, emp INACTIVO)  → INELEGIBLE (RN-MVP-11)
# hij_id=3 (CARLOS PÉREZ, nac 2005, emp activo)    → INELEGIBLE (21 años al dic-31)
# hij_id=4 (SOFÍA PÉREZ,  nac 2011, emp activo)    → INELEGIBLE (15 años al dic-31) [fixture db_con_hijo_limite_edad]
HIJO_ELEGIBLE     = 1
HIJO_EMP_INACTIVO = 2
HIJO_MAYOR_EDAD   = 3
HIJO_LIMITE_EDAD  = 4   # disponible solo en db_con_hijo_limite_edad


# ===========================================================================
# UC-07: planificar_regalo
# ===========================================================================

class TestPlanificarRegalo:

    def test_planificacion_exitosa_retorna_ok(self, db_con_hijos):
        """Camino feliz: hijo elegible bajo empleado activo."""
        resultado = planificar_regalo(HIJO_ELEGIBLE, AÑO, db_con_hijos)
        assert resultado.ok

    def test_planificacion_retorna_regalo_read(self, db_con_hijos):
        """
        El servicio retorna un RegaloRead con el estado inicial.
        RF-MVP-05: estado = Planificado; monto, descripción y fechas son None.
        """
        resultado = planificar_regalo(HIJO_ELEGIBLE, AÑO, db_con_hijos)
        assert resultado.ok
        regalo = resultado.valor
        assert isinstance(regalo, RegaloRead)
        assert regalo.monto       is None,   "RF-MVP-05: monto debe ser None al planificar"
        assert regalo.descripcion is None,   "RF-MVP-05: descripción debe ser None al planificar"
        assert not regalo.entregado,         "RF-MVP-05: no puede estar entregado al planificar"
        assert not regalo.firma_recibida,    "RN-MVP-10: sin firma al planificar"

    def test_segundo_regalo_mismo_hijo_mismo_año_es_error(self, db_con_hijos):
        """
        RN-MVP-07 (CRÍTICO — sistema gubernamental):
        Un hijo NO puede recibir dos regalos en el mismo año.
        Cualquier duplicado es un error de integridad del beneficio.
        """
        planificar_regalo(HIJO_ELEGIBLE, AÑO, db_con_hijos)
        resultado = planificar_regalo(HIJO_ELEGIBLE, AÑO, db_con_hijos)
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.RESTRICCION_BD

    def test_mismo_hijo_distinto_año_es_valido(self, db_con_hijos):
        """
        RN-MVP-07: la restricción es (hij_id, reg_año).
        El mismo hijo puede tener regalo en años distintos.
        """
        assert planificar_regalo(HIJO_ELEGIBLE, 2025, db_con_hijos).ok
        assert planificar_regalo(HIJO_ELEGIBLE, 2026, db_con_hijos).ok

    def test_hijo_de_empleado_inactivo_no_puede_planificar(self, db_con_hijos):
        """
        RN-MVP-11 (CRÍTICO — sistema gubernamental):
        Empleado archivado no genera elegibilidad para sus hijos.
        No se puede crear un nuevo registro de regalo para su hijo.
        """
        resultado = planificar_regalo(HIJO_EMP_INACTIVO, AÑO, db_con_hijos)
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_hijo_mayor_de_14_no_puede_planificar(self, db_con_hijos):
        """
        RF-MVP-04 + RN-MVP-05 (CRÍTICO):
        Hijo con edad > EDAD_MAX_REGALO al 31-dic no es elegible.
        CARLOS PÉREZ, nac 2005, tiene 21 años al 31-dic-2026.
        """
        resultado = planificar_regalo(HIJO_MAYOR_EDAD, AÑO, db_con_hijos)
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_hijo_que_cumple_15_en_año_no_es_elegible(self, db_con_hijo_limite_edad):
        """
        RF-MVP-04 (CASO BORDE CRÍTICO): hijo que cumple 15 años en cualquier
        momento del año de proceso NO es elegible ese año.
        SOFÍA PÉREZ nació 2011-06-01 → cumple 15 al 31-dic-2026 → NO elegible.
        Esto evita el beneficio indebido en el último año de la ventana etaria.
        """
        resultado = planificar_regalo(HIJO_LIMITE_EDAD, AÑO, db_con_hijo_limite_edad)
        assert not resultado.ok, (
            "RF-MVP-04: hijo que cumple 15 en el año de proceso NO debe ser elegible. "
            f"SOFÍA PÉREZ nació en 2011 → tiene 15 años al 31-dic-{AÑO}."
        )
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_hijo_que_cumple_exactamente_14_el_31_dic_es_elegible(self, db_con_hijos):
        """
        RN-MVP-05 (CASO BORDE CRÍTICO):
        Si cumple 14 años el 31 de diciembre, aún es elegible ese año.
        PEDRO PÉREZ nació el 2012-03-10 → cumple 14 en 2026 → elegible.
        """
        resultado = planificar_regalo(HIJO_ELEGIBLE, AÑO, db_con_hijos)
        assert resultado.ok, (
            "RN-MVP-05: hijo que cumple exactamente 14 en el año de proceso "
            "DEBE ser elegible (el límite es ≤14, no <14)."
        )

    def test_año_fuera_de_rango_rechazado(self, db_con_hijos):
        """
        RF-MVP-05 + schema CHECK: año anterior a 2020 o posterior a 2100
        debe rechazarse en la capa de servicio antes de tocar la BD.
        Evita registrar beneficios con años absurdos en un sistema oficial.
        """
        resultado = planificar_regalo(HIJO_ELEGIBLE, 2019, db_con_hijos)
        assert not resultado.ok

    def test_hijo_inexistente_retorna_err(self, db_con_hijos):
        resultado = planificar_regalo(99999, AÑO, db_con_hijos)
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.NO_ENCONTRADO


# ===========================================================================
# UC-08: registrar_compra
# ===========================================================================

class TestRegistrarCompra:

    @pytest.fixture
    def db(self, db_con_hijos):
        """BD con regalo ya planificado, lista para registrar compra."""
        planificar_regalo(HIJO_ELEGIBLE, AÑO, db_con_hijos)
        return db_con_hijos

    def test_registrar_compra_exitosa(self, db):
        """Camino feliz: descripción, monto y fecha de compra completados."""
        resultado = registrar_compra(
            HIJO_ELEGIBLE, AÑO,
            descripcion="BICICLETA - CASCO - RODILLERAS",
            monto=35000,
            fecha_compra="2026-11-15",
            conn=db,
        )
        assert resultado.ok

    def test_descripcion_texto_libre_sin_validacion(self, db):
        """
        RN-MVP-08: descripción sin validación de formato.
        Permite múltiples artículos separados por guion, tildes, mayúsculas, etc.
        """
        resultado = registrar_compra(
            HIJO_ELEGIBLE, AÑO,
            descripcion="Set LEGO 750 piezas - Libro de Cuentos Ilustrado - Mochila",
            monto=50000,
            fecha_compra="2026-11-20",
            conn=db,
        )
        assert resultado.ok

    def test_monto_null_permitido(self, db):
        """
        RN-MVP-09: monto puede registrarse en momento distinto.
        El operador puede registrar la descripción y la fecha sin el monto.
        """
        resultado = registrar_compra(
            HIJO_ELEGIBLE, AÑO,
            descripcion="JUGUETE EDUCATIVO",
            monto=None,
            fecha_compra="2026-11-10",
            conn=db,
        )
        assert resultado.ok

    def test_monto_negativo_rechazado(self, db):
        """
        RNF-MVP-03: integridad de datos.
        Un monto negativo es imposible en pesos chilenos (beneficio municipal).
        Este es un caso de integridad de datos crítica.
        """
        resultado = registrar_compra(
            HIJO_ELEGIBLE, AÑO,
            descripcion="JUGUETE",
            monto=-1,
            fecha_compra="2026-11-10",
            conn=db,
        )
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_fecha_compra_posterior_a_entrega_rechazada(self, db):
        """
        RNF-MVP-03: coherencia de fechas.
        Si ya existe una fecha_entrega, fecha_compra no puede ser posterior.
        Escenario: operador registra entrega primero y compra después.
        """
        # Registrar entrega primero (el sistema lo permite, RF-MVP-05)
        registrar_entrega(
            HIJO_ELEGIBLE, AÑO,
            fecha_entrega="2026-12-15",
            firma_recibida=True,
            conn=db,
        )
        # Intentar registrar compra con fecha posterior a la entrega
        resultado = registrar_compra(
            HIJO_ELEGIBLE, AÑO,
            descripcion="JUGUETE",
            monto=30000,
            fecha_compra="2026-12-20",   # ← posterior a entrega 15-dic
            conn=db,
        )
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_regalo_inexistente_retorna_err(self, db):
        """El servicio debe manejar grácilmente un hij_id/año sin regalo previo."""
        resultado = registrar_compra(
            99999, AÑO,
            descripcion="X",
            monto=1000,
            fecha_compra="2026-11-01",
            conn=db,
        )
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.NO_ENCONTRADO


# ===========================================================================
# UC-09: registrar_entrega
# ===========================================================================

class TestRegistrarEntrega:

    @pytest.fixture
    def db(self, db_con_hijos):
        """BD con regalo en estado Comprado, lista para registrar entrega."""
        planificar_regalo(HIJO_ELEGIBLE, AÑO, db_con_hijos)
        registrar_compra(
            HIJO_ELEGIBLE, AÑO,
            descripcion="BICICLETA 20 PULGADAS",
            monto=45000,
            fecha_compra="2026-11-15",
            conn=db_con_hijos,
        )
        return db_con_hijos

    def test_registrar_entrega_exitosa(self, db):
        resultado = registrar_entrega(
            HIJO_ELEGIBLE, AÑO,
            fecha_entrega="2026-12-20",
            firma_recibida=True,
            conn=db,
        )
        assert resultado.ok

    def test_entregado_queda_en_true(self, db):
        """RF-MVP-05: estado = Entregado → entregado=TRUE."""
        registrar_entrega(
            HIJO_ELEGIBLE, AÑO,
            fecha_entrega="2026-12-20",
            firma_recibida=False,
            conn=db,
        )
        row = db.execute(
            "SELECT reg_entregado FROM regalo WHERE hij_id=? AND reg_año=?",
            (HIJO_ELEGIBLE, AÑO),
        ).fetchone()
        assert row["reg_entregado"] == 1

    def test_firma_recibida_se_registra_correctamente(self, db):
        """
        RN-MVP-10 (CRÍTICO — sistema gubernamental):
        La firma del empleado es el comprobante legal de la entrega.
        Debe registrarse explícitamente. No puede quedar implícita.
        """
        registrar_entrega(
            HIJO_ELEGIBLE, AÑO,
            fecha_entrega="2026-12-20",
            firma_recibida=True,
            conn=db,
        )
        row = db.execute(
            "SELECT reg_firma_recibida FROM regalo WHERE hij_id=? AND reg_año=?",
            (HIJO_ELEGIBLE, AÑO),
        ).fetchone()
        assert row["reg_firma_recibida"] == 1, (
            "RN-MVP-10: firma_recibida debe quedar almacenada como 1 (True). "
            "Es el comprobante legal de la entrega del beneficio municipal."
        )

    def test_sin_firma_se_registra_correctamente(self, db):
        """
        RN-MVP-10: firma_recibida=False también se registra (entrega sin firma aún).
        El sistema no exige la firma para registrar la entrega, pero la rastrea.
        """
        registrar_entrega(
            HIJO_ELEGIBLE, AÑO,
            fecha_entrega="2026-12-20",
            firma_recibida=False,
            conn=db,
        )
        row = db.execute(
            "SELECT reg_firma_recibida FROM regalo WHERE hij_id=? AND reg_año=?",
            (HIJO_ELEGIBLE, AÑO),
        ).fetchone()
        assert row["reg_firma_recibida"] == 0

    def test_fecha_entrega_anterior_a_compra_rechazada(self, db):
        """
        RNF-MVP-03 (CRÍTICO): coherencia temporal del beneficio.
        No puede haberse entregado antes de comprarse.
        Detectar esto en la capa de servicio evita registros históricos incoherentes.
        fecha_compra = '2026-11-15' (del fixture)
        """
        resultado = registrar_entrega(
            HIJO_ELEGIBLE, AÑO,
            fecha_entrega="2026-11-10",   # ← anterior a la compra del 15-nov
            firma_recibida=False,
            conn=db,
        )
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_fecha_entrega_igual_a_compra_es_valida(self, db):
        """
        RNF-MVP-03 (caso borde): compra y entrega el mismo día es válido.
        La regla es fecha_entrega ≥ fecha_compra (no estrictamente mayor).
        """
        resultado = registrar_entrega(
            HIJO_ELEGIBLE, AÑO,
            fecha_entrega="2026-11-15",   # ← igual a fecha_compra del fixture
            firma_recibida=False,
            conn=db,
        )
        assert resultado.ok

    def test_regalo_inexistente_retorna_err(self, db):
        resultado = registrar_entrega(
            99999, AÑO,
            fecha_entrega="2026-12-20",
            firma_recibida=False,
            conn=db,
        )
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.NO_ENCONTRADO


# ===========================================================================
# Flujo completo: Planificado → Comprado → Entregado → Firmado
# ===========================================================================

class TestCicloVidaCompleto:
    """
    Tests de integración del ciclo RF-MVP-05.
    Verifican que los estados se transicionan correctamente en una cadena.
    """

    def test_ciclo_completo_planificado_a_firmado(self, db_con_hijos):
        """
        Trazabilidad completa de un beneficio municipal: desde la planificación
        hasta la firma de recepción. Este es el flujo nominal del sistema.
        """
        # 1. Planificar
        r1 = planificar_regalo(HIJO_ELEGIBLE, AÑO, db_con_hijos)
        assert r1.ok
        assert r1.valor.monto is None
        assert not r1.valor.entregado

        # 2. Registrar compra
        r2 = registrar_compra(
            HIJO_ELEGIBLE, AÑO,
            descripcion="BICICLETA - CASCO",
            monto=40000,
            fecha_compra="2026-11-20",
            conn=db_con_hijos,
        )
        assert r2.ok
        assert r2.valor.monto == 40000
        assert r2.valor.descripcion == "BICICLETA - CASCO"
        assert not r2.valor.entregado

        # 3. Registrar entrega
        r3 = registrar_entrega(
            HIJO_ELEGIBLE, AÑO,
            fecha_entrega="2026-12-18",
            firma_recibida=False,
            conn=db_con_hijos,
        )
        assert r3.ok
        assert r3.valor.entregado
        assert not r3.valor.firma_recibida

        # 4. Registrar firma (nuevo llamado a registrar_entrega con firma=True)
        r4 = registrar_entrega(
            HIJO_ELEGIBLE, AÑO,
            fecha_entrega="2026-12-18",
            firma_recibida=True,
            conn=db_con_hijos,
        )
        assert r4.ok
        assert r4.valor.firma_recibida, (
            "RN-MVP-10: tras confirmar firma, firma_recibida debe ser True. "
            "Este es el comprobante legal del beneficio entregado."
        )
