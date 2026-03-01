# =============================================================================
# core/fechas.py — Utilidades de cálculo de fechas y edad
#
# CONTRATO DE SEMÁNTICA DE EDAD
# ─────────────────────────────────────────────────────────────────────────────
# En este sistema existen DOS contextos válidos y distintos para calcular edad,
# que NO son intercambiables:
#
#   1. EDAD DE PRESENTACIÓN (contexto display):
#      Fecha de referencia = date.today()
#      Usada en: EmpleadoActivoRead.edad, CargaVigenteRead.edad_carga
#      Semántica: "cuántos años tiene esta persona ahora mismo"
#      Función:   edad_hoy(fecha_nac)
#
#   2. EDAD DE ELEGIBILIDAD PARA REGALO (contexto proceso navideño):
#      Fecha de referencia = date(año_proceso, 12, 31)
#      Usada en: HijoElegibleRead.edad_en_año_regalo, es_elegible_regalo_anual
#      Semántica: "cuántos años cumplirá el hijo en el año del proceso"
#      Regla RN-MVP-05: hijo elegible si edad al 31-dic <= EDAD_MAX_REGALO
#      Función:   edad_al_31dic(fecha_nac, año)
#
# NUNCA usar edad_hoy() para evaluar elegibilidad de regalo.
# NUNCA usar edad_al_31dic() para mostrar en pantalla la edad actual.
# ─────────────────────────────────────────────────────────────────────────────
from datetime import date


def calcular_edad(fecha_nac: date, fecha_referencia: date) -> int:
    """
    Edad en años completos a una fecha de referencia dada.

    Primitiva compartida por edad_hoy() y edad_al_31dic().
    Usar las funciones nombradas en lugar de esta directamente
    para que el contexto semántico quede explícito en el código.

    Ejemplos:
        calcular_edad(date(2010, 6, 15), date(2024, 6, 14)) → 13  (aún no cumple)
        calcular_edad(date(2010, 6, 15), date(2024, 6, 15)) → 14  (día del cumple)
        calcular_edad(date(2010, 6, 15), date(2024, 6, 16)) → 14  (ya cumplió)
    """
    return (
        fecha_referencia.year - fecha_nac.year
        - (
            (fecha_referencia.month, fecha_referencia.day)
            < (fecha_nac.month, fecha_nac.day)
        )
    )


def edad_hoy(fecha_nac: date) -> int:
    """
    CONTEXTO DISPLAY: años cumplidos al día de hoy.

    Usar para mostrar la edad de empleados, cargas familiares y cualquier
    persona en pantalla o en exportaciones.

    RN-MVP-06: la edad se calcula dinámicamente, nunca se almacena.
    """
    return calcular_edad(fecha_nac, date.today())


def edad_al_31dic(fecha_nac: date, año: int) -> int:
    """
    CONTEXTO ELEGIBILIDAD: años que cumple el hijo al 31 de diciembre del año.

    Usar exclusivamente para evaluar elegibilidad de regalos (RN-MVP-05).
    La fecha de corte dic-31 es intencional: el proceso navideño es una
    prestación anual, por lo que un hijo que cumple la edad máxima en
    cualquier momento del año (incluso el 31 de diciembre) es elegible.

    Equivalente exacto de calcular_edad(fecha_nac, date(año, 12, 31)).
    """
    return calcular_edad(fecha_nac, date(año, 12, 31))
