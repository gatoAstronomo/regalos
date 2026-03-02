# tests/unit/empleados/test_validacion_dos_capas.py
#
# Verifica el sistema de validación en dos capas para los modelos Input.
#
# CAPA 1 (UI, tiempo real):
#   Los métodos estáticos validar_<campo>() son llamados por la UI cuando
#   el widget pierde el foco (editingFinished / focusOut signal).
#   → Retornan Err | None.
#   → Err.campo identifica el widget a resaltar SIN parsear Err.mensaje.
#   → Err.mensaje es el texto a mostrar debajo del campo.
#
# CAPA 2 (submit/service):
#   .crear() valida todos los campos secuencialmente antes de construir
#   el objeto. Usa internamente los mismos validadores de capa 1 (DRY).
#   → Err.campo permite a la UI colocar el foco en el campo fallido.
#
# GARANTÍA DE CONSISTENCIA:
#   Si todos los validar_<campo>() retornan None para un conjunto de valores,
#   entonces .crear() con esos mismos valores SIEMPRE retorna Ok.
#   No puede haber un campo que pase la capa 1 y falle en la capa 2.
#
# ESCENARIOS CRÍTICOS POR CONTEXTO OPERATIVO NO TÉCNICO:
#   - La UI debe saber QUÉ campo resaltar, no solo QUE hay un error genérico.
#   - Un error "Valor inválido" sin campo="sexo" no sirve para la UI.
#   - La operadora ve el borde rojo en el campo incorrecto de inmediato.
# =============================================================================

import pytest
from datetime import date, timedelta

from bienstar.core.result import Err, ErrorCodigo
from bienstar.empleados.models import (
    ActualizarEmpleadoInput,
    ActualizarHijoInput,
    NuevoEmpleadoInput,
    NuevoHijoInput,
)


# ════════════════════════════════════════════════════════════════════════════
# SECCIÓN 1: Err.campo — attr existe y está tipado correctamente
# ════════════════════════════════════════════════════════════════════════════

class TestErrCampoAtributo:

    def test_err_tiene_atributo_campo(self):
        err = Err(ErrorCodigo.CAMPO_REQUERIDO, "obligatorio", campo="nombre")
        assert hasattr(err, "campo")

    def test_err_campo_es_none_por_defecto(self):
        """Errores de servicio/BD no llevan campo — deben ser None, no ausentes."""
        err = Err(ErrorCodigo.ERROR_BD, "Error de base de datos")
        assert err.campo is None

    def test_err_campo_establecido_correctamente(self):
        err = Err(ErrorCodigo.RUT_INVALIDO, "RUT inválido", campo="rut")
        assert err.campo == "rut"

    def test_err_es_inmutable(self):
        """Frozen dataclass — campo no puede modificarse una vez creado."""
        err = Err(ErrorCodigo.CAMPO_REQUERIDO, "obligatorio", campo="nombre")
        with pytest.raises((AttributeError, TypeError)):
            err.campo = "otro"  # type: ignore


# ════════════════════════════════════════════════════════════════════════════
# SECCIÓN 2: NuevoEmpleadoInput — Capa 1 (validar_* individuales)
# ════════════════════════════════════════════════════════════════════════════

class TestNuevoEmpleadoInputCapa1:
    """
    Simula la UI validando campo por campo cuando el usuario sale de cada widget.
    Cada método debe retornar None (válido) o Err con .campo correcto.
    """

    # ── validar_rut ──────────────────────────────────────────────────────────

    def test_validar_rut_valido_retorna_none(self):
        assert NuevoEmpleadoInput.validar_rut("16530195-1") is None

    def test_validar_rut_con_puntos_valido_retorna_none(self):
        """La UI puede enviar '50.000.000-7' — debe aceptarse."""
        assert NuevoEmpleadoInput.validar_rut("50.000.000-7") is None

    def test_validar_rut_invalido_err_campo_rut(self):
        err = NuevoEmpleadoInput.validar_rut("12345678-0")  # DV incorrecto
        assert err is not None
        assert err.campo == "rut"
        assert err.codigo == ErrorCodigo.RUT_INVALIDO

    def test_validar_rut_vacio_err_campo_rut(self):
        err = NuevoEmpleadoInput.validar_rut("")
        assert err is not None
        assert err.campo == "rut"
        assert err.codigo == ErrorCodigo.CAMPO_REQUERIDO

    # ── validar_nombre ───────────────────────────────────────────────────────

    def test_validar_nombre_valido_retorna_none(self):
        assert NuevoEmpleadoInput.validar_nombre("JUAN PÉREZ") is None

    def test_validar_nombre_vacio_err_campo_nombre(self):
        """Encargada borra el nombre antes de guardar → error inmediato."""
        err = NuevoEmpleadoInput.validar_nombre("")
        assert err is not None
        assert err.campo == "nombre"
        assert err.codigo == ErrorCodigo.CAMPO_REQUERIDO

    def test_validar_nombre_espacios_err_campo_nombre(self):
        err = NuevoEmpleadoInput.validar_nombre("   ")
        assert err is not None
        assert err.campo == "nombre"

    def test_validar_nombre_largo_err_campo_nombre(self):
        err = NuevoEmpleadoInput.validar_nombre("A" * 101)
        assert err is not None
        assert err.campo == "nombre"
        assert err.codigo == ErrorCodigo.LONGITUD_INVALIDA

    def test_validar_nombre_100_chars_retorna_none(self):
        """Límite exacto aceptado."""
        assert NuevoEmpleadoInput.validar_nombre("A" * 100) is None

    # ── validar_fecha_nac ────────────────────────────────────────────────────

    def test_validar_fecha_nac_valida_retorna_none(self):
        assert NuevoEmpleadoInput.validar_fecha_nac("1990-05-15") is None

    def test_validar_fecha_nac_formato_chileno_err_campo(self):
        """'15/05/1990' es muy común en Chile — debe rechazarse con campo correcto."""
        err = NuevoEmpleadoInput.validar_fecha_nac("15/05/1990")
        assert err is not None
        assert err.campo == "fecha_nac"
        assert err.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_validar_fecha_nac_futura_err_campo(self):
        err = NuevoEmpleadoInput.validar_fecha_nac("2099-01-01")
        assert err is not None
        assert err.campo == "fecha_nac"

    def test_validar_fecha_nac_vacia_err_campo(self):
        err = NuevoEmpleadoInput.validar_fecha_nac("")
        assert err is not None
        assert err.campo == "fecha_nac"
        assert err.codigo == ErrorCodigo.CAMPO_REQUERIDO

    def test_validar_fecha_nac_empleado_acepta_hoy(self):
        """
        Para empleados, hoy es aceptado (estricta=False).
        Para hijos, hoy se rechaza (estricta=True). Verificar distinción.
        """
        hoy = date.today().isoformat()
        assert NuevoEmpleadoInput.validar_fecha_nac(hoy) is None

    # ── validar_sexo ─────────────────────────────────────────────────────────

    def test_validar_sexo_masculino_retorna_none(self):
        assert NuevoEmpleadoInput.validar_sexo("MASCULINO") is None

    def test_validar_sexo_femenino_retorna_none(self):
        assert NuevoEmpleadoInput.validar_sexo("FEMENINO") is None

    def test_validar_sexo_case_insensitive(self):
        """'masculino' en minúscula debe aceptarse."""
        assert NuevoEmpleadoInput.validar_sexo("masculino") is None

    def test_validar_sexo_invalido_err_campo_sexo(self):
        """'H' o 'M' son abreviaturas comunes — rechazadas con campo='sexo'."""
        err = NuevoEmpleadoInput.validar_sexo("H")
        assert err is not None
        assert err.campo == "sexo"
        assert err.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_validar_sexo_vacio_err_campo_sexo(self):
        err = NuevoEmpleadoInput.validar_sexo("")
        assert err is not None
        assert err.campo == "sexo"
        assert err.codigo == ErrorCodigo.CAMPO_REQUERIDO

    # ── validar_tipo_contrato ────────────────────────────────────────────────

    def test_validar_tipo_contrato_validos(self):
        for tc in ("PLANTA", "CONTRATA", "EDUCACION", "CEMENTERIO", "JUBILADO", "PSICOTECNICO"):
            assert NuevoEmpleadoInput.validar_tipo_contrato(tc) is None

    def test_validar_tipo_contrato_invalido_err_campo(self):
        err = NuevoEmpleadoInput.validar_tipo_contrato("HONORARIOS")
        assert err is not None
        assert err.campo == "tipo_contrato"
        assert err.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_validar_tipo_contrato_vacio_err_campo(self):
        err = NuevoEmpleadoInput.validar_tipo_contrato("")
        assert err is not None
        assert err.campo == "tipo_contrato"
        assert err.codigo == ErrorCodigo.CAMPO_REQUERIDO

    # ── validar_fecha_inicio ─────────────────────────────────────────────────

    def test_validar_fecha_inicio_valida_retorna_none(self):
        assert NuevoEmpleadoInput.validar_fecha_inicio("2020-01-01") is None

    def test_validar_fecha_inicio_formato_invalido_err_campo(self):
        err = NuevoEmpleadoInput.validar_fecha_inicio("enero 2020")
        assert err is not None
        assert err.campo == "fecha_inicio"
        assert err.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_validar_fecha_inicio_vacia_err_campo(self):
        err = NuevoEmpleadoInput.validar_fecha_inicio("")
        assert err is not None
        assert err.campo == "fecha_inicio"
        assert err.codigo == ErrorCodigo.CAMPO_REQUERIDO


# ════════════════════════════════════════════════════════════════════════════
# SECCIÓN 3: NuevoEmpleadoInput — Capa 2 (.crear()) propaga campo
# ════════════════════════════════════════════════════════════════════════════

class TestNuevoEmpleadoInputCapa2:
    """
    .crear() debe propagar Err.campo en cada fallo para que la UI
    pueda colocar el foco en el campo correcto sin parsear el mensaje.
    """

    def test_crear_error_rut_campo_es_rut(self):
        r = NuevoEmpleadoInput.crear(
            rut="123456780",  # DV incorrecto
            nombre="JUAN", fecha_nac="1990-01-01",
            sexo="MASCULINO", tipo_contrato="PLANTA", fecha_inicio="2020-01-01",
        )
        assert not r.ok
        assert r.campo == "rut"

    def test_crear_error_nombre_campo_es_nombre(self):
        r = NuevoEmpleadoInput.crear(
            rut="16530195-1", nombre="",
            fecha_nac="1990-01-01", sexo="MASCULINO",
            tipo_contrato="PLANTA", fecha_inicio="2020-01-01",
        )
        assert not r.ok
        assert r.campo == "nombre"

    def test_crear_error_sexo_campo_es_sexo(self):
        r = NuevoEmpleadoInput.crear(
            rut="16530195-1", nombre="JUAN",
            fecha_nac="1990-01-01", sexo="H",
            tipo_contrato="PLANTA", fecha_inicio="2020-01-01",
        )
        assert not r.ok
        assert r.campo == "sexo"

    def test_crear_error_tipo_contrato_campo_correcto(self):
        r = NuevoEmpleadoInput.crear(
            rut="16530195-1", nombre="JUAN",
            fecha_nac="1990-01-01", sexo="MASCULINO",
            tipo_contrato="HONORARIOS", fecha_inicio="2020-01-01",
        )
        assert not r.ok
        assert r.campo == "tipo_contrato"

    def test_crear_error_fecha_nac_campo_correcto(self):
        r = NuevoEmpleadoInput.crear(
            rut="16530195-1", nombre="JUAN",
            fecha_nac="15/01/1990",  # formato incorrecto
            sexo="MASCULINO", tipo_contrato="PLANTA", fecha_inicio="2020-01-01",
        )
        assert not r.ok
        assert r.campo == "fecha_nac"

    def test_crear_error_fecha_inicio_campo_correcto(self):
        r = NuevoEmpleadoInput.crear(
            rut="16530195-1", nombre="JUAN",
            fecha_nac="1990-01-01", sexo="MASCULINO",
            tipo_contrato="PLANTA", fecha_inicio="enero 2020",
        )
        assert not r.ok
        assert r.campo == "fecha_inicio"

    def test_crear_ok_campo_es_none(self):
        """En éxito no hay campo de error — Ok no tiene atributo campo."""
        r = NuevoEmpleadoInput.crear(
            rut="16530195-1", nombre="JUAN",
            fecha_nac="1990-01-01", sexo="MASCULINO",
            tipo_contrato="PLANTA", fecha_inicio="2020-01-01",
        )
        assert r.ok
        assert not hasattr(r, "campo")


# ════════════════════════════════════════════════════════════════════════════
# SECCIÓN 4: NuevoHijoInput — Capa 1 y 2
# ════════════════════════════════════════════════════════════════════════════

class TestNuevoHijoInputDosCapas:

    def test_validar_rut_hijo_invalido_campo_rut(self):
        err = NuevoHijoInput.validar_rut("12345678-0")
        assert err is not None
        assert err.campo == "rut"

    def test_validar_nombre_hijo_vacio_campo_nombre(self):
        err = NuevoHijoInput.validar_nombre("")
        assert err is not None
        assert err.campo == "nombre"

    def test_validar_fecha_nac_hijo_hoy_rechazada(self):
        """
        CRÍTICO: Para hijos, la fecha de hoy NO es aceptada (estricta=True).
        Diferente de empleados — la UI debe usar el validador correcto.
        """
        hoy = date.today().isoformat()
        err = NuevoHijoInput.validar_fecha_nac(hoy)
        assert err is not None
        assert err.campo == "fecha_nac"

    def test_validar_fecha_nac_hijo_ayer_aceptada(self):
        ayer = (date.today() - timedelta(days=1)).isoformat()
        assert NuevoHijoInput.validar_fecha_nac(ayer) is None

    def test_validar_sexo_hijo_invalido_campo_sexo(self):
        err = NuevoHijoInput.validar_sexo("OTRO")
        assert err is not None
        assert err.campo == "sexo"

    def test_crear_hijo_error_fecha_nac_campo_correcto(self):
        r = NuevoHijoInput.crear(
            rut="16530195-1", nombre="PEDRO",
            fecha_nac="hoy",  # inválido
            sexo="MASCULINO",
        )
        assert not r.ok
        assert r.campo == "fecha_nac"

    def test_crear_hijo_error_rut_campo_correcto(self):
        r = NuevoHijoInput.crear(
            rut="",  # vacío
            nombre="PEDRO", fecha_nac="2015-01-01", sexo="MASCULINO",
        )
        assert not r.ok
        assert r.campo == "rut"


# ════════════════════════════════════════════════════════════════════════════
# SECCIÓN 5: ActualizarEmpleadoInput y ActualizarHijoInput — campo correcto
# ════════════════════════════════════════════════════════════════════════════

class TestActualizarInputDosCapas:

    def test_actualizar_empleado_validar_nombre_campo(self):
        err = ActualizarEmpleadoInput.validar_nombre("")
        assert err is not None
        assert err.campo == "nombre"

    def test_actualizar_empleado_validar_sexo_campo(self):
        err = ActualizarEmpleadoInput.validar_sexo("X")
        assert err is not None
        assert err.campo == "sexo"

    def test_actualizar_empleado_validar_tipo_contrato_campo(self):
        err = ActualizarEmpleadoInput.validar_tipo_contrato("OTRO")
        assert err is not None
        assert err.campo == "tipo_contrato"

    def test_actualizar_empleado_validar_fecha_nac_campo(self):
        err = ActualizarEmpleadoInput.validar_fecha_nac("15-01-1990")
        assert err is not None
        assert err.campo == "fecha_nac"

    def test_actualizar_empleado_validar_fecha_inicio_campo(self):
        err = ActualizarEmpleadoInput.validar_fecha_inicio("01/2020")
        assert err is not None
        assert err.campo == "fecha_inicio"

    def test_actualizar_empleado_crear_campo_nombre_vacio(self):
        r = ActualizarEmpleadoInput.crear(
            nombre="", fecha_nac="1990-01-01", sexo="MASCULINO",
            tipo_contrato="PLANTA", fecha_inicio="2020-01-01",
        )
        assert not r.ok
        assert r.campo == "nombre"

    def test_actualizar_hijo_validar_nombre_campo(self):
        err = ActualizarHijoInput.validar_nombre("")
        assert err is not None
        assert err.campo == "nombre"

    def test_actualizar_hijo_validar_fecha_nac_hoy_campo(self):
        """Hijo: hoy rechazado, campo='fecha_nac'."""
        hoy = date.today().isoformat()
        err = ActualizarHijoInput.validar_fecha_nac(hoy)
        assert err is not None
        assert err.campo == "fecha_nac"

    def test_actualizar_hijo_validar_sexo_campo(self):
        err = ActualizarHijoInput.validar_sexo("")
        assert err is not None
        assert err.campo == "sexo"

    def test_actualizar_hijo_crear_campo_sexo_invalido(self):
        r = ActualizarHijoInput.crear(
            nombre="PEDRO", fecha_nac="2012-01-01", sexo="OTRO",
        )
        assert not r.ok
        assert r.campo == "sexo"


# ════════════════════════════════════════════════════════════════════════════
# SECCIÓN 6: Garantía de consistencia entre capas
#
# Si todos los validar_<campo>() retornan None → .crear() retorna Ok.
# Esto garantiza que la UI no puede llegar a .crear() con campos inválidos
# si validó correctamente en capa 1.
# ════════════════════════════════════════════════════════════════════════════

class TestConsistenciaEntreCaps:

    def test_empleado_si_todos_validar_pasan_crear_retorna_ok(self):
        """
        Garantía de consistencia: validar campo a campo primero, luego crear.
        Si la UI hace esto bien, crear() SIEMPRE retorna Ok.
        """
        rut = "16530195-1"
        nombre = "JUAN PÉREZ"
        fecha_nac = "1990-05-15"
        sexo = "MASCULINO"
        tipo_contrato = "PLANTA"
        fecha_inicio = "2020-01-01"

        # Simular UI validando campo a campo (capa 1)
        assert NuevoEmpleadoInput.validar_rut(rut) is None
        assert NuevoEmpleadoInput.validar_nombre(nombre) is None
        assert NuevoEmpleadoInput.validar_fecha_nac(fecha_nac) is None
        assert NuevoEmpleadoInput.validar_sexo(sexo) is None
        assert NuevoEmpleadoInput.validar_tipo_contrato(tipo_contrato) is None
        assert NuevoEmpleadoInput.validar_fecha_inicio(fecha_inicio) is None

        # Capa 2: crear() con los mismos datos → Ok garantizado
        r = NuevoEmpleadoInput.crear(
            rut=rut, nombre=nombre, fecha_nac=fecha_nac,
            sexo=sexo, tipo_contrato=tipo_contrato, fecha_inicio=fecha_inicio,
        )
        assert r.ok

    def test_hijo_si_todos_validar_pasan_crear_retorna_ok(self):
        rut = "16530195-1"
        nombre = "PEDRO PÉREZ"
        fecha_nac = "2015-06-01"
        sexo = "MASCULINO"

        assert NuevoHijoInput.validar_rut(rut) is None
        assert NuevoHijoInput.validar_nombre(nombre) is None
        assert NuevoHijoInput.validar_fecha_nac(fecha_nac) is None
        assert NuevoHijoInput.validar_sexo(sexo) is None

        r = NuevoHijoInput.crear(rut=rut, nombre=nombre, fecha_nac=fecha_nac, sexo=sexo)
        assert r.ok

    def test_hijo_fecha_hoy_falla_en_capa1_y_capa2(self):
        """
        La misma regla es consistente: hoy rechazado en capa 1 Y en capa 2.
        Imposible que pase capa 1 pero falle en capa 2.
        """
        hoy = date.today().isoformat()

        err_capa1 = NuevoHijoInput.validar_fecha_nac(hoy)
        assert err_capa1 is not None

        r_capa2 = NuevoHijoInput.crear(
            rut="16530195-1", nombre="PEDRO",
            fecha_nac=hoy, sexo="MASCULINO",
        )
        assert not r_capa2.ok
        # Ambas capas fallan con el mismo campo
        assert err_capa1.campo == r_capa2.campo == "fecha_nac"

    def test_empleado_vs_hijo_fecha_hoy_difiere(self):
        """
        Empleado acepta hoy, hijo rechaza hoy.
        La UI debe usar el validador de la clase correcta según el formulario.
        """
        hoy = date.today().isoformat()
        assert NuevoEmpleadoInput.validar_fecha_nac(hoy) is None   # empleado: OK
        assert NuevoHijoInput.validar_fecha_nac(hoy) is not None   # hijo: ERROR


# ════════════════════════════════════════════════════════════════════════════
# SECCIÓN 7: Mensaje de error en español claro (RNF-MVP-01)
# ════════════════════════════════════════════════════════════════════════════

class TestMensajesEnEspanol:
    """
    RNF-MVP-01: mensajes de error en español claro, sin jerga técnica.
    Los mensajes serán mostrados directamente a la operadora no técnica.
    """

    def test_mensaje_rut_invalido_no_contiene_jerga_tecnica(self):
        err = NuevoEmpleadoInput.validar_rut("123456780")
        assert "constraint" not in err.mensaje.lower()
        assert "exception" not in err.mensaje.lower()
        assert "integer" not in err.mensaje.lower()

    def test_mensaje_campo_requerido_nombra_el_campo(self):
        """La operadora debe saber QUÉ campo completar."""
        err = NuevoEmpleadoInput.validar_nombre("")
        assert "nombre" in err.mensaje.lower()

    def test_mensaje_fecha_invalida_indica_formato(self):
        """'use YYYY-MM-DD' es la instrucción clara para la operadora."""
        err = NuevoEmpleadoInput.validar_fecha_nac("15/01/1990")
        assert "yyyy-mm-dd" in err.mensaje.lower() or "YYYY-MM-DD" in err.mensaje

    def test_mensaje_tipo_contrato_invalido_es_descriptivo(self):
        err = NuevoEmpleadoInput.validar_tipo_contrato("HONORARIOS")
        assert "contrato" in err.mensaje.lower() or "inválido" in err.mensaje.lower()

    def test_mensaje_sexo_invalido_muestra_valores_aceptados(self):
        """La operadora debe saber qué valores son válidos."""
        err = NuevoEmpleadoInput.validar_sexo("H")
        assert "masculino" in err.mensaje.lower() or "femenino" in err.mensaje.lower()
