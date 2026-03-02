from __future__ import annotations
from dataclasses import dataclass
from enum import Enum, auto
import sqlite3
from typing import Callable, Generic, TypeAlias, TypeVar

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
    NO_ENCONTRADO     = auto()   # búsqueda por ID/RUT sin resultado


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
    """
    Resultado fallido.

    Atributos:
        codigo  — código de error para lógica condicional en código
        mensaje — texto listo para mostrar a la operadora (en español)
        campo   — nombre del campo que causó el error, p.ej. 'rut', 'nombre'.
                  Permite a la UI resaltar el widget exacto sin parsear `mensaje`.
                  None → error general no asociado a un campo específico.

    Dos capas de uso:
        Capa 1 (UI, tiempo real): el widget llama validar_<campo>() al perder
            el foco → recibe Err con campo establecido → resalta ese input.
        Capa 2 (submit/service): .crear() valida todo y retorna el primer error
            → la UI usa .campo para saber dónde colocar el foco de error.
    """
    codigo:  ErrorCodigo
    mensaje: str
    campo:   str | None = None   # nombre del campo en el formulario, para la UI

    @property
    def ok(self) -> bool:
        return False

    def __bool__(self) -> bool:
        return False


Result: TypeAlias = Ok[T] | Err

def buscar_uno(
    conn:        sqlite3.Connection,
    sql:         str,
    params:      tuple,
    constructor: Callable[[sqlite3.Row], T],
    mensaje_no_encontrado: str,
) -> Result[T]:
    """
    Ejecuta una consulta que debe retornar exactamente una fila.
    Retorna Ok(T) si la encuentra, Err(NO_ENCONTRADO) si no existe,
    Err(ERROR_BD) ante cualquier excepción de SQLite.

    Uso típico:
        resultado = buscar_uno(
            conn, "SELECT ... FROM v_empleados_activos WHERE per_rut = ?",
            (rut,), EmpleadoActivo.desde_row, f"Empleado {rut} no encontrado"
        )
    """
    try:
        row = conn.execute(sql, params).fetchone()
        if row is None:
            return Err(ErrorCodigo.NO_ENCONTRADO, mensaje_no_encontrado)
        return Ok(constructor(row))
    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error al consultar: {e}")


def listar_todos(
    conn:        sqlite3.Connection,
    sql:         str,
    params:      tuple,
    constructor: Callable[[sqlite3.Row], T],
) -> list[T]:
    """
    Ejecuta una consulta que retorna N filas.
    Retorna lista (puede ser vacía). NO usa Result — lista vacía es válida.
    Propaga sqlite3.Error hacia arriba: quien llama decide cómo manejarlo.

    Uso típico:
        empleados = listar_todos(conn, "SELECT * FROM v_empleados_activos",
                                 (), EmpleadoActivo.desde_row)
    """
    rows = conn.execute(sql, params).fetchall()
    return [constructor(row) for row in rows]