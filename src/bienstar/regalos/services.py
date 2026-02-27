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
    año_regalo: int,
) -> list[sqlite3.Row]:
    """
    RN-MVP-05: elegible si cumple <= EDAD_MAX_REGALO años
    DURANTE el año del regalo (cualquier día del año cuenta).

    Criterio: el niño cumple X años en el año_regalo si:
        año_regalo - strftime('%Y', per_fecha_nac) <= EDAD_MAX_REGALO

    Esto es independiente del día — si cumple 14 en diciembre
    y el proceso es en octubre, igual es elegible ese año.
    """
    return conn.execute("""
        SELECT
            per_rut,
            per_nombre,
            per_fecha_nac,
            per_sexo,
            nombre_empleado,
            rut_empleado,
            (? - CAST(strftime('%Y', per_fecha_nac) AS INTEGER)) AS edad_en_año_regalo
        FROM v_hijos_con_edad
        WHERE (? - CAST(strftime('%Y', per_fecha_nac) AS INTEGER)) <= ?
    """, (año_regalo, año_regalo, config.EDAD_MAX_REGALO)).fetchall()