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
        self.nombre        = self.nombre.strip().upper()
        self.sexo          = self.sexo.strip().upper()
        self.tipo_contrato = self.tipo_contrato.strip().upper()
        if self.direccion:
            self.direccion = self.direccion.strip()
        if self.comuna:
            self.comuna = self.comuna.strip().upper()
        if self.salud:
            self.salud = self.salud.strip().upper()

    # ------------------------------------------------------------------
    # Factory público — única entrada válida desde fuera del módulo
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
        Construye un NuevoEmpleadoInput validado.

        Retorna:
            Ok[NuevoEmpleadoInput]  — todos los datos son válidos
            Err(CAMPO_REQUERIDO)  — campo obligatorio vacío
            Err(LONGITUD_INVALIDA)— campo supera el máximo permitido
            Err(RUT_INVALIDO)     — dígito verificador incorrecto
            Err(VALOR_INVALIDO)   — valor fuera del dominio permitido
        """
        # ── Campos requeridos ────────────────────────────────────────
        campos = {
            "rut":           rut,
            "nombre":        nombre,
            "fecha_nac":     fecha_nac,
            "sexo":          sexo,
            "tipo_contrato": tipo_contrato,
            "fecha_inicio":  fecha_inicio,
        }
        for campo, valor in campos.items():
            if not str(valor).strip():
                return Err(ErrorCodigo.CAMPO_REQUERIDO,
                           f"El campo '{campo}' es obligatorio")

        # ── Longitudes ───────────────────────────────────────────────
        if len(nombre.strip()) > 100:
            return Err(ErrorCodigo.LONGITUD_INVALIDA,
                       "El nombre no puede superar 100 caracteres")

        # ── RUT (RN-MVP-01) ──────────────────────────────────────────
        if not es_rut_valido(rut):
            return Err(ErrorCodigo.RUT_INVALIDO,
                       f"RUT inválido: {rut.strip()}")

        # ── Sexo ─────────────────────────────────────────────────────
        if sexo.strip().upper() not in SEXOS_VALIDOS:
            return Err(ErrorCodigo.VALOR_INVALIDO,
                       f"Sexo inválido: '{sexo}'. "
                       f"Valores aceptados: {sorted(SEXOS_VALIDOS)}")

        # ── Tipo contrato ────────────────────────────────────────────
        if tipo_contrato.strip().upper() not in CONTRATOS_VALIDOS:
            return Err(ErrorCodigo.VALOR_INVALIDO,
                       f"Tipo de contrato inválido: '{tipo_contrato}'")

        # ── Fechas ───────────────────────────────────────────────────
        try:
            fecha_nac_date = date.fromisoformat(fecha_nac.strip())
        except ValueError:
            return Err(ErrorCodigo.VALOR_INVALIDO,
                       f"Fecha de nacimiento inválida: '{fecha_nac}' "
                       f"(use YYYY-MM-DD)")

        if fecha_nac_date > date.today():
            return Err(ErrorCodigo.VALOR_INVALIDO,
                       "La fecha de nacimiento no puede ser futura")

        try:
            date.fromisoformat(fecha_inicio.strip())
        except ValueError:
            return Err(ErrorCodigo.VALOR_INVALIDO,
                       f"Fecha de inicio inválida: '{fecha_inicio}' "
                       f"(use YYYY-MM-DD)")

        # ── Todo válido — construir el objeto ────────────────────────
        return Ok(cls(
            rut=rut, nombre=nombre, fecha_nac=fecha_nac,
            sexo=sexo, tipo_contrato=tipo_contrato,
            fecha_inicio=fecha_inicio,
            direccion=direccion, comuna=comuna,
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
        self.rut    = limpiar_rut(self.rut)          # normaliza a sin puntos ni guión
        self.nombre = self.nombre.strip().upper()
        self.sexo   = self.sexo.strip().upper()

    @classmethod
    def crear(
        cls,
        rut:       str,
        nombre:    str,
        fecha_nac: str,
        sexo:      str,
    ) -> "Result[NuevoHijoInput]":
        """
        Construye un NuevoHijoInput validado.

        Retorna:
            Ok[NuevoHijoInput]   — todos los datos son válidos
            Err(CAMPO_REQUERIDO) — campo obligatorio vacío
            Err(RUT_INVALIDO)    — dígito verificador incorrecto
            Err(VALOR_INVALIDO)  — sexo fuera de dominio, fecha futura o hoy
        """
        # ── Campos requeridos ────────────────────────────────────────
        campos = {
            "rut":       rut,
            "nombre":    nombre,
            "fecha_nac": fecha_nac,
            "sexo":      sexo,
        }
        for campo, valor in campos.items():
            if not str(valor).strip():
                return Err(ErrorCodigo.CAMPO_REQUERIDO,
                           f"El campo '{campo}' es obligatorio")

        # ── RUT (RN-MVP-01) ──────────────────────────────────────────
        if not es_rut_valido(rut):
            return Err(ErrorCodigo.RUT_INVALIDO,
                       f"RUT inválido: {rut.strip()}")

        # ── Sexo ─────────────────────────────────────────────────────
        if sexo.strip().upper() not in SEXOS_VALIDOS:
            return Err(ErrorCodigo.VALOR_INVALIDO,
                       f"Sexo inválido: '{sexo}'. "
                       f"Valores aceptados: {sorted(SEXOS_VALIDOS)}")

        # ── Fecha de nacimiento ──────────────────────────────────────
        try:
            fecha_nac_date = date.fromisoformat(fecha_nac.strip())
        except ValueError:
            return Err(ErrorCodigo.VALOR_INVALIDO,
                       f"Fecha de nacimiento inválida: '{fecha_nac}' "
                       f"(use YYYY-MM-DD)")

        # RF-MVP-01: debe ser ANTERIOR a hoy (no puede ser hoy ni futuro)
        if fecha_nac_date >= date.today():
            return Err(ErrorCodigo.VALOR_INVALIDO,
                       "La fecha de nacimiento debe ser anterior a la fecha actual")

        # ── Todo válido — construir el objeto ────────────────────────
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

    Campos omitidos intencionalmente:
        - emp_id, per_id: IDs internos, nunca visibles en UI
        - emp_activo: siempre True en esta vista, redundante
        - emp_fecha_baja: NULL en activos, no aplica
    """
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