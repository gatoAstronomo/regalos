from __future__ import annotations

import sqlite3

from src.bienstar.core.result import Err, ErrorCodigo, Ok, Result
from src.bienstar.db.connection import get_connection
from src.bienstar.empleados.models import (
    EmpleadoRegistrado,
    NuevoEmpleadoCmd,
)

def registrar_empleado(cmd: NuevoEmpleadoCmd) -> Result[EmpleadoRegistrado]:
    """
    UC-01: Persiste un empleado ya validado.
    Precondición: cmd fue construido con NuevoEmpleadoCmd.crear()
    Si este método recibe un NuevoEmpleadoCmd, los datos son válidos. Siempre.
    """
    try:
        with get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO persona
                    (per_rut, per_nombre, per_fecha_nac, per_sexo,
                     per_direccion, per_comuna)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (cmd.rut, cmd.nombre, cmd.fecha_nac, cmd.sexo,
                 cmd.direccion, cmd.comuna),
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

    return Ok(EmpleadoRegistrado(
        emp_id=emp_id, per_id=per_id,
        rut=cmd.rut, nombre=cmd.nombre,
        fecha_nac=cmd.fecha_nac, sexo=cmd.sexo,
        tipo_contrato=cmd.tipo_contrato, fecha_inicio=cmd.fecha_inicio,
    ))