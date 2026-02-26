# empleados/models.py

from __future__ import annotations
from dataclasses import dataclass
from datetime import date

from bienstar.core.result import Err, ErrorCodigo, Ok, Result
from bienstar.core.validaciones import es_rut_valido, limpiar_rut

SEXOS_VALIDOS: frozenset[str] = frozenset({"MASCULINO", "FEMENINO"})
CONTRATOS_VALIDOS: frozenset[str] = frozenset({
    "PLANTA", "CONTRATA", "EDUCACION",
    "CEMENTERIO", "JUBILADO", "PSICOTECNICO"
})


@dataclass
class NuevoEmpleadoCmd:
    """
    Comando validado para registrar un empleado.
    No instanciar directamente — usar NuevoEmpleadoCmd.crear().
    Si este objeto existe, todos sus datos son válidos. Sin excepciones.
    """
    rut:           str
    nombre:        str
    fecha_nac:     str
    sexo:          str
    tipo_contrato: str
    fecha_inicio:  str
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
        direccion:     str | None = None,
        comuna:        str | None = None,
    ) -> Result[NuevoEmpleadoCmd]:
        """
        Construye un NuevoEmpleadoCmd validado.

        Retorna:
            Ok[NuevoEmpleadoCmd]  — todos los datos son válidos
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


@dataclass(frozen=True)
class EmpleadoRegistrado:
    emp_id:        int
    per_id:        int
    rut:           str
    nombre:        str
    fecha_nac:     str
    sexo:          str
    tipo_contrato: str
    fecha_inicio:  str