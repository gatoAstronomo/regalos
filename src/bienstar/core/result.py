# =============================================================================
# core/result.py — Patrón Result para manejo explícito de errores de negocio
#
# MOTIVACIÓN:
#   Las excepciones modelan errores inesperados de programación.
#   Los errores de negocio (RUT inválido, duplicado, etc.) son casos
#   anticipados que deben ser manejados explícitamente por quien llama.
#
#   El patrón Result hace que el contrato de cada función sea visible
#   en su firma: si retorna Result[Empleado], quien llama SABE que puede
#   fallar y está obligado a verificarlo.
#
# USO:
#   from bienestar.core.result import Result, Ok, Err, ErrorCodigo
#
#   resultado = registrar_empleado(datos)
#   if resultado.ok:
#       print(resultado.valor)       # Empleado registrado
#   else:
#       print(resultado.mensaje)     # "RUT inválido: 12345678-1"
#       print(resultado.codigo)      # ErrorCodigo.RUT_INVALIDO
# =============================================================================

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Generic, TypeVar

T = TypeVar("T")


# ---------------------------------------------------------------------------
# Códigos de error de negocio
# Cada código corresponde a una RN o a una categoría de fallo conocido.
# ---------------------------------------------------------------------------

class ErrorCodigo(Enum):
    # RN-MVP-01
    RUT_INVALIDO        = auto()
    # RN-MVP-02
    RUT_DUPLICADO       = auto()
    # Datos de entrada
    CAMPO_REQUERIDO     = auto()
    LONGITUD_INVALIDA   = auto()
    VALOR_INVALIDO      = auto()
    # Base de datos
    RESTRICCION_BD      = auto()
    ERROR_BD            = auto()
    # Genérico — usar solo cuando ningún otro aplica
    ERROR_DESCONOCIDO   = auto()


# ---------------------------------------------------------------------------
# Tipos Result
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Ok(Generic[T]):
    """
    Resultado exitoso. Contiene el valor producido por la operación.

    Ejemplo:
        return Ok(empleado_creado)
    """
    valor: T
    ok: bool = field(default=True, init=False)

    def __bool__(self) -> bool:
        return True


@dataclass(frozen=True)
class Err:
    """
    Resultado fallido. Contiene el código de error y un mensaje legible.
    El mensaje está pensado para mostrarse directamente en la UI.

    Ejemplo:
        return Err(ErrorCodigo.RUT_INVALIDO, "RUT inválido: 12.345.678-1")
    """
    codigo:  ErrorCodigo
    mensaje: str
    ok: bool = field(default=False, init=False)

    def __bool__(self) -> bool:
        return False


# Alias de tipo para anotar funciones que retornan Result
# Result[Empleado] significa: Ok[Empleado] | Err
Result = Ok[T] | Err