from __future__ import annotations
from dataclasses import dataclass
from enum import Enum, auto
from typing import Generic, TypeAlias, TypeVar

T = TypeVar("T")


class ErrorCodigo(Enum):
    RUT_INVALIDO      = auto()   # RN-MVP-01
    RUT_DUPLICADO     = auto()   # RN-MVP-02
    CAMPO_REQUERIDO   = auto()
    LONGITUD_INVALIDA = auto()
    VALOR_INVALIDO    = auto()
    RESTRICCION_BD    = auto()
    ERROR_BD          = auto()
    ERROR_DESCONOCIDO = auto()


@dataclass(frozen=True)
class Ok(Generic[T]):
    """Resultado exitoso. Contiene el valor producido por la operación."""
    valor: T

    @property
    def ok(self) -> bool:
        return True

    def __bool__(self) -> bool:
        return True


@dataclass(frozen=True)
class Err:
    """Resultado fallido. mensaje está listo para mostrarse en la UI."""
    codigo:  ErrorCodigo
    mensaje: str

    @property
    def ok(self) -> bool:
        return False

    def __bool__(self) -> bool:
        return False


Result: TypeAlias = Ok[T] | Err