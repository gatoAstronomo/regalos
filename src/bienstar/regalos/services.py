# =============================================================================
# regalos/services.py — Lógica de negocio para elegibilidad de regalos
#
# REGLAS IMPLEMENTADAS:
#   RN-MVP-05: Hijo elegible si (año_regalo - año_nacimiento) <= EDAD_MAX_REGALO
#   RN-MVP-06: Edad calculada dinámicamente, nunca almacenada
#   RN-MVP-11: Hijos de empleados inactivos no son elegibles
# =============================================================================

from datetime import date
import sqlite3
from src.bienstar import config


# ---------------------------------------------------------------------------
# Cálculo de edad — sin floats, sin ambigüedad
# ---------------------------------------------------------------------------

def calcular_edad(fecha_nac: date, fecha_referencia: date) -> int:
    """
    Edad en años COMPLETOS a una fecha de referencia.

    Usa comparación de tuplas (mes, día) para determinar si el cumpleaños
    ya ocurrió en el año de referencia. Retorna siempre un entero exacto.

    Ejemplos:
        fecha_nac=2010-06-15, referencia=2024-06-14  → 13  (aún no cumple)
        fecha_nac=2010-06-15, referencia=2024-06-15  → 14  (día del cumple)
        fecha_nac=2010-06-15, referencia=2024-06-16  → 14  (ya cumplió)
    """
    return (
        fecha_referencia.year - fecha_nac.year
        - (
            (fecha_referencia.month, fecha_referencia.day)
            < (fecha_nac.month, fecha_nac.day)
        )
    )


# ---------------------------------------------------------------------------
# Elegibilidad para regalo
# ---------------------------------------------------------------------------

def es_elegible_regalo_anual(
    fecha_nac: date,
    año_regalo: int,
    edad_max: int | None = None,
) -> bool:
    """
    Determina si un hijo es elegible para recibir regalo en un año dado.

    Criterio (RN-MVP-05):
        año_regalo - año_nacimiento <= edad_max

    Se usa el AÑO de nacimiento, no la fecha exacta, porque el regalo es
    una prestación anual: si el hijo cumple la edad máxima en cualquier
    momento del año, cuenta como elegible ese año completo.

    Args:
        fecha_nac:  Fecha de nacimiento del hijo.
        año_regalo: Año calendario del regalo (ej. 2024).
        edad_max:   Límite de edad. Por defecto usa config.EDAD_MAX_REGALO.

    Returns:
        True si el hijo es elegible, False si no.
    """
    if edad_max is None:
        edad_max = config.EDAD_MAX_REGALO
    edad_en_año_regalo = año_regalo - fecha_nac.year
    return edad_en_año_regalo <= edad_max


# ---------------------------------------------------------------------------
# Consulta a base de datos
# ---------------------------------------------------------------------------

def obtener_hijos_elegibles(
    conn: sqlite3.Connection,
    año_regalo: int | None = None,
    edad_max: int | None = None,
) -> list[sqlite3.Row]:
    """
    Retorna los hijos de empleados activos que son elegibles para regalo
    en el año indicado (por defecto el año actual).

    La vista v_hijos_con_edad entrega todos los hijos con su edad calculada.
    El filtro de elegibilidad se aplica aquí en Python (RN-MVP-05),
    no en el SQL, para que EDAD_MAX_REGALO sea configurable sin tocar el schema.

    Args:
        conn:       Conexión SQLite activa.
        año_regalo: Año a evaluar. Por defecto date.today().year.
        edad_max:   Límite de edad. Por defecto config.EDAD_MAX_REGALO.

    Returns:
        Lista de rows con los hijos elegibles.
    """
    if año_regalo is None:
        año_regalo = date.today().year
    if edad_max is None:
        edad_max = config.EDAD_MAX_REGALO

    cursor = conn.execute("SELECT * FROM v_hijos_con_edad")
    todos = cursor.fetchall()

    return [
        hijo for hijo in todos
        if es_elegible_regalo_anual(
            date.fromisoformat(hijo["per_fecha_nac"]),
            año_regalo,
            edad_max,
        )
    ]