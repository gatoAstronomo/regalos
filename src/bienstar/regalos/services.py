# =============================================================================
# regalos/services.py — Lógica de negocio para elegibilidad de regalos
#
# REGLAS IMPLEMENTADAS:
#   RN-MVP-05: Hijo elegible si edad al 31-dic del año de regalo <= EDAD_MAX_REGALO
#   RN-MVP-06: Edad calculada dinámicamente, nunca almacenada
#   RN-MVP-11: Hijos de empleados inactivos no son elegibles (garantizado por vista)
#
# CONTEXTO DE EDAD:
#   Este módulo usa exclusivamente edad_al_31dic() — CONTEXTO ELEGIBILIDAD.
#   Ver core/fechas.py para la distinción con edad_hoy() — CONTEXTO DISPLAY.
# =============================================================================
from datetime import date
import sqlite3
from bienstar import config
from bienstar.core.fechas import calcular_edad, edad_al_31dic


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
        La edad del hijo al 31 de diciembre del año_regalo a las 23:59:59
        debe ser menor o igual a edad_max.

    Se usa dic-31 como fecha de corte porque el regalo es una prestación
    anual: si el hijo cumple la edad máxima en cualquier día del año
    (incluso el 31 de diciembre), es elegible ese año completo.

    Args:
        fecha_nac:  Fecha de nacimiento del hijo.
        año_regalo: Año calendario del proceso (ej. 2024).
        edad_max:   Límite inclusivo. Por defecto usa config.EDAD_MAX_REGALO.
    """
    if edad_max is None:
        edad_max = config.EDAD_MAX_REGALO

    # edad_al_31dic: CONTEXTO ELEGIBILIDAD — ver core/fechas.py
    return edad_al_31dic(fecha_nac, año_regalo) <= edad_max


# ---------------------------------------------------------------------------
# Consulta a base de datos
# ---------------------------------------------------------------------------
def obtener_hijos_elegibles(
    conn: sqlite3.Connection,
    año_regalo: int,
) -> list[sqlite3.Row]:
    """
    Retorna los hijos elegibles para el año_regalo desde v_hijos_con_edad.

    Criterio SQL (RN-MVP-05):
        Edad al 31-dic = año_regalo - año_nacimiento.
        Equivalente a calcular_edad(fecha_nac, date(año_regalo, 12, 31))
        porque en dic-31 todos los nacidos ese año ya cumplieron años.

    Nota: el filtro Python es_elegible_regalo_anual y este WHERE implementan
    la misma regla. El SQL filtra en origen para no traer filas innecesarias;
    es_elegible_regalo_anual se usa para validar filas individuales en memoria
    (tests unitarios, validaciones de capa de servicio).
    """
    return conn.execute(
        """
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
        """,
        (año_regalo, año_regalo, config.EDAD_MAX_REGALO),
    ).fetchall()