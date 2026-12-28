# =============================================================================
# reportes/services.py — Consultas para generación de reportes de planilla
#
# CONTEXTO DE EDAD (ver core/fechas.py):
#   edad_actual    → edad_hoy()      — años cumplidos hoy (CONTEXTO DISPLAY)
#   edad_al_fin_año → edad_al_31dic() — edad al 31-dic del año (CONTEXTO ELEGIBILIDAD)
# =============================================================================
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date

from bienstar import config
from bienstar.core.fechas import edad_al_31dic, edad_hoy


@dataclass(frozen=True)
class FilaHijoPlanilla:
    """
    Proyección para exportar a Excel (UC-14).
    Todos los campos son calculados — ninguno se almacena.

    edad_actual corresponde a la edad al día de hoy (contexto DISPLAY).
    Si es None, excel.py delega el cálculo a una fórmula DATEDIF en Excel.
    """
    nombre_socio:    str        # nombre del empleado (dueño de la prestación)
    nombre_hijo:     str
    fecha_nac:       date
    edad_actual:     int | None = None  # edad_hoy() — contexto DISPLAY
    edad_al_fin_año: int = 0   # edad_al_31dic() — edad al 31-dic del año proceso (ELEGIBILIDAD)
    sexo:            str = ""  # 'MASCULINO' | 'FEMENINO'
    elegible:        bool = False  # edad_al_fin_año <= EDAD_MAX_REGALO


def hijos_para_planilla(
    conn: sqlite3.Connection,
    año:  int,
) -> list[FilaHijoPlanilla]:
    """
    Retorna todos los hijos activos de empleados activos para el año dado,
    con la marca `elegible` calculada según RN-MVP-05.

    La planilla incluye también a los hijos no elegibles para que la
    encargada pueda revisar el universo completo; la columna Elegible
    indica quién cumple la regla (edad al 31-dic <= EDAD_MAX_REGALO).

    Fuente: v_hijos_con_edad (filtra hij_activo=1 y emp_activo=1).
    Ordenado: nombre del socio → nombre del hijo.
    """
    rows = conn.execute(
        """
        SELECT per_nombre, per_fecha_nac, per_sexo, nombre_empleado
        FROM   v_hijos_con_edad
        ORDER  BY nombre_empleado, per_nombre
        """
    ).fetchall()

    resultado = []
    for r in rows:
        fnac = date.fromisoformat(r["per_fecha_nac"])
        edad_fin = edad_al_31dic(fnac, año)
        resultado.append(FilaHijoPlanilla(
            nombre_socio    = r["nombre_empleado"],
            nombre_hijo     = r["per_nombre"],
            fecha_nac       = fnac,
            edad_actual     = edad_hoy(fnac),
            edad_al_fin_año = edad_fin,
            sexo            = r["per_sexo"],
            elegible        = edad_fin <= config.EDAD_MAX_REGALO,
        ))
    return resultado
