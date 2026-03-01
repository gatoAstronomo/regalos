# =============================================================================
# tests/unit/empleados/test_hijo_models.py
#
# TDD — FASE RED: Tests escritos ANTES de la implementación.
# Todos deben fallar hasta que NuevoHijoInput exista en empleados/models.py.
#
# TRAZABILIDAD:
#   RF-MVP-01 → RUT válido (DV), único, formato sin puntos ni guión
#   RF-MVP-03 → Hijo tiene RUT, nombre, fecha_nac, sexo. Un hijo = un empleado.
#   RN-MVP-01 → Validar dígito verificador en app y BD
#   RN-MVP-04 → Un hijo (per_id) solo asociado a un empleado a la vez
#   RN-MVP-06 → Edad NO se almacena, se calcula dinámicamente
#   RN-MVP-12 → Hijos NUNCA se eliminan físicamente
#   RNF-MVP-03 → Validación en dos capas: BD y aplicación
# =============================================================================
import pytest
from datetime import date
from bienstar.empleados.models import NuevoHijoInput   # ← no existe aún → RED
from bienstar.core.result import Err, ErrorCodigo

# ---------------------------------------------------------------------------
# Datos base reutilizables
# ---------------------------------------------------------------------------
_BASE = {
    "rut":       "16530195-1",
    "nombre":    "PEDRO PÉREZ",
    "fecha_nac": "2012-06-15",
    "sexo":      "MASCULINO",
}


def _crear(**kwargs) -> object:
    return NuevoHijoInput.crear(**{**_BASE, **kwargs})


# =============================================================================
# NuevoHijoInput — factory .crear()
# =============================================================================

class TestNuevoHijoInputDatosValidos:
    """Camino feliz: datos correctos → Ok con el objeto construido."""

    def test_datos_completos_retorna_ok(self):
        resultado = _crear()
        assert resultado.ok
        assert isinstance(resultado.valor, NuevoHijoInput)

    def test_rut_normalizado_sin_puntos_ni_guion(self):
        """
        RF-MVP-01: almacenamiento sin puntos ni guión.
        '50.000.000-7' → '50000007'
        """
        resultado = _crear(rut="50.000.000-7")
        assert resultado.ok
        assert "." not in resultado.valor.rut
        assert "-" not in resultado.valor.rut

    def test_nombre_normalizado_upper(self):
        """Si el operador ingresa minúsculas, el sistema las normaliza."""
        resultado = _crear(nombre="pedro pérez")
        assert resultado.ok
        assert resultado.valor.nombre == "PEDRO PÉREZ"

    def test_nombre_con_tilde_y_enie_se_preserva(self):
        """RF-MVP-01: nombres con tildes y ñ se almacenan sin modificar."""
        resultado = _crear(nombre="María Muñoz")
        assert resultado.ok
        assert "Ñ" in resultado.valor.nombre or "ñ" in resultado.valor.nombre.lower()


class TestNuevoHijoInputRUT:
    """
    RN-MVP-01: algoritmo módulo 11. Debe rechazar DV incorrecto.
    RN-MVP-02: unicidad se garantiza en BD; el modelo solo valida el formato.
    """

    def test_rut_invalido_dv_incorrecto(self):
        resultado = _crear(rut="12345678-9")    # DV correcto es 5, no 9
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.RUT_INVALIDO

    def test_rut_dv_k_minuscula_es_valido(self):
        """Dígito K en minúscula debe normalizarse y aceptarse."""
        resultado = _crear(rut="5765435-k")
        assert resultado.ok

    def test_rut_solo_numeros_sin_dv_es_invalido(self):
        resultado = _crear(rut="12345678")
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.RUT_INVALIDO

    def test_rut_vacio_es_campo_requerido(self):
        resultado = _crear(rut="")
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.CAMPO_REQUERIDO


class TestNuevoHijoInputNombre:
    """RF-MVP-01 y RF-MVP-03: nombre obligatorio."""

    def test_nombre_vacio_campo_requerido(self):
        resultado = _crear(nombre="")
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.CAMPO_REQUERIDO

    def test_nombre_solo_espacios_campo_requerido(self):
        resultado = _crear(nombre="   ")
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.CAMPO_REQUERIDO


class TestNuevoHijoInputFechaNac:
    """
    RF-MVP-01: fecha anterior a hoy, obligatoria.
    RN-MVP-06: edad NO se almacena — la fecha_nac es la única fuente.
    """

    def test_fecha_futura_rechazada(self):
        """Un hijo no pudo nacer en el futuro."""
        resultado = _crear(fecha_nac="2099-01-01")
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_fecha_hoy_rechazada(self):
        """
        RF-MVP-01: fecha de nacimiento debe ser ANTERIOR a fecha actual.
        Nacer hoy implica que en este momento ya entra al sistema;
        la regla es estricta: anterior, no igual.
        """
        resultado = _crear(fecha_nac=date.today().isoformat())
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_fecha_formato_dd_mm_yyyy_rechazada(self):
        """Solo se acepta ISO 8601 (YYYY-MM-DD) para almacenamiento."""
        resultado = _crear(fecha_nac="15/06/2012")
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_fecha_vacia_campo_requerido(self):
        resultado = _crear(fecha_nac="")
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.CAMPO_REQUERIDO

    def test_fecha_valida_pasada_aceptada(self):
        resultado = _crear(fecha_nac="2012-06-15")
        assert resultado.ok


class TestNuevoHijoInputSexo:
    """RF-MVP-01: dominio MASCULINO/FEMENINO."""

    def test_sexo_invalido_rechazado(self):
        resultado = _crear(sexo="M")    # abreviatura no permitida
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_sexo_vacio_campo_requerido(self):
        resultado = _crear(sexo="")
        assert not resultado.ok
        assert resultado.codigo == ErrorCodigo.CAMPO_REQUERIDO

    def test_sexo_masculino_valido(self):
        assert _crear(sexo="MASCULINO").ok

    def test_sexo_femenino_valido(self):
        assert _crear(sexo="FEMENINO").ok

    def test_sexo_minusculas_normalizado(self):
        """El sistema debe normalizar 'masculino' → 'MASCULINO'."""
        resultado = _crear(sexo="masculino")
        assert resultado.ok
        assert resultado.valor.sexo == "MASCULINO"


class TestNuevoHijoInputEdadNoAlmacenada:
    """
    RN-MVP-06: el modelo NO debe tener campo edad.
    Si se almacena la edad, puede quedar desactualizada.
    """

    def test_objeto_no_tiene_atributo_edad(self):
        resultado = _crear()
        assert resultado.ok
        assert not hasattr(resultado.valor, "edad"), (
            "RN-MVP-06: 'edad' NO debe almacenarse. "
            "Calcularla dinámicamente desde fecha_nac."
        )
