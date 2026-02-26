# empleados/service.py

from __future__ import annotations

import sqlite3
from datetime import date

from bienstar.core.result import Err, ErrorCodigo, Ok, Result
from bienstar.core.validaciones import es_rut_valido
from bienstar.db.connection import get_connection
from bienstar.empleados.models import (
    CONTRATOS_VALIDOS,
    SEXOS_VALIDOS,
    EmpleadoRegistrado,
    NuevoEmpleadoCmd,
)


# =============================================================================
# Validaciones de negocio — privadas, solo usadas por este módulo
# =============================================================================

def _validar_cmd(cmd: NuevoEmpleadoCmd) -> Err | None:
    """
    Valida el comando completo antes de tocar la BD.
    Retorna el primer Err encontrado, o None si todo es válido.
    La UI puede iterar todos los campos, pero para el flujo del service
    es suficiente con fallar en el primer error encontrado.
    """
    # ── Campos requeridos ────────────────────────────────────────────────────
    campos_requeridos = {
        "rut":           cmd.rut,
        "nombre":        cmd.nombre,
        "fecha_nac":     cmd.fecha_nac,
        "sexo":          cmd.sexo,
        "tipo_contrato": cmd.tipo_contrato,
        "fecha_inicio":  cmd.fecha_inicio,
    }
    for campo, valor in campos_requeridos.items():
        if not valor:
            return Err(ErrorCodigo.CAMPO_REQUERIDO, f"El campo '{campo}' es obligatorio")

    # ── Nombre ───────────────────────────────────────────────────────────────
    if len(cmd.nombre) > 100:
        return Err(ErrorCodigo.LONGITUD_INVALIDA,
                   "El nombre no puede superar 100 caracteres")

    # ── RUT (RN-MVP-01) ──────────────────────────────────────────────────────
    if not es_rut_valido(cmd.rut):
        return Err(ErrorCodigo.RUT_INVALIDO,
                   f"RUT inválido: {cmd.rut}")

    # ── Sexo ─────────────────────────────────────────────────────────────────
    if cmd.sexo not in SEXOS_VALIDOS:
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   f"Sexo inválido: '{cmd.sexo}'. Valores aceptados: {sorted(SEXOS_VALIDOS)}")

    # ── Tipo contrato ────────────────────────────────────────────────────────
    if cmd.tipo_contrato not in CONTRATOS_VALIDOS:
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   f"Tipo de contrato inválido: '{cmd.tipo_contrato}'")

    # ── Fechas parseables y fecha_nac no futura ──────────────────────────────
    try:
        fecha_nac = date.fromisoformat(cmd.fecha_nac)
    except ValueError:
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   f"Fecha de nacimiento inválida: '{cmd.fecha_nac}' (use YYYY-MM-DD)")

    if fecha_nac > date.today():
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   "La fecha de nacimiento no puede ser futura")

    try:
        date.fromisoformat(cmd.fecha_inicio)
    except ValueError:
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   f"Fecha de inicio inválida: '{cmd.fecha_inicio}' (use YYYY-MM-DD)")

    return None  # ← todo válido


# =============================================================================
# Casos de uso públicos
# =============================================================================

def registrar_empleado(cmd: NuevoEmpleadoCmd) -> Result[EmpleadoRegistrado]:
    """
    UC-01: Registra un nuevo empleado en el sistema.

    Flujo:
        1. Validar comando completo (sin BD)
        2. INSERT persona → obtener per_id
        3. INSERT empleado → obtener emp_id
        4. Retornar EmpleadoRegistrado

    Pasos 2 y 3 ocurren en una sola transacción atómica.
    Si cualquier INSERT falla, ambos se revierten.

    Retorna:
        Ok[EmpleadoRegistrado]  — empleado creado exitosamente
        Err(RUT_INVALIDO)       — dígito verificador incorrecto (RN-MVP-01)
        Err(RUT_DUPLICADO)      — RUT ya existe en el sistema (RN-MVP-02)
        Err(CAMPO_REQUERIDO)    — campo obligatorio vacío
        Err(VALOR_INVALIDO)     — valor fuera de dominio permitido
        Err(ERROR_BD)           — fallo inesperado de base de datos
    """
    # ── Fase 1: Validación (sin tocar la BD) ─────────────────────────────────
    if error := _validar_cmd(cmd):
        return error

    # ── Fase 2: Persistencia atómica ─────────────────────────────────────────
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
        # El UNIQUE de per_rut es la única IntegrityError esperada aquí.
        # Cualquier otra (FK, CHECK) se trata como restricción genérica.
        if "per_rut" in str(e):
            return Err(ErrorCodigo.RUT_DUPLICADO,
                       f"El RUT {cmd.rut} ya está registrado en el sistema")
        return Err(ErrorCodigo.RESTRICCION_BD,
                   f"Restricción de base de datos: {e}")

    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD,
                   f"Error de base de datos: {e}")

    # ── Fase 3: Resultado ─────────────────────────────────────────────────────
    return Ok(EmpleadoRegistrado(
        emp_id        = emp_id,
        per_id        = per_id,
        rut           = cmd.rut,
        nombre        = cmd.nombre,
        fecha_nac     = cmd.fecha_nac,
        sexo          = cmd.sexo,
        tipo_contrato = cmd.tipo_contrato,
        fecha_inicio  = cmd.fecha_inicio,
    ))
