# empleados/models.py
from __future__ import annotations
import sqlite3
from dataclasses import dataclass
from datetime import date

from bienstar.core.fechas import edad_hoy
from bienstar.core.result import Err, ErrorCodigo, Ok, Result
from bienstar.core.rut import es_rut_valido, limpiar_rut

SEXOS_VALIDOS: frozenset[str] = frozenset({"MASCULINO", "FEMENINO"})
CONTRATOS_VALIDOS: frozenset[str] = frozenset({
    "PLANTA", "CONTRATA", "EDUCACION",
    "CEMENTERIO", "JUBILADO", "PSICOTECNICO"
})


# ─────────────────────────────────────────────────────────────────────────────
# Validadores por campo — module-level, privados
#
# Cada función valida UN solo campo y retorna Err (con campo= establecido)
# o None si el valor es aceptable.
#
# Se consumen en DOS capas:
#
#   Capa 1 (UI, tiempo real):
#       La UI llama a los métodos estáticos validar_<campo>() de cada Input
#       class cuando el widget pierde el foco (editingFinished / focusOut).
#       → Err.campo identifica programáticamente el widget a resaltar.
#       → Err.mensaje es el texto que aparece bajo el campo.
#
#   Capa 2 (submit / service):
#       .crear() recorre los validadores internamente antes de construir
#       el objeto.  Si hay error, lo propaga con campo= ya establecido
#       para que la UI sepa dónde colocar el foco en caso de que no se
#       haya validado en tiempo real.
#
# Separar la lógica de dominio aquí (DRY) garantiza que ambas capas son
# idénticas: no puede haber un campo que pase la capa 1 y falle en la 2.
# ─────────────────────────────────────────────────────────────────────────────

def _v_nombre(valor: str, campo: str = "nombre") -> Err | None:
    """Nombre obligatorio, máximo 100 caracteres."""
    if not valor.strip():
        return Err(ErrorCodigo.CAMPO_REQUERIDO,
                   f"El campo '{campo}' es obligatorio", campo=campo)
    if len(valor.strip()) > 100:
        return Err(ErrorCodigo.LONGITUD_INVALIDA,
                   "El nombre no puede superar 100 caracteres", campo=campo)
    return None


def _v_rut(valor: str) -> Err | None:
    """RUT obligatorio con dígito verificador válido. Acepta '12.345.678-K'."""
    if not valor.strip():
        return Err(ErrorCodigo.CAMPO_REQUERIDO,
                   "El campo 'rut' es obligatorio", campo="rut")
    if not es_rut_valido(valor):
        return Err(ErrorCodigo.RUT_INVALIDO,
                   f"RUT inválido: {valor.strip()}", campo="rut")
    return None


def _v_sexo(valor: str) -> Err | None:
    """Sexo obligatorio: MASCULINO o FEMENINO (insensible a mayúsculas)."""
    if not valor.strip():
        return Err(ErrorCodigo.CAMPO_REQUERIDO,
                   "El campo 'sexo' es obligatorio", campo="sexo")
    if valor.strip().upper() not in SEXOS_VALIDOS:
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   f"Sexo inválido: '{valor}'. "
                   f"Valores aceptados: {sorted(SEXOS_VALIDOS)}", campo="sexo")
    return None


def _v_tipo_contrato(valor: str) -> Err | None:
    """Tipo de contrato obligatorio; debe estar en CONTRATOS_VALIDOS."""
    if not valor.strip():
        return Err(ErrorCodigo.CAMPO_REQUERIDO,
                   "El campo 'tipo_contrato' es obligatorio", campo="tipo_contrato")
    if valor.strip().upper() not in CONTRATOS_VALIDOS:
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   f"Tipo de contrato inválido: '{valor}'", campo="tipo_contrato")
    return None


def _v_fecha_nac(valor: str, *, estricta: bool) -> Err | None:
    """
    Fecha de nacimiento obligatoria, formato ISO (YYYY-MM-DD).

        estricta=False — empleado: fecha <= hoy  (> hoy se rechaza)
        estricta=True  — hijo:     fecha < hoy   (>= hoy se rechaza)

    La diferencia es intencional: un empleado teóricamente podría nacer
    hoy (alta el mismo día), mientras que un hijo registrado hoy no puede
    haber nacido hoy (no tiene sentido operativo).
    """
    if not valor.strip():
        return Err(ErrorCodigo.CAMPO_REQUERIDO,
                   "El campo 'fecha_nac' es obligatorio", campo="fecha_nac")
    try:
        d = date.fromisoformat(valor.strip())
    except ValueError:
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   f"Fecha de nacimiento inválida: '{valor}' (use YYYY-MM-DD)",
                   campo="fecha_nac")
    if estricta and d >= date.today():
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   "La fecha de nacimiento debe ser anterior a la fecha actual",
                   campo="fecha_nac")
    if not estricta and d > date.today():
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   "La fecha de nacimiento no puede ser futura",
                   campo="fecha_nac")
    return None


def _v_fecha_inicio(valor: str) -> Err | None:
    """Fecha de inicio obligatoria, formato ISO (YYYY-MM-DD), sin restricción de rango."""
    if not valor.strip():
        return Err(ErrorCodigo.CAMPO_REQUERIDO,
                   "El campo 'fecha_inicio' es obligatorio", campo="fecha_inicio")
    try:
        date.fromisoformat(valor.strip())
    except ValueError:
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   f"Fecha de inicio inválida: '{valor}' (use YYYY-MM-DD)",
                   campo="fecha_inicio")
    return None


@dataclass
class NuevoEmpleadoInput:
    """
    Comando validado para registrar un empleado.
    No instanciar directamente — usar NuevoEmpleadoInput.crear().
    Si este objeto existe, todos sus datos son válidos. Sin excepciones.
    """
    rut:           str
    nombre:        str
    fecha_nac:     str
    sexo:          str
    tipo_contrato: str
    fecha_inicio:  str
    salud:         str | None = None
    direccion:     str | None = None
    comuna:        str | None = None

    # ------------------------------------------------------------------
    # Constructor privado — solo normaliza, no valida
    # La validación ocurre en .crear() antes de llegar aquí
    # ------------------------------------------------------------------
    def __post_init__(self) -> None:
        self.rut           = limpiar_rut(self.rut)          # "12345678-9"
        self.nombre        = " ".join(self.nombre.split()).upper()
        self.sexo          = self.sexo.strip().upper()
        self.tipo_contrato = self.tipo_contrato.strip().upper()
        if self.direccion:
            self.direccion = self.direccion.strip()
        if self.comuna:
            self.comuna = self.comuna.strip().upper()
        if self.salud:
            self.salud = self.salud.strip().upper()

    # ------------------------------------------------------------------
    # Validadores por campo — Capa 1: llamados por la UI en tiempo real
    # Cada método valida un solo campo y retorna:
    #   None     — valor aceptable
    #   Err(...) — error con .campo y .mensaje listos para mostrar
    # ------------------------------------------------------------------

    @staticmethod
    def validar_rut(valor: str) -> Err | None:
        """→ campo='rut'. Valida DV y formato. Acepta '12.345.678-K'."""
        return _v_rut(valor)

    @staticmethod
    def validar_nombre(valor: str) -> Err | None:
        """→ campo='nombre'. Obligatorio, máximo 100 caracteres."""
        return _v_nombre(valor)

    @staticmethod
    def validar_fecha_nac(valor: str) -> Err | None:
        """→ campo='fecha_nac'. ISO, no futura (empleado: hoy aceptado)."""
        return _v_fecha_nac(valor, estricta=False)

    @staticmethod
    def validar_sexo(valor: str) -> Err | None:
        """→ campo='sexo'. MASCULINO | FEMENINO (case-insensitive)."""
        return _v_sexo(valor)

    @staticmethod
    def validar_tipo_contrato(valor: str) -> Err | None:
        """→ campo='tipo_contrato'. Debe estar en CONTRATOS_VALIDOS."""
        return _v_tipo_contrato(valor)

    @staticmethod
    def validar_fecha_inicio(valor: str) -> Err | None:
        """→ campo='fecha_inicio'. ISO, sin restricción de rango."""
        return _v_fecha_inicio(valor)

    # ------------------------------------------------------------------
    # Factory público — Capa 2: valida todos los campos antes del submit
    # Internamente reutiliza los mismos validadores de la capa 1 (DRY).
    # Garantía: si cada campo pasó la capa 1, .crear() siempre retorna Ok.
    # ------------------------------------------------------------------
    @classmethod
    def crear(
        cls,
        rut:           str,
        nombre:        str,
        fecha_nac:     str,
        sexo:          str,
        tipo_contrato: str,
        fecha_inicio:  str,
        salud:         str | None = None,
        direccion:     str | None = None,
        comuna:        str | None = None,
    ) -> Result[NuevoEmpleadoInput]:
        """
        Construye un NuevoEmpleadoInput validado (Capa 2 — submit).

        Retorna Ok si todos los campos son válidos; Err en el primer fallo.
        El Err incluye .campo para que la UI sepa dónde mostrar el error.

        Para validación campo a campo (Capa 1), usar los métodos validar_*
        estáticos de esta misma clase.
        """
        if (err := cls.validar_rut(rut))                    is not None: return err
        if (err := cls.validar_nombre(nombre))               is not None: return err
        if (err := cls.validar_fecha_nac(fecha_nac))         is not None: return err
        if (err := cls.validar_sexo(sexo))                   is not None: return err
        if (err := cls.validar_tipo_contrato(tipo_contrato)) is not None: return err
        if (err := cls.validar_fecha_inicio(fecha_inicio))   is not None: return err
        return Ok(cls(
            rut=rut, nombre=nombre, fecha_nac=fecha_nac,
            sexo=sexo, tipo_contrato=tipo_contrato,
            fecha_inicio=fecha_inicio,
            salud=salud, direccion=direccion, comuna=comuna,
        ))


# ─────────────────────────────────────────────────────────────────────────────
# COMANDO: NuevoHijoInput
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class NuevoHijoInput:
    """
    Comando validado para registrar un hijo (beneficio navideño).
    No instanciar directamente — usar NuevoHijoInput.crear().
    Si este objeto existe, todos sus datos son válidos. Sin excepciones.

    Trazabilidad:
        RF-MVP-03: hijo tiene RUT, nombre, fecha_nac y sexo
        RN-MVP-01: RUT con dígito verificador válido
        RN-MVP-06: edad NO se almacena; se calcula desde fecha_nac
    """
    rut:       str
    nombre:    str
    fecha_nac: str
    sexo:      str

    def __post_init__(self) -> None:
        self.rut    = limpiar_rut(self.rut)
        self.nombre = " ".join(self.nombre.split()).upper()
        self.sexo   = self.sexo.strip().upper()

    # ------------------------------------------------------------------
    # Validadores por campo — Capa 1: llamados por la UI en tiempo real
    # ------------------------------------------------------------------

    @staticmethod
    def validar_rut(valor: str) -> Err | None:
        """→ campo='rut'. Valida DV y formato. Acepta '12.345.678-K'."""
        return _v_rut(valor)

    @staticmethod
    def validar_nombre(valor: str) -> Err | None:
        """→ campo='nombre'. Obligatorio, máximo 100 caracteres."""
        return _v_nombre(valor)

    @staticmethod
    def validar_fecha_nac(valor: str) -> Err | None:
        """→ campo='fecha_nac'. ISO, estrictamente ANTES de hoy (hijo)."""
        return _v_fecha_nac(valor, estricta=True)

    @staticmethod
    def validar_sexo(valor: str) -> Err | None:
        """→ campo='sexo'. MASCULINO | FEMENINO (case-insensitive)."""
        return _v_sexo(valor)

    # ------------------------------------------------------------------
    # Factory público — Capa 2: valida todos los campos antes del submit
    # ------------------------------------------------------------------
    @classmethod
    def crear(
        cls,
        rut:       str,
        nombre:    str,
        fecha_nac: str,
        sexo:      str,
    ) -> "Result[NuevoHijoInput]":
        """
        Construye un NuevoHijoInput validado (Capa 2 — submit).

        Retorna Ok si todos los campos son válidos; Err en el primer fallo.
        El Err incluye .campo para que la UI sepa dónde mostrar el error.
        """
        if (err := cls.validar_rut(rut))              is not None: return err
        if (err := cls.validar_nombre(nombre))          is not None: return err
        if (err := cls.validar_fecha_nac(fecha_nac))    is not None: return err
        if (err := cls.validar_sexo(sexo))              is not None: return err
        return Ok(cls(rut=rut, nombre=nombre, fecha_nac=fecha_nac, sexo=sexo))


# ─────────────────────────────────────────────────────────────────────────────
# READ MODELS
# Representan filas que salen de la BD, ya validadas por constraints.
# Son inmutables (frozen=True): nunca se modifican, se descartan y recrean.
# Se construyen desde sqlite3.Row vía .desde_row() — única entrada válida.
# ─────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class EmpleadoActivoRead:
    """
    Proyección de v_empleados_activos.
    Usado en: tabla principal de empleados, búsquedas, selector de empleado
    al registrar hijos o cargas.

    Campos omitidos intencionalmente en la UI pero presentes:
        - emp_id: necesario para llamar a obtener_hijos_de_empleado() y otros servicios.
          Se incluye aquí, pero NUNCA se muestra en la interfaz gráfica.
        - per_id: no necesario en la UI, se omite
        - emp_activo: siempre True en esta vista, redundante
        - emp_fecha_baja: NULL en activos, no aplica
    """
    emp_id:         int          # ID interno — no mostrar en UI, usar para service calls
    rut:            str
    nombre:         str
    fecha_nac:      date
    sexo:           str          # 'MASCULINO' | 'FEMENINO'
    salud:          str | None   # NULL permitido en BD
    tipo_contrato:  str
    fecha_inicio:   date

    # ------------------------------------------------------------------
    # Campos calculados — no vienen de la BD, se derivan en Python
    # CONTEXTO DISPLAY: fecha de referencia = hoy (date.today())
    # NO usar para evaluar elegibilidad de regalo (eso es edad_al_31dic)
    # Ver core/fechas.py para la distinción entre ambos contextos.
    # ------------------------------------------------------------------
    @property
    def edad(self) -> int:
        """CONTEXTO DISPLAY: años cumplidos al día de hoy. RN-MVP-06: nunca almacenada."""
        return edad_hoy(self.fecha_nac)

    @property
    def nombre_salud_display(self) -> str:
        """Etiqueta amigable para UI. NULL → 'Sin registrar'."""
        return self.salud if self.salud else "Sin registrar"

    # ------------------------------------------------------------------
    # Constructor desde sqlite3.Row — única entrada válida desde fuera
    # ------------------------------------------------------------------
    @classmethod
    def desde_row(cls, row: sqlite3.Row) -> EmpleadoActivoRead:
        return cls(
            emp_id        = row["emp_id"],
            rut           = row["per_rut"],
            nombre        = row["per_nombre"],
            fecha_nac     = date.fromisoformat(row["per_fecha_nac"]),
            sexo          = row["per_sexo"],
            salud         = row["per_salud"],
            tipo_contrato = row["emp_tipo_contrato"],
            fecha_inicio  = date.fromisoformat(row["emp_fecha_inicio"]),
        )


@dataclass(frozen=True)
class HijoElegibleRead:
    """
    Proyección de v_hijos_con_edad, filtrada por EDAD_MAX_REGALO.
    Usado en: tabla de elegibles navidad, generación de lista de regalos,
    exportación Excel del proceso navideño.

    'elegible' aquí significa: edad <= config.EDAD_MAX_REGALO
    Y empleado activo (garantizado por la vista).
    El filtro de edad se aplica en el servicio, no en la vista (RN-MVP-05).
    """
    rut:             str
    nombre:          str
    fecha_nac:       date
    sexo:            str      # 'MASCULINO' | 'FEMENINO'
    edad_en_año_regalo: int   # años que cumple EN el año del proceso, no hoy
    nombre_empleado: str      # desnormalizado desde persona del empleado
    rut_empleado:    str      # para cruzar con otros módulos si es necesario

    @property
    def sexo_display(self) -> str:
        """Etiqueta para columna en tabla UI y exportación Excel."""
        return "F" if self.sexo == "FEMENINO" else "M"

    @classmethod
    def desde_row(cls, row: sqlite3.Row) -> HijoElegibleRead:
        return cls(
            rut             = row["per_rut"],
            nombre          = row["per_nombre"],
            fecha_nac       = date.fromisoformat(row["per_fecha_nac"]),
            sexo            = row["per_sexo"],
            edad_en_año_regalo = int(row["edad_en_año_regalo"]),
            nombre_empleado = row["nombre_empleado"],
            rut_empleado    = row["rut_empleado"],
        )


@dataclass(frozen=True)
class CargaVigenteRead:
    """
    Proyección de v_cargas_vigentes.
    Usado en: tabla de cargas por empleado, cálculo de asignación familiar,
    exportación del listado de cargas.

    'vigente' significa: cf_fecha_termino IS NULL o futura (filtrado en vista).
    """
    # ── Identificación de la carga ────────────────────────────────────
    rut_carga:             str
    nombre_carga:          str
    sexo_carga:            str       # 'MASCULINO' | 'FEMENINO'
    fecha_nac_carga:       date
    edad_carga:            int       # calculado en vista SQL

    # ── Relación con el empleado ──────────────────────────────────────
    rut_empleado:          str
    nombre_empleado:       str

    # ── Datos de la carga en sí ───────────────────────────────────────
    tipo_relacion:         str       # valor del CHECK enum en BD
    fecha_inicio:          date
    fecha_termino:         date | None   # None = vigente sin fecha de término
    condicion_especial:    str | None    # "estudiante regular", "inválido", etc.

    @property
    def tipo_relacion_display(self) -> str:
        """
        Etiqueta amigable para UI. Mapea los valores internos del CHECK
        a texto en español natural que la encargada reconoce.
        RNF-MVP-01: lenguaje natural, sin valores técnicos visibles.
        """
        _etiquetas: dict[str, str] = {
            "CONYUGE":                   "Cónyuge",
            "CONYUGE_EMBARAZADA":        "Cónyuge embarazada",
            "TRABAJADORA_EMBARAZADA":    "Trabajadora embarazada",
            "CONVIVIENTE_CIVIL":         "Conviviente civil (AUC)",
            "HIJO":                      "Hijo/a",
            "HIJO_INVALIDO":             "Hijo/a inválido/a",
            "NIETO":                     "Nieto/a",
            "MADRE_VIUDA":               "Madre viuda",
            "ASCENDIENTE":               "Padre/madre/abuelo/a",
            "MENOR_JUDICIAL":            "Menor (resolución judicial)",
            "MENOR_INSTITUCIONAL":       "Menor institucional",
        }
        return _etiquetas.get(self.tipo_relacion, self.tipo_relacion)

    @property
    def sexo_display(self) -> str:
        return "F" if self.sexo_carga == "FEMENINO" else "M"

    @property
    def vigente_indefinido(self) -> bool:
        """True si la carga no tiene fecha de término definida."""
        return self.fecha_termino is None

    @classmethod
    def desde_row(cls, row: sqlite3.Row) -> CargaVigenteRead:
        return cls(
            rut_carga          = row["rut_carga"],
            nombre_carga       = row["nombre_carga"],
            sexo_carga         = row["sexo_carga"],
            fecha_nac_carga    = date.fromisoformat(row["fecha_nac_carga"]),
            edad_carga         = int(row["edad_carga"]),
            rut_empleado       = row["rut_empleado"],
            nombre_empleado    = row["nombre_empleado"],
            tipo_relacion      = row["cf_tipo_relacion"],
            fecha_inicio       = date.fromisoformat(row["cf_fecha_inicio"]),
            fecha_termino      = (
                date.fromisoformat(row["cf_fecha_termino"])
                if row["cf_fecha_termino"] else None
            ),
            condicion_especial = row["cf_condicion_especial"],
        )


# ─────────────────────────────────────────────────────────────────────────────
# COMANDO: ActualizarEmpleadoInput  (UC-04)
#
# Idéntico a NuevoEmpleadoInput EXCEPTO que NO incluye el RUT.
# El RUT se corrige exclusivamente mediante corregir_rut() (UC-04 RUT).
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class ActualizarEmpleadoInput:
    """
    Comando validado para actualizar datos de un empleado existente.
    No incluye RUT — usar corregir_rut() para ese caso.
    No instanciar directamente — usar ActualizarEmpleadoInput.crear().
    """
    nombre:        str
    fecha_nac:     str
    sexo:          str
    tipo_contrato: str
    fecha_inicio:  str
    salud:         str | None = None
    direccion:     str | None = None
    comuna:        str | None = None

    def __post_init__(self) -> None:
        self.nombre        = " ".join(self.nombre.split()).upper()
        self.sexo          = self.sexo.strip().upper()
        self.tipo_contrato = self.tipo_contrato.strip().upper()
        if self.direccion:
            self.direccion = self.direccion.strip()
        if self.comuna:
            self.comuna = self.comuna.strip().upper()
        if self.salud:
            self.salud = self.salud.strip().upper()

    # ------------------------------------------------------------------
    # Validadores por campo — Capa 1: llamados por la UI en tiempo real
    # ------------------------------------------------------------------

    @staticmethod
    def validar_nombre(valor: str) -> Err | None:
        """→ campo='nombre'. Obligatorio, máximo 100 caracteres."""
        return _v_nombre(valor)

    @staticmethod
    def validar_fecha_nac(valor: str) -> Err | None:
        """→ campo='fecha_nac'. ISO, no futura (empleado: hoy aceptado)."""
        return _v_fecha_nac(valor, estricta=False)

    @staticmethod
    def validar_sexo(valor: str) -> Err | None:
        """→ campo='sexo'. MASCULINO | FEMENINO (case-insensitive)."""
        return _v_sexo(valor)

    @staticmethod
    def validar_tipo_contrato(valor: str) -> Err | None:
        """→ campo='tipo_contrato'. Debe estar en CONTRATOS_VALIDOS."""
        return _v_tipo_contrato(valor)

    @staticmethod
    def validar_fecha_inicio(valor: str) -> Err | None:
        """→ campo='fecha_inicio'. ISO, sin restricción de rango."""
        return _v_fecha_inicio(valor)

    # ------------------------------------------------------------------
    # Factory público — Capa 2: valida todos los campos antes del submit
    # ------------------------------------------------------------------
    @classmethod
    def crear(
        cls,
        nombre:        str,
        fecha_nac:     str,
        sexo:          str,
        tipo_contrato: str,
        fecha_inicio:  str,
        salud:         str | None = None,
        direccion:     str | None = None,
        comuna:        str | None = None,
    ) -> Result["ActualizarEmpleadoInput"]:
        """
        Construye un ActualizarEmpleadoInput validado (Capa 2 — submit).
        Mismas reglas que NuevoEmpleadoInput, excepto que no valida RUT.
        El Err incluye .campo para que la UI sepa dónde mostrar el error.
        """
        if (err := cls.validar_nombre(nombre))               is not None: return err
        if (err := cls.validar_fecha_nac(fecha_nac))          is not None: return err
        if (err := cls.validar_sexo(sexo))                    is not None: return err
        if (err := cls.validar_tipo_contrato(tipo_contrato))  is not None: return err
        if (err := cls.validar_fecha_inicio(fecha_inicio))    is not None: return err
        return Ok(cls(
            nombre=nombre, fecha_nac=fecha_nac, sexo=sexo,
            tipo_contrato=tipo_contrato, fecha_inicio=fecha_inicio,
            salud=salud, direccion=direccion, comuna=comuna,
        ))


# ─────────────────────────────────────────────────────────────────────────────
# COMANDO: ActualizarHijoInput  (UC-04)
#
# Idéntico a NuevoHijoInput EXCEPTO que NO incluye el RUT.
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class ActualizarHijoInput:
    """
    Comando validado para actualizar datos de un hijo existente.
    No incluye RUT — usar corregir_rut() para ese caso.
    No instanciar directamente — usar ActualizarHijoInput.crear().
    """
    nombre:    str
    fecha_nac: str
    sexo:      str

    def __post_init__(self) -> None:
        self.nombre = " ".join(self.nombre.split()).upper()
        self.sexo   = self.sexo.strip().upper()

    # ------------------------------------------------------------------
    # Validadores por campo — Capa 1: llamados por la UI en tiempo real
    # ------------------------------------------------------------------

    @staticmethod
    def validar_nombre(valor: str) -> Err | None:
        """→ campo='nombre'. Obligatorio, máximo 100 caracteres."""
        return _v_nombre(valor)

    @staticmethod
    def validar_fecha_nac(valor: str) -> Err | None:
        """→ campo='fecha_nac'. ISO, estrictamente ANTES de hoy (hijo)."""
        return _v_fecha_nac(valor, estricta=True)

    @staticmethod
    def validar_sexo(valor: str) -> Err | None:
        """→ campo='sexo'. MASCULINO | FEMENINO (case-insensitive)."""
        return _v_sexo(valor)

    # ------------------------------------------------------------------
    # Factory público — Capa 2: valida todos los campos antes del submit
    # ------------------------------------------------------------------
    @classmethod
    def crear(
        cls,
        nombre:    str,
        fecha_nac: str,
        sexo:      str,
    ) -> Result["ActualizarHijoInput"]:
        """
        Construye un ActualizarHijoInput validado (Capa 2 — submit).
        Mismas reglas que NuevoHijoInput, excepto que no valida RUT.
        El Err incluye .campo para que la UI sepa dónde mostrar el error.
        """
        if (err := cls.validar_nombre(nombre))       is not None: return err
        if (err := cls.validar_fecha_nac(fecha_nac))  is not None: return err
        if (err := cls.validar_sexo(sexo))            is not None: return err
        return Ok(cls(nombre=nombre, fecha_nac=fecha_nac, sexo=sexo))


# ─────────────────────────────────────────────────────────────────────────────
# READ MODEL: HijoActivoRead  (UC-03)
#
# Proyección directa de hijo + persona para un emp_id dado.
# Muestra TODOS los hijos activos (hij_activo=1) del empleado,
# independientemente de la edad (UC-03 es informativa, no filtra elegibilidad).
# La edad se calcula al día de hoy (contextual display), no al 31-dic.
# ─────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class HijoActivoRead:
    """
    Proyección de hijo activo para UC-03.

    Distinción clave:
        edad (esta clase) → años cumplidos HOY (display informativo)
        HijoElegibleRead.edad_en_año_regalo → años al 31-dic (elegibilidad)
    """
    hij_id:    int
    rut:       str
    nombre:    str
    fecha_nac: date
    sexo:      str    # 'MASCULINO' | 'FEMENINO'

    @property
    def edad(self) -> int:
        """CONTEXTO DISPLAY: años cumplidos al día de hoy. Ver UC-03."""
        return edad_hoy(self.fecha_nac)

    @property
    def sexo_display(self) -> str:
        return "F" if self.sexo == "FEMENINO" else "M"

    @classmethod
    def desde_row(cls, row: sqlite3.Row) -> "HijoActivoRead":
        return cls(
            hij_id    = row["hij_id"],
            rut       = row["per_rut"],
            nombre    = row["per_nombre"],
            fecha_nac = date.fromisoformat(row["per_fecha_nac"]),
            sexo      = row["per_sexo"],
        )


# ─────────────────────────────────────────────────────────────────────────────
# READ MODEL: PersonaBusquedaRead  (UC-19)
#
# Resultado de búsqueda global por RUT o nombre parcial.
# Combina empleados y hijos en una sola lista homogénea.
# Incluye registros inactivos/archivados (búsqueda informativa).
# ─────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class PersonaBusquedaRead:
    """
    Resultado unificado de buscar_persona().

    tipo     = "EMPLEADO" | "HIJO"
    activo   = True si emp_activo=1 (empleados) o hij_activo=1 (hijos)
    contexto = tipo_contrato para empleados; nombre del empleado padre para hijos
               Permite a la UI mostrar contexto sin llamadas adicionales.
    """
    rut:       str
    nombre:    str
    fecha_nac: date
    sexo:      str     # 'MASCULINO' | 'FEMENINO'
    tipo:      str     # 'EMPLEADO' | 'HIJO'
    activo:    bool
    contexto:  str     # tipo_contrato (emp) / "Hijo de <nombre>" (hijo)