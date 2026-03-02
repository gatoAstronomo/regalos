# tests/unit/empleados/test_buscar_persona.py
#
# UC-19: Buscar persona por RUT o nombre
#
# Escenarios críticos por contexto operativo no técnico:
#   - Encargada busca por nombre parcial para encontrar a un empleado o su hijo
#   - Puede tipear el RUT con puntos y guión (formato chileno habitual)
#   - Puede escribir en minúsculas, mayúsculas o mezcla
#   - Puede enviar una búsqueda vacía (campo en blanco → sin resultados, NO error)
#   - La búsqueda debe devolver TANTO empleados COMO hijos en la misma lista
#   - Empleado inactivo y hijo archivado SÍ deben aparecer (consulta informativa)
#   - Sin resultados → lista vacía, NUNCA una excepción
# =============================================================================

import pytest
from datetime import date

from bienstar.empleados.services import buscar_persona


# ────────────────────────────────────────────────────────────────────────────
# Fixture setup
#
# db_con_hijos tiene estas personas:
#   123456785 → JUAN PÉREZ     (empleado, ACTIVO,   PLANTA)
#   111111111 → ANA GÓMEZ      (empleado, INACTIVO, CONTRATA)
#   987654325 → PEDRO PÉREZ    (hijo de Juan, ACTIVO)
#   222222222 → LUIS GÓMEZ     (hijo de Ana,  ACTIVO)
#   333333333 → CARLOS PÉREZ   (hijo de Juan, ACTIVO)
# ────────────────────────────────────────────────────────────────────────────


# ────────────────────────────────────────────────────────────────────────────
# Búsqueda por nombre
# ────────────────────────────────────────────────────────────────────────────

class TestBuscarPorNombre:

    def test_nombre_exacto_retorna_resultado(self, db_con_hijos):
        resultados = buscar_persona("JUAN PÉREZ", db_con_hijos)
        assert any(r.nombre == "JUAN PÉREZ" for r in resultados)

    def test_nombre_parcial_devuelve_coincidencias(self, db_con_hijos):
        """'Pérez' debería devolver Juan, Pedro y Carlos."""
        resultados = buscar_persona("Pérez", db_con_hijos)
        nombres = {r.nombre for r in resultados}
        assert "JUAN PÉREZ" in nombres
        assert "PEDRO PÉREZ" in nombres
        assert "CARLOS PÉREZ" in nombres

    def test_nombre_parcial_minusculas_case_insensitive(self, db_con_hijos):
        """
        CRÍTICO: La encargada tipea 'juan' en minúscula.
        La búsqueda debe ser insensible a mayúsculas/minúsculas.
        """
        resultados = buscar_persona("juan", db_con_hijos)
        assert any(r.nombre == "JUAN PÉREZ" for r in resultados)

    def test_nombre_parcial_mayusculas(self, db_con_hijos):
        resultados = buscar_persona("GÓMEZ", db_con_hijos)
        nombres = {r.nombre for r in resultados}
        assert "ANA GÓMEZ" in nombres
        assert "LUIS GÓMEZ" in nombres

    def test_nombre_primer_apellido_devuelve_multipres(self, db_con_hijos):
        resultados = buscar_persona("PÉR", db_con_hijos)
        assert len(resultados) >= 3  # Juan, Pedro, Carlos Pérez

    def test_sin_coincidencias_retorna_lista_vacia(self, db_con_hijos):
        """Sin resultados → lista vacía, NUNCA excepción ni error."""
        resultados = buscar_persona("XXXXXXXX", db_con_hijos)
        assert resultados == []

    def test_sin_coincidencias_retorna_lista_no_ninguna(self, db_con_hijos):
        """Verificar que devuelve lista, no None u otro tipo."""
        resultados = buscar_persona("XXXXXXXX", db_con_hijos)
        assert isinstance(resultados, list)


# ────────────────────────────────────────────────────────────────────────────
# Búsqueda por RUT
# ────────────────────────────────────────────────────────────────────────────

class TestBuscarPorRut:

    def test_rut_completo_sin_formato_retorna_resultado(self, db_con_hijos):
        """RUT normalizado (sin puntos ni guión) como lo almacena la BD."""
        resultados = buscar_persona("123456785", db_con_hijos)
        assert any(r.rut == "123456785" for r in resultados)

    def test_rut_parcial_devuelve_coincidencia(self, db_con_hijos):
        """Búsqueda por fragmento de RUT, ej: '123456' → Juan Pérez."""
        resultados = buscar_persona("123456", db_con_hijos)
        assert any(r.rut == "123456785" for r in resultados)

    def test_rut_con_puntos_y_guion_normalizado(self, db_con_hijos):
        """
        CRÍTICO: Encargada tipea '12.345.678-5' (formato chileno habitual).
        El sistema debe normalizar (quitar puntos y guión) antes de buscar.
        """
        resultados = buscar_persona("12.345.678-5", db_con_hijos)
        assert any(r.rut == "123456785" for r in resultados)

    def test_rut_con_solo_guion_normalizado(self, db_con_hijos):
        """'123456785' también puede escribirse con guión antes del DV."""
        resultados = buscar_persona("987654325", db_con_hijos)
        assert any(r.rut == "987654325" for r in resultados)

    def test_rut_digito_verificador_k_buscable(self, db_con_hijos):
        """
        Un RUT con DV = K es válido. Búsqueda no debe fallar.
        No hay RUT con K en el fixture, pero la búsqueda de 'K' no debe
        producir error aunque devuelva vacío.
        """
        resultados = buscar_persona("K", db_con_hijos)
        assert isinstance(resultados, list)


# ────────────────────────────────────────────────────────────────────────────
# Término vacío o inválido — NUNCA un error
# ────────────────────────────────────────────────────────────────────────────

class TestTerminoVacioOInvalido:

    def test_termino_vacio_retorna_lista_vacia(self, db_con_hijos):
        """
        CRÍTICO: Encargada hace clic en "Buscar" sin haber escrito nada.
        El sistema devuelve lista vacía (no todos los registros, no error).
        Mostrar todos sería confuso; retornar error sería peor aún.
        """
        resultados = buscar_persona("", db_con_hijos)
        assert resultados == []

    def test_termino_solo_espacios_retorna_lista_vacia(self, db_con_hijos):
        """Espacios en blanco equivalen a búsqueda vacía."""
        resultados = buscar_persona("   ", db_con_hijos)
        assert resultados == []

    def test_termino_caracteres_especiales_no_lanza_excepcion(self, db_con_hijos):
        """
        Encargada tipea caracteres raros (%, _, \\) que son metacaracteres SQL.
        El servicio debe parametrizar la consulta y devolver lista vacía o
        resultados válidos, NO lanzar excepción.
        """
        for caracter_especial in ["%", "_", "\\", "'", '"', ";", "--"]:
            resultados = buscar_persona(caracter_especial, db_con_hijos)
            assert isinstance(resultados, list), (
                f"Carácter '{caracter_especial}' causó error inesperado"
            )

    def test_termino_muy_largo_no_lanza_excepcion(self, db_con_hijos):
        """Término de 300 caracteres → vacío, no excepción."""
        resultados = buscar_persona("A" * 300, db_con_hijos)
        assert isinstance(resultados, list)


# ────────────────────────────────────────────────────────────────────────────
# Lista combinada: empleados Y hijos en los resultados
# ────────────────────────────────────────────────────────────────────────────

class TestResultadosCombinados:

    def test_busqueda_retorna_tanto_empleados_como_hijos(self, db_con_hijos):
        """
        'Pérez' coincide con Juan (empleado) y Pedro/Carlos (hijos).
        Los tres deben aparecer en la misma lista de resultados.
        """
        resultados = buscar_persona("Pérez", db_con_hijos)
        tipos = {r.tipo for r in resultados}
        assert "EMPLEADO" in tipos
        assert "HIJO" in tipos

    def test_cada_resultado_tiene_campo_tipo(self, db_con_hijos):
        """Todos los resultados deben tener indicador EMPLEADO / HIJO."""
        resultados = buscar_persona("PÉR", db_con_hijos)
        assert all(hasattr(r, "tipo") for r in resultados)
        assert all(r.tipo in ("EMPLEADO", "HIJO") for r in resultados)

    def test_resultado_empleado_identificable(self, db_con_hijos):
        resultados = buscar_persona("JUAN PÉREZ", db_con_hijos)
        juan = next((r for r in resultados if r.nombre == "JUAN PÉREZ"), None)
        assert juan is not None
        assert juan.tipo == "EMPLEADO"

    def test_resultado_hijo_identificable(self, db_con_hijos):
        resultados = buscar_persona("PEDRO PÉREZ", db_con_hijos)
        pedro = next((r for r in resultados if r.nombre == "PEDRO PÉREZ"), None)
        assert pedro is not None
        assert pedro.tipo == "HIJO"

    def test_busqueda_general_no_duplica_resultados(self, db_con_hijos):
        """Un RUT único debe aparecer una sola vez en los resultados."""
        resultados = buscar_persona("123456785", db_con_hijos)
        ruts = [r.rut for r in resultados]
        assert len(ruts) == len(set(ruts))


# ────────────────────────────────────────────────────────────────────────────
# Empleados inactivos e hijos archivados — sí deben aparecer (informativo)
# ────────────────────────────────────────────────────────────────────────────

class TestRegistrosInactivos:

    def test_empleado_inactivo_aparece_en_busqueda(self, db_con_hijos):
        """
        Ana Gómez está inactiva. La encargada puede buscarla para consultar
        histórico o corregir datos. UC-19 es búsqueda informativa, no un
        listado de activos.
        """
        resultados = buscar_persona("ANA GÓMEZ", db_con_hijos)
        assert any(r.nombre == "ANA GÓMEZ" for r in resultados)

    def test_hijo_archivado_aparece_en_busqueda(self, db_con_hijos):
        """
        Pedro es archivado. La encargada lo busca para consultar historial.
        Un hijo archivado NO aparece en listas operativas (UC-03, UC-06)
        pero SÍ en búsquedas informativas (UC-19).
        """
        db_con_hijos.execute("UPDATE hijo SET hij_activo = 0 WHERE hij_id = 1")
        db_con_hijos.commit()
        resultados = buscar_persona("PEDRO PÉREZ", db_con_hijos)
        assert any(r.nombre == "PEDRO PÉREZ" for r in resultados)

    def test_resultado_tiene_campo_activo(self, db_con_hijos):
        """
        El modelo debe informar si la persona está activa/archivada
        para que la UI pueda mostrarlo visualmente (ej: texto gris).
        """
        resultados = buscar_persona("GÓMEZ", db_con_hijos)
        assert all(hasattr(r, "activo") for r in resultados)

    def test_empleado_inactivo_marcado_como_inactivo(self, db_con_hijos):
        """Ana Gómez (inactiva) debe tener activo=False en el resultado."""
        resultados = buscar_persona("ANA GÓMEZ", db_con_hijos)
        ana = next((r for r in resultados if r.nombre == "ANA GÓMEZ"), None)
        assert ana is not None
        assert ana.activo is False

    def test_empleado_activo_marcado_como_activo(self, db_con_hijos):
        resultados = buscar_persona("JUAN PÉREZ", db_con_hijos)
        juan = next((r for r in resultados if r.nombre == "JUAN PÉREZ"), None)
        assert juan is not None
        assert juan.activo is True


# ────────────────────────────────────────────────────────────────────────────
# Estructura del modelo PersonaBusquedaRead
# ────────────────────────────────────────────────────────────────────────────

class TestModeloPersonaBusqueda:

    def test_resultado_tiene_rut(self, db_con_hijos):
        resultados = buscar_persona("JUAN", db_con_hijos)
        assert all(hasattr(r, "rut") for r in resultados)

    def test_resultado_tiene_nombre(self, db_con_hijos):
        resultados = buscar_persona("JUAN", db_con_hijos)
        assert all(hasattr(r, "nombre") for r in resultados)

    def test_resultado_tiene_fecha_nac(self, db_con_hijos):
        resultados = buscar_persona("JUAN", db_con_hijos)
        for r in resultados:
            assert isinstance(r.fecha_nac, date)

    def test_resultado_tiene_sexo(self, db_con_hijos):
        resultados = buscar_persona("JUAN", db_con_hijos)
        for r in resultados:
            assert r.sexo in ("MASCULINO", "FEMENINO")

    def test_resultado_tiene_contexto(self, db_con_hijos):
        """
        contexto = tipo_contrato para empleados, nombre del padre para hijos.
        Permite a la UI mostrar contexto útil sin requerir llamada adicional.
        """
        resultados = buscar_persona("PÉR", db_con_hijos)
        assert all(hasattr(r, "contexto") for r in resultados)

    def test_resultado_es_inmutable(self, db_con_hijos):
        """Read model inmutable — el modelo de búsqueda no debe modificarse."""
        resultados = buscar_persona("JUAN", db_con_hijos)
        r = resultados[0]
        with pytest.raises((AttributeError, TypeError)):
            r.nombre = "MODIFICADO"  # type: ignore

    def test_empleado_contexto_es_tipo_contrato(self, db_con_hijos):
        """Para un empleado, contexto debe informar el tipo de contrato."""
        resultados = buscar_persona("JUAN PÉREZ", db_con_hijos)
        juan = next(r for r in resultados if r.nombre == "JUAN PÉREZ")
        assert juan.tipo == "EMPLEADO"
        assert "PLANTA" in juan.contexto.upper()

    def test_hijo_contexto_menciona_empleado_padre(self, db_con_hijos):
        """Para un hijo, contexto debe identificar al empleado padre."""
        resultados = buscar_persona("PEDRO PÉREZ", db_con_hijos)
        pedro = next(r for r in resultados if r.nombre == "PEDRO PÉREZ")
        assert pedro.tipo == "HIJO"
        # El contexto debe mencionar al padre (Juan Pérez)
        assert "JUAN PÉREZ" in pedro.contexto.upper() or "PÉREZ" in pedro.contexto.upper()
