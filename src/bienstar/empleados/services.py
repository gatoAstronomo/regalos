from __future__ import annotations

import sqlite3
from datetime import date

from bienstar.core.result import Err, ErrorCodigo, Ok, Result
from bienstar.db.connection import get_connection
from bienstar.empleados.models import (
    EmpleadoActivoRead,
    NuevoEmpleadoInput,
    NuevoHijoInput,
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


# ─────────────────────────────────────────────────────────────────────────────
# UC-02: registrar_hijo
# ─────────────────────────────────────────────────────────────────────────────

def registrar_hijo(
    cmd:    NuevoHijoInput,
    emp_id: int,
    conn:   sqlite3.Connection,
) -> Result[None]:
    """
    UC-02: Registra un hijo y lo asocia a un empleado.

    Inserta en persona y en hijo dentro de una sola transacción atómica.
    Si cualquiera de las dos inserciones falla, se hace rollback completo
    para evitar personas huérfanas en la BD (RNF-MVP-03).

    Precondición: cmd fue construido con NuevoHijoInput.crear().

    Retorna:
        Ok(None)                — registro exitoso
        Err(RUT_DUPLICADO)      — el RUT ya existe en la tabla persona
        Err(RESTRICCION_BD)     — FK violations (emp_id inexistente, per_id duplicado)
        Err(ERROR_BD)           — error inesperado de SQLite
    """
    try:
        with conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO persona (per_rut, per_nombre, per_fecha_nac, per_sexo)
                VALUES (?, ?, ?, ?)
                """,
                (cmd.rut, cmd.nombre, cmd.fecha_nac, cmd.sexo),
            )
            per_id: int = cur.lastrowid

            cur.execute(
                "INSERT INTO hijo (emp_id, per_id) VALUES (?, ?)",
                (emp_id, per_id),
            )

    except sqlite3.IntegrityError as e:
        if "per_rut" in str(e):
            return Err(ErrorCodigo.RUT_DUPLICADO,
                       f"El RUT {cmd.rut} ya está registrado en el sistema")
        return Err(ErrorCodigo.RESTRICCION_BD,
                   f"Restricción de base de datos: {e}")

    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")

    return Ok(None)


# ─────────────────────────────────────────────────────────────────────────────
# UC-05: dar_de_baja_empleado
# ─────────────────────────────────────────────────────────────────────────────

def dar_de_baja_empleado(
    emp_id:     int,
    fecha_baja: str,
    conn:       sqlite3.Connection,
) -> Result[None]:
    """
    UC-05: Soft delete de un empleado activo.

    Marca emp_activo=FALSE y registra emp_fecha_baja. Nunca elimina la fila
    de persona ni de empleado (RN-MVP-12).

    Tras la baja, los hijos de este empleado dejan de aparecer en
    v_hijos_con_edad (RN-MVP-11), ya que esa vista filtra e.emp_activo=1.

    Retorna:
        Ok(None)                — baja registrada correctamente
        Err(NO_ENCONTRADO)      — emp_id no existe en la BD
        Err(VALOR_INVALIDO)     — empleado ya inactivo, o fecha_baja < fecha_inicio
        Err(ERROR_BD)           — error inesperado de SQLite
    """
    try:
        row = conn.execute(
            "SELECT emp_activo, emp_fecha_inicio FROM empleado WHERE emp_id = ?",
            (emp_id,),
        ).fetchone()
    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")

    if row is None:
        return Err(ErrorCodigo.NO_ENCONTRADO,
                   f"Empleado con ID {emp_id} no encontrado")

    if not row["emp_activo"]:
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   f"El empleado {emp_id} ya está dado de baja")

    # Validar formato y coherencia de fecha_baja
    try:
        fecha_baja_date = date.fromisoformat(fecha_baja.strip())
    except ValueError:
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   f"Fecha de baja inválida: '{fecha_baja}' (use YYYY-MM-DD)")

    fecha_inicio_date = date.fromisoformat(row["emp_fecha_inicio"])
    if fecha_baja_date < fecha_inicio_date:
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   f"La fecha de baja ({fecha_baja}) no puede ser anterior "
                   f"a la fecha de inicio ({row['emp_fecha_inicio']})")

    try:
        with conn:
            conn.execute(
                """
                UPDATE empleado
                SET emp_activo = 0, emp_fecha_baja = ?
                WHERE emp_id = ?
                """,
                (fecha_baja, emp_id),
            )
    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")

    return Ok(None)
