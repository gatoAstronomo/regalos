# tests/unit/empleados/test_obtener_hijos.py
#
# UC-03: Consultar hijos de empleado
#
# Escenarios críticos priorizados por contexto operativo no técnico:
#   - Encargada navega al perfil de un empleado y espera ver sus hijos
#   - Hijo archivado NO debe aparecer (confusión con datos obsoletos)
#   - Empleado INACTIVO → aún muestra sus hijos (consulta histórica legítima)
#   - Empleado sin hijos → lista vacía, NUNCA una excepción o pantalla de error
#   - Empleado inexistente (ID adulterado/error) → error manejado, no stacktrace
#   - Edad mostrada es "hoy" (informativa), no la edad de elegibilidad (31-dic)
# =============================================================================

import pytest
from datetime import date

from bienstar.core.result import ErrorCodigo
from bienstar.empleados.services import obtener_hijos_de_empleado


# ────────────────────────────────────────────────────────────────────────────
# Helpers
# ────────────────────────────────────────────────────────────────────────────

def _archivar_hijo(db, hij_id: int) -> None:
    """Helper: marca hijo como inactivo directamente en BD."""
    db.execute("UPDATE hijo SET hij_activo = 0 WHERE hij_id = ?", (hij_id,))
    db.commit()


# ────────────────────────────────────────────────────────────────────────────
# Casos exitosos — lista de hijos
# ────────────────────────────────────────────────────────────────────────────

class TestObtenerHijosExitoso:

    def test_empleado_con_hijos_retorna_ok(self, db_con_hijos):
        """Juan Pérez (emp_id=1) tiene 2 hijos activos: Pedro y Carlos."""
        resultado = obtener_hijos_de_empleado(1, db_con_hijos)
        assert resultado.ok

    def test_empleado_retorna_lista_tipo_correcto(self, db_con_hijos):
        resultado = obtener_hijos_de_empleado(1, db_con_hijos)
        assert isinstance(resultado.valor, list)

    def test_empleado_activo_retorna_hijos_correctos(self, db_con_hijos):
        """Juan (emp_id=1) tiene a Pedro (hij_id=1) y Carlos (hij_id=3)."""
        resultado = obtener_hijos_de_empleado(1, db_con_hijos)
        ruts = {h.rut for h in resultado.valor}
        assert "987654325" in ruts   # Pedro Pérez
        assert "333333333" in ruts   # Carlos Pérez

    def test_empleado_con_1_hijo_retorna_lista_de_1(self, db_con_hijos):
        """Ana Gómez (emp_id=2) tiene solo a Luis."""
        resultado = obtener_hijos_de_empleado(2, db_con_hijos)
        assert resultado.ok
        assert len(resultado.valor) == 1
        assert resultado.valor[0].rut == "222222222"

    def test_empleado_sin_hijos_retorna_lista_vacia(self, db_con_empleados):
        """
        Juan Pérez existe pero no tiene hijos en este fixture.
        Caso no técnico: usuario consulta empleado recién registrado.
        Espera: [] — NUNCA una excepción o mensaje de error.
        """
        resultado = obtener_hijos_de_empleado(1, db_con_empleados)
        assert resultado.ok
        assert resultado.valor == []

    def test_cantidad_hijos_activos_es_correcta(self, db_con_hijos):
        """Juan tiene 2 hijos activos: Pedro y Carlos."""
        resultado = obtener_hijos_de_empleado(1, db_con_hijos)
        assert len(resultado.valor) == 2


# ────────────────────────────────────────────────────────────────────────────
# Hijo archivado — NO debe aparecer en la consulta
# ────────────────────────────────────────────────────────────────────────────

class TestHijoArchivadoNoVisible:

    def test_hijo_archivado_no_aparece(self, db_con_hijos):
        """
        CRÍTICO: Pedro fue archivado (UC-04c).
        La encargada consulta a Juan → solo Carlos debe aparecer.
        Un hijo archivado mezclado con activos causaría confusión operativa.
        """
        _archivar_hijo(db_con_hijos, hij_id=1)  # archiva Pedro
        resultado = obtener_hijos_de_empleado(1, db_con_hijos)
        assert resultado.ok
        ruts = {h.rut for h in resultado.valor}
        assert "987654325" not in ruts   # Pedro NO aparece
        assert "333333333" in ruts        # Carlos SÍ aparece

    def test_todos_hijos_archivados_retorna_lista_vacia(self, db_con_hijos):
        """
        Si todos los hijos de un empleado están archivados,
        la lista debe ser vacía — no es un error.
        """
        _archivar_hijo(db_con_hijos, hij_id=1)  # Pedro
        _archivar_hijo(db_con_hijos, hij_id=3)  # Carlos
        resultado = obtener_hijos_de_empleado(1, db_con_hijos)
        assert resultado.ok
        assert resultado.valor == []

    def test_count_decrece_al_archivar(self, db_con_hijos):
        """Archivar un hijo reduce el conteo en 1."""
        antes = len(obtener_hijos_de_empleado(1, db_con_hijos).valor)
        _archivar_hijo(db_con_hijos, hij_id=1)
        despues = len(obtener_hijos_de_empleado(1, db_con_hijos).valor)
        assert despues == antes - 1


# ────────────────────────────────────────────────────────────────────────────
# Empleado inactivo — debe mostrar sus hijos igual (consulta histórica)
# ────────────────────────────────────────────────────────────────────────────

class TestEmpleadoInactivo:

    def test_empleado_inactivo_muestra_sus_hijos(self, db_con_hijos):
        """
        Ana Gómez está inactiva (emp_activo=0), pero tiene a Luis registrado.
        UC-03 es una consulta directa por emp_id — no filtra por emp_activo.
        La encargada puede verificar datos históricos de empleados archivados.
        """
        resultado = obtener_hijos_de_empleado(2, db_con_hijos)
        assert resultado.ok
        assert len(resultado.valor) == 1
        assert resultado.valor[0].rut == "222222222"


# ────────────────────────────────────────────────────────────────────────────
# Empleado inexistente — error controlado, nunca stacktrace
# ────────────────────────────────────────────────────────────────────────────

class TestEmpleadoInexistente:

    def test_emp_id_inexistente_retorna_err(self, db_con_empleados):
        """
        CRÍTICO contexto no técnico: si la UI envía un ID adulterado o
        hay un bug de navegación, debe recibir un error manejado,
        NUNCA una excepción de Python sin capturar.
        """
        resultado = obtener_hijos_de_empleado(9999, db_con_empleados)
        assert not resultado.ok

    def test_emp_id_inexistente_codigo_no_encontrado(self, db_con_empleados):
        resultado = obtener_hijos_de_empleado(9999, db_con_empleados)
        assert resultado.codigo == ErrorCodigo.NO_ENCONTRADO

    def test_emp_id_cero_retorna_err(self, db_con_empleados):
        """ID=0 es inválido en SQLite AUTOINCREMENT — debe ser controlado."""
        resultado = obtener_hijos_de_empleado(0, db_con_empleados)
        assert not resultado.ok


# ────────────────────────────────────────────────────────────────────────────
# Edad informativa (UC-03: edad HOY, no al 31-dic)
# ────────────────────────────────────────────────────────────────────────────

class TestEdadInformativa:

    def test_hijo_tiene_campo_edad(self, db_con_hijos):
        """El modelo HijoActivoRead debe exponer la edad al día de consulta."""
        resultado = obtener_hijos_de_empleado(1, db_con_hijos)
        hijo = next(h for h in resultado.valor if h.rut == "987654325")
        assert hasattr(hijo, "edad")

    def test_edad_es_entero(self, db_con_hijos):
        resultado = obtener_hijos_de_empleado(1, db_con_hijos)
        for h in resultado.valor:
            assert isinstance(h.edad, int)

    def test_edad_pedro_es_13_antes_del_cumpleanos(self, db_con_hijos, monkeypatch):
        """
        Pedro nació 2012-03-10. Referencia fija: 2026-03-01.
        Aún no ha cumplido años en 2026 → edad = 13, NO 14.
        CRÍTICO: la documentación exige distinguir edad_hoy (display)
        de edad_al_31dic (elegibilidad). No deben confundirse en UI.
        """
        from bienstar.core.fechas import calcular_edad

        monkeypatch.setattr(
            "bienstar.empleados.models.edad_hoy",
            lambda fn: calcular_edad(fn, date(2026, 3, 1)),
        )
        resultado = obtener_hijos_de_empleado(1, db_con_hijos)
        pedro = next(h for h in resultado.valor if h.rut == "987654325")
        assert pedro.edad == 13

    def test_edad_carlos_mayor_de_14(self, db_con_hijos):
        """
        Carlos (nac 2005-01-15) aparece en la lista aunque tenga >14 años
        (UC-03 es informativa, no filtra por elegibilidad).
        """
        resultado = obtener_hijos_de_empleado(1, db_con_hijos)
        carlos = next(h for h in resultado.valor if h.rut == "333333333")
        assert carlos.edad > 14

    def test_lista_no_filtra_por_elegibilidad(self, db_con_hijos):
        """
        UC-03 muestra TODOS los hijos activos, incluyendo mayores de 14.
        El filtro de elegibilidad pertenece a UC-06, no aquí.
        """
        resultado = obtener_hijos_de_empleado(1, db_con_hijos)
        # Juan tiene pedro (13) y carlos (21) → 2 hijos, no solo 1
        assert len(resultado.valor) == 2


# ────────────────────────────────────────────────────────────────────────────
# Estructura del modelo HijoActivoRead
# ────────────────────────────────────────────────────────────────────────────

class TestModeloHijoActivo:

    def test_modelo_tiene_rut(self, db_con_hijos):
        resultado = obtener_hijos_de_empleado(1, db_con_hijos)
        assert all(hasattr(h, "rut") for h in resultado.valor)

    def test_modelo_tiene_nombre(self, db_con_hijos):
        resultado = obtener_hijos_de_empleado(1, db_con_hijos)
        assert all(hasattr(h, "nombre") for h in resultado.valor)

    def test_modelo_tiene_fecha_nac(self, db_con_hijos):
        resultado = obtener_hijos_de_empleado(1, db_con_hijos)
        for h in resultado.valor:
            assert isinstance(h.fecha_nac, date)

    def test_modelo_tiene_sexo(self, db_con_hijos):
        resultado = obtener_hijos_de_empleado(1, db_con_hijos)
        for h in resultado.valor:
            assert h.sexo in ("MASCULINO", "FEMENINO")

    def test_modelo_tiene_hij_id(self, db_con_hijos):
        """
        hij_id es necesario para que la UI dispare acciones sobre el hijo
        (archivar, reasignar, corregir RUT). Sin él la UI queda ciega.
        """
        resultado = obtener_hijos_de_empleado(1, db_con_hijos)
        assert all(hasattr(h, "hij_id") for h in resultado.valor)
        assert all(isinstance(h.hij_id, int) for h in resultado.valor)

    def test_modelo_es_inmutable(self, db_con_hijos):
        """Frozen dataclass — la UI no puede modificar el read model."""
        resultado = obtener_hijos_de_empleado(1, db_con_hijos)
        hijo = resultado.valor[0]
        with pytest.raises((AttributeError, TypeError)):
            hijo.nombre = "MODIFICADO"  # type: ignore
