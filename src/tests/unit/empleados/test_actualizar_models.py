# tests/unit/empleados/test_actualizar_models.py
#
# UC-04: Modificar datos de empleado o hijo — validación de modelos de entrada
#
# Críticos por contexto no técnico:
#   - Encargada puede borrar un campo antes de guardar (campo vacío / solo espacios)
#   - Puede pegar texto largo (nombre > 100 chars)
#   - Puede ingresar fecha en formato día/mes/año en vez de YYYY-MM-DD
#   - Puede ingresar una fecha futura si confunde año
#   - RUT NO forma parte de estos comandos (se maneja solo con corregir_rut)
#   - Solo los campos de dominio cambian; el ID del registro no se incluye
# =============================================================================

import pytest
from bienstar.core.result import ErrorCodigo, Ok
from bienstar.empleados.models import ActualizarEmpleadoInput, ActualizarHijoInput


# ────────────────────────────────────────────────────────────────────────────
# Helpers
# ────────────────────────────────────────────────────────────────────────────

def cmd_emp(**kwargs) -> ActualizarEmpleadoInput:
    """
    Comando base válido para actualizar empleado.
    Sobreescribir campos para probar casos específicos.
    """
    defaults = {
        "nombre":        "JUAN PÉREZ ACTUALIZADO",
        "fecha_nac":     "1990-05-15",
        "sexo":          "MASCULINO",
        "tipo_contrato": "PLANTA",
        "fecha_inicio":  "2020-01-01",
        "salud":         None,
        "direccion":     None,
        "comuna":        None,
    }
    resultado = ActualizarEmpleadoInput.crear(**{**defaults, **kwargs})
    assert resultado.ok, (
        f"cmd_emp() produjo datos inválidos: {resultado.mensaje}"
    )
    return resultado.valor


def cmd_hijo(**kwargs) -> ActualizarHijoInput:
    """Comando base válido para actualizar hijo."""
    defaults = {
        "nombre":    "PEDRO PÉREZ ACTUALIZADO",
        "fecha_nac": "2012-03-10",
        "sexo":      "MASCULINO",
    }
    resultado = ActualizarHijoInput.crear(**{**defaults, **kwargs})
    assert resultado.ok, (
        f"cmd_hijo() produjo datos inválidos: {resultado.mensaje}"
    )
    return resultado.valor


# ────────────────────────────────────────────────────────────────────────────
# ActualizarEmpleadoInput — casos exitosos
# ────────────────────────────────────────────────────────────────────────────

class TestActualizarEmpleadoInputValido:

    def test_crear_retorna_ok(self):
        resultado = ActualizarEmpleadoInput.crear(
            nombre="JUAN PÉREZ",
            fecha_nac="1990-05-15",
            sexo="MASCULINO",
            tipo_contrato="PLANTA",
            fecha_inicio="2020-01-01",
        )
        assert resultado.ok

    def test_nombre_se_normaliza_mayusculas(self):
        cmd = ActualizarEmpleadoInput.crear(
            nombre="juan pérez",
            fecha_nac="1990-05-15",
            sexo="MASCULINO",
            tipo_contrato="PLANTA",
            fecha_inicio="2020-01-01",
        ).valor
        assert cmd.nombre == "JUAN PÉREZ"

    def test_nombre_se_normaliza_sin_espacios_extremos(self):
        cmd = ActualizarEmpleadoInput.crear(
            nombre="  JUAN PÉREZ  ",
            fecha_nac="1990-05-15",
            sexo="MASCULINO",
            tipo_contrato="PLANTA",
            fecha_inicio="2020-01-01",
        ).valor
        assert cmd.nombre == "JUAN PÉREZ"

    def test_sexo_case_insensitive_aceptado(self):
        """Encargada puede tipear 'femenino' en minúscula — debe normalizarse."""
        resultado = ActualizarEmpleadoInput.crear(
            nombre="ANA GÓMEZ",
            fecha_nac="1985-01-01",
            sexo="femenino",
            tipo_contrato="CONTRATA",
            fecha_inicio="2018-03-01",
        )
        assert resultado.ok
        assert resultado.valor.sexo == "FEMENINO"

    def test_tipo_contrato_todos_validos(self):
        for contrato in ("PLANTA", "CONTRATA", "EDUCACION", "CEMENTERIO", "JUBILADO", "PSICOTECNICO"):
            r = ActualizarEmpleadoInput.crear(
                nombre="TEST",
                fecha_nac="1980-01-01",
                sexo="MASCULINO",
                tipo_contrato=contrato,
                fecha_inicio="2010-01-01",
            )
            assert r.ok, f"Contrato '{contrato}' no debería ser rechazado"

    def test_campos_opcionales_pueden_ser_none(self):
        cmd = cmd_emp(salud=None, direccion=None, comuna=None)
        assert cmd.salud is None
        assert cmd.direccion is None
        assert cmd.comuna is None

    def test_no_tiene_campo_rut(self):
        """
        ActualizarEmpleadoInput NO incluye RUT. El RUT se maneja
        exclusivamente con corregir_rut (UC-04). Verificar que no
        existe el atributo evita que la UI lo intente enviar aquí.
        """
        cmd = cmd_emp()
        assert not hasattr(cmd, "rut")


# ────────────────────────────────────────────────────────────────────────────
# ActualizarEmpleadoInput — validaciones críticas (contexto no técnico)
# ────────────────────────────────────────────────────────────────────────────

class TestActualizarEmpleadoInputInvalido:

    def test_nombre_vacio_rechazado(self):
        """
        Encargada borra el nombre del campo antes de guardar.
        NUNCA permite persistir una persona sin nombre visible.
        """
        r = ActualizarEmpleadoInput.crear(
            nombre="",
            fecha_nac="1990-01-01",
            sexo="MASCULINO",
            tipo_contrato="PLANTA",
            fecha_inicio="2020-01-01",
        )
        assert not r.ok
        assert r.codigo == ErrorCodigo.CAMPO_REQUERIDO

    def test_nombre_solo_espacios_rechazado(self):
        """
        Encargada tipea solo espacios en el campo nombre.
        Caso muy común en usuarios no técnicos que "limpian" un campo.
        """
        r = ActualizarEmpleadoInput.crear(
            nombre="   ",
            fecha_nac="1990-01-01",
            sexo="MASCULINO",
            tipo_contrato="PLANTA",
            fecha_inicio="2020-01-01",
        )
        assert not r.ok
        assert r.codigo == ErrorCodigo.CAMPO_REQUERIDO

    def test_nombre_demasiado_largo_rechazado(self):
        """
        Encargada pega texto de un correo con nombre completo formal (>100 chars).
        Debe rechazarse con mensaje claro antes de llegar a la BD.
        """
        r = ActualizarEmpleadoInput.crear(
            nombre="A" * 101,
            fecha_nac="1990-01-01",
            sexo="MASCULINO",
            tipo_contrato="PLANTA",
            fecha_inicio="2020-01-01",
        )
        assert not r.ok
        assert r.codigo == ErrorCodigo.LONGITUD_INVALIDA

    def test_nombre_exactamente_100_chars_aceptado(self):
        """Límite exacto debe ser aceptado (inclusive)."""
        r = ActualizarEmpleadoInput.crear(
            nombre="A" * 100,
            fecha_nac="1990-01-01",
            sexo="MASCULINO",
            tipo_contrato="PLANTA",
            fecha_inicio="2020-01-01",
        )
        assert r.ok

    def test_fecha_nac_formato_incorrecto_rechazado(self):
        """
        Encargada ingresa '15/03/1990' (formato chileno habitual).
        YYYY-MM-DD es el único formato aceptado.
        """
        r = ActualizarEmpleadoInput.crear(
            nombre="JUAN",
            fecha_nac="15/03/1990",
            sexo="MASCULINO",
            tipo_contrato="PLANTA",
            fecha_inicio="2020-01-01",
        )
        assert not r.ok
        assert r.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_fecha_nac_futura_rechazada(self):
        """Nadie nace en el futuro. Probablemente confusión de año."""
        r = ActualizarEmpleadoInput.crear(
            nombre="JUAN",
            fecha_nac="2099-01-01",
            sexo="MASCULINO",
            tipo_contrato="PLANTA",
            fecha_inicio="2020-01-01",
        )
        assert not r.ok
        assert r.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_sexo_invalido_rechazado(self):
        """
        Encargada tipea 'M' o 'H' en vez de 'MASCULINO'.
        El campo debe indicar el valor esperado en el mensaje de error.
        """
        r = ActualizarEmpleadoInput.crear(
            nombre="JUAN",
            fecha_nac="1990-01-01",
            sexo="H",
            tipo_contrato="PLANTA",
            fecha_inicio="2020-01-01",
        )
        assert not r.ok
        assert r.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_tipo_contrato_invalido_rechazado(self):
        """'HONORARIOS' no es tipo de contrato válido en este municipio."""
        r = ActualizarEmpleadoInput.crear(
            nombre="JUAN",
            fecha_nac="1990-01-01",
            sexo="MASCULINO",
            tipo_contrato="HONORARIOS",
            fecha_inicio="2020-01-01",
        )
        assert not r.ok
        assert r.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_fecha_inicio_formato_incorrecto_rechazado(self):
        r = ActualizarEmpleadoInput.crear(
            nombre="JUAN",
            fecha_nac="1990-01-01",
            sexo="MASCULINO",
            tipo_contrato="PLANTA",
            fecha_inicio="enero 2020",
        )
        assert not r.ok
        assert r.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_campos_obligatorios_requeridos(self):
        """Cada campo obligatorio vacío individualmente → CAMPO_REQUERIDO."""
        campos_req = {
            "nombre": "",
            "fecha_nac": "",
            "sexo": "",
            "tipo_contrato": "",
            "fecha_inicio": "",
        }
        for campo, valor_vacio in campos_req.items():
            base = {
                "nombre": "JUAN",
                "fecha_nac": "1990-01-01",
                "sexo": "MASCULINO",
                "tipo_contrato": "PLANTA",
                "fecha_inicio": "2020-01-01",
            }
            base[campo] = valor_vacio
            r = ActualizarEmpleadoInput.crear(**base)
            assert not r.ok, f"Campo '{campo}' vacío debería rechazarse"
            assert r.codigo == ErrorCodigo.CAMPO_REQUERIDO


# ────────────────────────────────────────────────────────────────────────────
# ActualizarHijoInput — casos exitosos
# ────────────────────────────────────────────────────────────────────────────

class TestActualizarHijoInputValido:

    def test_crear_retorna_ok(self):
        resultado = ActualizarHijoInput.crear(
            nombre="PEDRO PÉREZ",
            fecha_nac="2012-03-10",
            sexo="MASCULINO",
        )
        assert resultado.ok

    def test_nombre_normalizado_mayusculas(self):
        cmd = ActualizarHijoInput.crear(
            nombre="pedro pérez",
            fecha_nac="2012-03-10",
            sexo="MASCULINO",
        ).valor
        assert cmd.nombre == "PEDRO PÉREZ"

    def test_sexo_case_insensitive_normalizado(self):
        r = ActualizarHijoInput.crear(
            nombre="SOFÍA",
            fecha_nac="2015-06-01",
            sexo="femenino",
        )
        assert r.ok
        assert r.valor.sexo == "FEMENINO"

    def test_no_tiene_campo_rut(self):
        """
        ActualizarHijoInput tampoco incluye RUT (idéntico a empleado).
        El RUT de un hijo también se maneja solo con corregir_rut.
        """
        cmd = cmd_hijo()
        assert not hasattr(cmd, "rut")


# ────────────────────────────────────────────────────────────────────────────
# ActualizarHijoInput — validaciones críticas
# ────────────────────────────────────────────────────────────────────────────

class TestActualizarHijoInputInvalido:

    def test_nombre_vacio_rechazado(self):
        r = ActualizarHijoInput.crear(nombre="", fecha_nac="2012-01-01", sexo="MASCULINO")
        assert not r.ok
        assert r.codigo == ErrorCodigo.CAMPO_REQUERIDO

    def test_nombre_solo_espacios_rechazado(self):
        r = ActualizarHijoInput.crear(nombre="   ", fecha_nac="2012-01-01", sexo="MASCULINO")
        assert not r.ok
        assert r.codigo == ErrorCodigo.CAMPO_REQUERIDO

    def test_fecha_nac_futura_rechazada(self):
        r = ActualizarHijoInput.crear(nombre="PEDRO", fecha_nac="2099-01-01", sexo="MASCULINO")
        assert not r.ok
        assert r.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_fecha_nac_hoy_rechazada(self):
        """
        Un hijo no puede nacer hoy mismo (fecha solo puede ser ANTERIOR a hoy).
        RF-MVP-01: fecha_nacimiento < fecha_actual.
        """
        from datetime import date
        hoy = date.today().isoformat()
        r = ActualizarHijoInput.crear(nombre="PEDRO", fecha_nac=hoy, sexo="MASCULINO")
        assert not r.ok
        assert r.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_fecha_nac_formato_chileno_rechazado(self):
        """'10/03/2012' es formato habitual en Chile — debe rechazarse con mensaje claro."""
        r = ActualizarHijoInput.crear(nombre="PEDRO", fecha_nac="10/03/2012", sexo="MASCULINO")
        assert not r.ok
        assert r.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_sexo_invalido_rechazado(self):
        r = ActualizarHijoInput.crear(nombre="PEDRO", fecha_nac="2012-01-01", sexo="OTRO")
        assert not r.ok
        assert r.codigo == ErrorCodigo.VALOR_INVALIDO

    def test_todos_campos_obligatorios(self):
        """Los tres campos son obligatorios — vacío en cualquiera → error."""
        for campo in ("nombre", "fecha_nac", "sexo"):
            base = {"nombre": "PEDRO", "fecha_nac": "2012-01-01", "sexo": "MASCULINO"}
            base[campo] = ""
            r = ActualizarHijoInput.crear(**base)
            assert not r.ok, f"Campo '{campo}' vacío debería rechazarse"


# ─────────────────────────────────────────────────────────────────────────────
# Normalización de espacios múltiples — comandos de actualización
# ─────────────────────────────────────────────────────────────────────────────

class TestNormalizacionEspaciosActualizar:
    """
    Al editar un empleado o hijo, la operadora puede dejar espacios
    dobles al copiar el nombre de una planilla o corregir un typo.
    El sistema debe normalizar antes de persistir.
    """

    @pytest.mark.parametrize("entrada,esperado", [
        ("JUAN  PÉREZ",                    "JUAN PÉREZ"),
        ("  JUAN   PÉREZ   GONZÁLEZ  ",    "JUAN PÉREZ GONZÁLEZ"),
        ("juan   pérez\tgonzález",         "JUAN PÉREZ GONZÁLEZ"),
    ])
    def test_actualizar_empleado_nombre_espacio_unico(self, entrada, esperado):
        """
        ActualizarEmpleadoInput normaliza el nombre al guardar cambios.
        cmd_emp() devuelve el objeto directamente (ya validado internamente).
        """
        obj = cmd_emp(nombre=entrada)
        assert obj.nombre == esperado, (
            f"Entrada: {entrada!r} → esperado {esperado!r}, "
            f"obtenido {obj.nombre!r}"
        )

    @pytest.mark.parametrize("entrada,esperado", [
        ("SOFÍA  VÁSQUEZ",               "SOFÍA VÁSQUEZ"),
        ("  SOFÍA   VÁSQUEZ   ROJAS  ",  "SOFÍA VÁSQUEZ ROJAS"),
    ])
    def test_actualizar_hijo_nombre_espacio_unico(self, entrada, esperado):
        """
        ActualizarHijoInput aplica la misma normalización.
        cmd_hijo() devuelve el objeto directamente (ya validado internamente).
        """
        obj = cmd_hijo(nombre=entrada)
        assert obj.nombre == esperado
