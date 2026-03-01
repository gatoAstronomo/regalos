from __future__ import annotations

import sqlite3

from bienstar.core.result import Err, ErrorCodigo, Ok, Result
from bienstar.db.connection import get_connection
from bienstar.empleados.models import (
    EmpleadoActivoRead,
    NuevoEmpleadoInput,
)

def registrar_empleado(cmd: NuevoEmpleadoInput, conn: sqlite3.Connection) -> Result[EmpleadoActivoRead]:
    """
    UC-01: Persiste un empleado ya validado.
    Precondición: cmd fue construido con NuevoEmpleadoInput.crear()
    Si este método recibe un NuevoEmpleadoInput, los datos son válidos. Siempre.
    """
    try:
        with conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO persona
                    (per_rut, per_nombre, per_fecha_nac, per_sexo,
                     per_direccion, per_comuna, per_salud)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (cmd.rut, cmd.nombre, cmd.fecha_nac, cmd.sexo,
                 cmd.direccion, cmd.comuna, cmd.salud),
            )
            per_id: int = cur.lastrowid

            cur.execute(
                """
                INSERT INTO empleado
                    (per_id, emp_tipo_contrato, emp_fecha_inicio)
                VALUES (?, ?, ?)
                """,
                (per_id, cmd.tipo_contrato, cmd.fecha_inicio),
            )
            emp_id: int = cur.lastrowid

    except sqlite3.IntegrityError as e:
        if "per_rut" in str(e):
            return Err(ErrorCodigo.RUT_DUPLICADO,
                       f"El RUT {cmd.rut} ya está registrado en el sistema")
        return Err(ErrorCodigo.RESTRICCION_BD, f"Restricción de base de datos: {e}")

    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")

    return Ok(EmpleadoActivoRead(
        rut=cmd.rut, nombre=cmd.nombre,
        fecha_nac=cmd.fecha_nac, sexo=cmd.sexo,
        tipo_contrato=cmd.tipo_contrato, fecha_inicio=cmd.fecha_inicio,
        salud=cmd.salud,
    ))