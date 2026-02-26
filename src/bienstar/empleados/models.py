from __future__ import annotations
from dataclasses import dataclass
from datetime import date


# ---------------------------------------------------------------------------
# Tipos válidos — espejo de los CHECK del schema, definidos una sola vez
# ---------------------------------------------------------------------------
SEXOS_VALIDOS: frozenset[str] = frozenset({"MASCULINO", "FEMENINO"})

CONTRATOS_VALIDOS: frozenset[str] = frozenset({
    "PLANTA", "CONTRATA", "EDUCACION",
    "CEMENTERIO", "JUBILADO", "PSICOTECNICO"
})


# ---------------------------------------------------------------------------
# Comando de entrada — lo que la UI construye y le pasa al service
# Representa la INTENCIÓN del usuario, no el estado de la BD.
# Todos los campos son strings porque vienen de inputs de formulario.
# ---------------------------------------------------------------------------
@dataclass
class NuevoEmpleadoCmd:
    rut:            str
    nombre:         str
    fecha_nac:      str        # ISO: "YYYY-MM-DD"
    sexo:           str        # "MASCULINO" | "FEMENINO"
    tipo_contrato:  str        # ver CONTRATOS_VALIDOS
    fecha_inicio:   str        # ISO: "YYYY-MM-DD"
    direccion:      str | None = None
    comuna:         str | None = None

    def __post_init__(self) -> None:
        """Normalización defensiva — no validación de negocio."""
        self.rut           = self.rut.strip().upper()
        self.nombre        = self.nombre.strip().upper()
        self.sexo          = self.sexo.strip().upper()
        self.tipo_contrato = self.tipo_contrato.strip().upper()
        if self.direccion:
            self.direccion = self.direccion.strip()
        if self.comuna:
            self.comuna = self.comuna.strip().upper()


# ---------------------------------------------------------------------------
# Resultado exitoso — lo que el service retorna al completar el registro
# Representa el estado PERSISTIDO, con los ids generados por la BD.
# frozen=True porque es un valor de retorno, no debe mutarse.
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class EmpleadoRegistrado:
    emp_id:         int
    per_id:         int
    rut:            str
    nombre:         str
    fecha_nac:      str
    sexo:           str
    tipo_contrato:  str
    fecha_inicio:   str