from __future__ import annotations

import sqlite3
from datetime import date

from bienstar.core.result import Err, ErrorCodigo, Ok, Result
from bienstar.db.connection import get_connection
from bienstar.empleados.models import (
    ActualizarEmpleadoInput,
    ActualizarHijoInput,
    EmpleadoActivoRead,
    HijoActivoRead,
    NuevoEmpleadoInput,
    NuevoHijoInput,
    PersonaBusquedaRead,
)

# ─────────────────────────────────────────────────────────────────────────────
# Consulta principal: listar empleados activos
# Fuente de datos de la tabla principal de la UI.
# ─────────────────────────────────────────────────────────────────────────────

def listar_empleados_activos(
    conn: sqlite3.Connection,
) -> list[EmpleadoActivoRead]:
    """
    Retorna todos los empleados activos ordenados por nombre.

    Usa la vista v_empleados_activos, que filtra emp_activo=1.
    Es la fuente de datos de la tabla principal de la interfaz gráfica.

    Retorna lista vacía si no hay empleados activos — nunca None ni excepción.
    Los errores de BD se propagan como sqlite3.Error (el caller decide cómo
    manejarlos — en UI se captura y muestra mensaje al usuario).

    Nota: no retorna Result[...] porque una lista vacía es un estado
    operativo válido y esperado, no un error. El patrón Result se reserva
    para operaciones de escritura o lecturas con ID específico (donde
    "no encontrado" es un error de negocio).
    """
    rows = conn.execute(
        """
        SELECT emp_id, per_id,
               per_rut, per_nombre, per_fecha_nac,
               per_sexo, per_salud,
               emp_tipo_contrato, emp_fecha_inicio
        FROM v_empleados_activos
        ORDER BY per_nombre
        """
    ).fetchall()
    return [EmpleadoActivoRead.desde_row(r) for r in rows]


# ─────────────────────────────────────────────────────────────────────────────
# Catálogo de salud
# ─────────────────────────────────────────────────────────────────────────────

def listar_saludes(conn: sqlite3.Connection) -> list[str]:
    """
    Retorna los nombres de todos los sistemas de salud registrados en catálogo,
    ordenados alfabéticamente. FONASA siempre primero por convención.
    """
    rows = conn.execute(
        """
        SELECT sal_nombre FROM catalogo_salud
        ORDER BY CASE WHEN sal_nombre = 'FONASA' THEN 0 ELSE 1 END, sal_nombre
        """
    ).fetchall()
    return [r["sal_nombre"] for r in rows]


def agregar_salud(
    nombre: str,
    conn: sqlite3.Connection,
) -> "Result[str]":
    """
    Agrega una nueva ISAPRE al catálogo.
    Retorna Ok(nombre_normalizado) si se inserta, Err si ya existe o hay error.
    """
    nombre = nombre.strip().upper()
    if not nombre:
        return Err(ErrorCodigo.CAMPO_REQUERIDO, "El nombre de la ISAPRE no puede estar vacío")
    try:
        conn.execute(
            "INSERT INTO catalogo_salud (sal_nombre) VALUES (?)", (nombre,)
        )
        conn.commit()
    except sqlite3.IntegrityError:
        return Err(
            ErrorCodigo.RUT_DUPLICADO,   # reutilizamos código de duplicado
            f"'{nombre}' ya existe en el catálogo de salud",
        )
    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")
    return Ok(nombre)


def _validar_salud_en_catalogo(
    salud: "str | None",
    conn: sqlite3.Connection,
) -> "Err | None":
    """
    Helper interno. Si salud es None, no hay nada que validar.
    Si tiene valor, verifica que exista en catalogo_salud.
    Retorna Err(VALOR_INVALIDO) si no está registrado, None si es válido.
    """
    if salud is None:
        return None
    existe = conn.execute(
        "SELECT 1 FROM catalogo_salud WHERE sal_nombre = ?", (salud,)
    ).fetchone()
    if existe is None:
        return Err(
            ErrorCodigo.VALOR_INVALIDO,
            f"'{salud}' no es un sistema de salud registrado. "
            "Agréguelo al catálogo primero.",
        )
    return None


def registrar_empleado(cmd: NuevoEmpleadoInput, conn: sqlite3.Connection) -> Result[EmpleadoActivoRead]:
    """
    UC-01: Persiste un empleado ya validado.
    Precondición: cmd fue construido con NuevoEmpleadoInput.crear()

    Maneja tres casos según el estado del RUT en el sistema:
      A) RUT nuevo → INSERT persona + INSERT empleado (flujo normal)
      B) RUT con empleado inactivo (dado de baja o ingresado por error)
         → UPDATE persona (datos corregidos) + reactivar empleado
         El emp_id original se conserva para mantener integridad con hijos/regalos.
      C) RUT con empleado activo → Err(RUT_DUPLICADO)
    """
    # Validar salud contra catálogo antes de tocar la BD
    if (err_salud := _validar_salud_en_catalogo(cmd.salud, conn)) is not None:
        return err_salud

    try:
        with conn:
            cur = conn.cursor()

            # ── Buscar si la persona ya existe en el sistema ──────────────
            per_row = cur.execute(
                "SELECT per_id FROM persona WHERE per_rut = ?",
                (cmd.rut,),
            ).fetchone()

            if per_row is None:
                # Caso A: persona nueva → flujo normal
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

            else:
                per_id = per_row["per_id"]

                emp_row = cur.execute(
                    "SELECT emp_id, emp_activo FROM empleado WHERE per_id = ?",
                    (per_id,),
                ).fetchone()

                if emp_row is None:
                    # Persona existe (carga familiar u otro) pero no es empleado:
                    # actualizar persona + crear vínculo empleado nuevo
                    cur.execute(
                        """
                        UPDATE persona
                        SET per_nombre=?, per_fecha_nac=?, per_sexo=?,
                            per_direccion=?, per_comuna=?, per_salud=?
                        WHERE per_id=?
                        """,
                        (cmd.nombre, cmd.fecha_nac, cmd.sexo,
                         cmd.direccion, cmd.comuna, cmd.salud, per_id),
                    )
                    cur.execute(
                        """
                        INSERT INTO empleado
                            (per_id, emp_tipo_contrato, emp_fecha_inicio)
                        VALUES (?, ?, ?)
                        """,
                        (per_id, cmd.tipo_contrato, cmd.fecha_inicio),
                    )
                    emp_id = cur.lastrowid

                elif emp_row["emp_activo"]:
                    # Caso C: empleado activo → duplicado real
                    return Err(
                        ErrorCodigo.RUT_DUPLICADO,
                        f"El RUT {cmd.rut} ya está registrado como empleado activo",
                    )

                else:
                    # Caso B: empleado inactivo → reactivar conservando emp_id
                    emp_id = emp_row["emp_id"]
                    cur.execute(
                        """
                        UPDATE persona
                        SET per_nombre=?, per_fecha_nac=?, per_sexo=?,
                            per_direccion=?, per_comuna=?, per_salud=?
                        WHERE per_id=?
                        """,
                        (cmd.nombre, cmd.fecha_nac, cmd.sexo,
                         cmd.direccion, cmd.comuna, cmd.salud, per_id),
                    )
                    cur.execute(
                        """
                        UPDATE empleado
                        SET emp_activo      = 1,
                            emp_fecha_baja  = NULL,
                            emp_tipo_contrato = ?,
                            emp_fecha_inicio  = ?
                        WHERE emp_id = ?
                        """,
                        (cmd.tipo_contrato, cmd.fecha_inicio, emp_id),
                    )

    except sqlite3.IntegrityError as e:
        return Err(ErrorCodigo.RESTRICCION_BD, f"Restricción de base de datos: {e}")

    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")

    return Ok(EmpleadoActivoRead(
        emp_id=emp_id,
        rut=cmd.rut, nombre=cmd.nombre,
        fecha_nac=date.fromisoformat(cmd.fecha_nac),
        sexo=cmd.sexo,
        tipo_contrato=cmd.tipo_contrato,
        fecha_inicio=date.fromisoformat(cmd.fecha_inicio),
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

    Maneja cuatro casos según el estado del RUT en el sistema:
      A) RUT nuevo           → INSERT persona + INSERT hijo (flujo normal)
      B) RUT con hijo archivado para este empleado
                             → UPDATE persona (datos corregidos) + reactivar hijo
      C) RUT con hijo activo para este empleado
                             → Err(RUT_DUPLICADO)
      D) RUT existe en otra relación (carga familiar, etc.) sin hijo aquí
                             → UPDATE persona + INSERT hijo nuevo

    El caso B resuelve el escenario de "archivé por error, quiero re-registrar
    con datos correctos": la operadora simplemente vuelve a usar el formulario
    normal y el sistema detecta automáticamente que puede reactivar.

    Precondición: cmd fue construido con NuevoHijoInput.crear().

    Retorna:
        Ok(None)                — registro o reactivación exitosa
        Err(RUT_DUPLICADO)      — hijo activo ya existe para este empleado (caso C)
        Err(RESTRICCION_BD)     — FK violation (emp_id inexistente, etc.)
        Err(ERROR_BD)           — error inesperado de SQLite
    """
    try:
        with conn:
            cur = conn.cursor()

            # ── Buscar si la persona ya existe en el sistema ──────────────
            per_row = cur.execute(
                "SELECT per_id FROM persona WHERE per_rut = ?",
                (cmd.rut,),
            ).fetchone()

            if per_row is None:
                # Caso A: persona nueva → flujo normal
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
            else:
                per_id = per_row["per_id"]

                # Verificar si ya existe un vínculo hijo para este per_id
                # (hijo.per_id es UNIQUE → una persona solo puede ser hijo de un empleado)
                hijo_row = cur.execute(
                    "SELECT hij_id, hij_activo, emp_id FROM hijo WHERE per_id = ?",
                    (per_id,),
                ).fetchone()

                if hijo_row is not None and hijo_row["emp_id"] != emp_id:
                    # Persona ya es hijo de otro empleado → no permitido
                    return Err(
                        ErrorCodigo.RUT_DUPLICADO,
                        f"El RUT {cmd.rut} ya está registrado como hijo "
                        f"de otro empleado",
                    )

                if hijo_row is not None and hijo_row["hij_activo"]:
                    # Caso C: hijo activo duplicado → error real
                    return Err(
                        ErrorCodigo.RUT_DUPLICADO,
                        f"El RUT {cmd.rut} ya está registrado como hijo activo "
                        f"de este empleado",
                    )

                # Actualizar datos de persona con los nuevos valores
                cur.execute(
                    """
                    UPDATE persona
                    SET per_nombre = ?, per_fecha_nac = ?, per_sexo = ?
                    WHERE per_id = ?
                    """,
                    (cmd.nombre, cmd.fecha_nac, cmd.sexo, per_id),
                )

                if hijo_row is not None:
                    # Caso B: hijo archivado → reactivar
                    cur.execute(
                        "UPDATE hijo SET hij_activo = 1 WHERE hij_id = ?",
                        (hijo_row["hij_id"],),
                    )
                else:
                    # Caso D: persona existe (carga familiar u otro vínculo)
                    #         pero sin hijo para este empleado → crear vínculo
                    cur.execute(
                        "INSERT INTO hijo (emp_id, per_id) VALUES (?, ?)",
                        (emp_id, per_id),
                    )

    except sqlite3.IntegrityError as e:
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


# ─────────────────────────────────────────────────────────────────────────────
# UC-04c: archivar_hijo
# ─────────────────────────────────────────────────────────────────────────────

def archivar_hijo(
    hij_id: int,
    conn:   sqlite3.Connection,
) -> Result[None]:
    """
    UC-04c: Soft delete de un hijo activo.

    Marca hij_activo=FALSE. El hijo deja de aparecer en v_hijos_con_edad
    y en UC-06, por lo que no genera elegibilidad para nuevos regalos.

    BLOQUEADO si el hijo tiene regalos entregados o firmados en cualquier año
    (reg_entregado=1 o reg_firma_recibida=1). Regalos planificados o comprados
    no bloquean el archivado porque aún son corregibles/eliminables.

    Retorna:
        Ok(None)               — archivado exitosamente
        Err(NO_ENCONTRADO)     — hij_id inexistente
        Err(VALOR_INVALIDO)    — hijo ya archivado, o tiene regalos entregados/firmados
        Err(ERROR_BD)          — error inesperado de SQLite
    """
    try:
        row = conn.execute(
            "SELECT hij_activo FROM hijo WHERE hij_id = ?", (hij_id,)
        ).fetchone()
    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")

    if row is None:
        return Err(ErrorCodigo.NO_ENCONTRADO,
                   f"Hijo con ID {hij_id} no encontrado")

    if not row["hij_activo"]:
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   f"El hijo {hij_id} ya está archivado")

    # Bloquear si tiene regalos consolidados (entregados o firmados)
    consolidados = conn.execute(
        """
        SELECT COUNT(*) FROM regalo
        WHERE hij_id = ? AND (reg_entregado = 1 OR reg_firma_recibida = 1)
        """,
        (hij_id,),
    ).fetchone()[0]

    if consolidados > 0:
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   f"No se puede archivar: el hijo {hij_id} tiene {consolidados} "
                   f"regalo(s) entregado(s) o firmado(s). "
                   f"Solo se pueden archivar hijos sin regalos consolidados.")

    try:
        with conn:
            conn.execute(
                "UPDATE hijo SET hij_activo = 0 WHERE hij_id = ?", (hij_id,)
            )
    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")

    return Ok(None)


# ─────────────────────────────────────────────────────────────────────────────
# UC-04b: reasignar_hijo
# ─────────────────────────────────────────────────────────────────────────────

def reasignar_hijo(
    hij_id:       int,
    nuevo_emp_id: int,
    conn:         sqlite3.Connection,
) -> Result[None]:
    """
    UC-04b: Mueve un hijo activo de su empleado actual a otro empleado.

    Casos de uso típicos:
      - Se asoció el hijo al empleado incorrecto
      - Ambos padres trabajan en el municipio y se quiere reasignar

    BLOQUEADO si el hijo tiene regalos entregados o firmados en cualquier año.
    Los regalos planificados o comprados se conservan bajo el nuevo empleado.

    Retorna:
        Ok(None)               — reasignado exitosamente
        Err(NO_ENCONTRADO)     — hij_id o nuevo_emp_id inexistente
        Err(VALOR_INVALIDO)    — hijo archivado, ya bajo ese empleado,
                                 o tiene regalos entregados/firmados
        Err(ERROR_BD)          — error inesperado de SQLite
    """
    try:
        row = conn.execute(
            "SELECT hij_activo, emp_id FROM hijo WHERE hij_id = ?", (hij_id,)
        ).fetchone()
    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")

    if row is None:
        return Err(ErrorCodigo.NO_ENCONTRADO,
                   f"Hijo con ID {hij_id} no encontrado")

    if not row["hij_activo"]:
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   f"No se puede reasignar un hijo archivado")

    if row["emp_id"] == nuevo_emp_id:
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   f"El hijo {hij_id} ya está asociado al empleado {nuevo_emp_id}")

    # Verificar que el nuevo empleado existe
    emp_existe = conn.execute(
        "SELECT emp_id FROM empleado WHERE emp_id = ?", (nuevo_emp_id,)
    ).fetchone()
    if emp_existe is None:
        return Err(ErrorCodigo.NO_ENCONTRADO,
                   f"Empleado con ID {nuevo_emp_id} no encontrado")

    # Bloquear si tiene regalos consolidados
    consolidados = conn.execute(
        """
        SELECT COUNT(*) FROM regalo
        WHERE hij_id = ? AND (reg_entregado = 1 OR reg_firma_recibida = 1)
        """,
        (hij_id,),
    ).fetchone()[0]

    if consolidados > 0:
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   f"No se puede reasignar: el hijo {hij_id} tiene {consolidados} "
                   f"regalo(s) entregado(s) o firmado(s).")

    try:
        with conn:
            conn.execute(
                "UPDATE hijo SET emp_id = ? WHERE hij_id = ?",
                (nuevo_emp_id, hij_id),
            )
    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")

    return Ok(None)


# ─────────────────────────────────────────────────────────────────────────────
# UC-04 extendido: corregir_rut
# ─────────────────────────────────────────────────────────────────────────────

def corregir_rut(
    per_id:   int,
    rut_nuevo: str,
    conn:     sqlite3.Connection,
) -> Result[None]:
    """
    UC-04: Corrige el RUT de una persona (error de digitación).

    El RUT solo puede corregirse si la persona no tiene regalos
    entregados ni firmados (directamente como hijo). Una vez que
    el proceso navideño avanza, el RUT queda bloqueado como
    comprobante histórico.

    El rut_nuevo ya debe estar normalizado (sin puntos ni guión).
    Usar core/rut.limpiar_rut() y core/rut.es_rut_valido() antes de llamar.

    Retorna:
        Ok(None)              — RUT corregido exitosamente
        Err(NO_ENCONTRADO)    — per_id inexistente
        Err(VALOR_INVALIDO)   — persona tiene regalos consolidados
        Err(RUT_DUPLICADO)    — el rut_nuevo ya existe en otra persona
        Err(ERROR_BD)         — error inesperado de SQLite
    """
    try:
        persona = conn.execute(
            "SELECT per_id FROM persona WHERE per_id = ?", (per_id,)
        ).fetchone()
    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")

    if persona is None:
        return Err(ErrorCodigo.NO_ENCONTRADO,
                   f"Persona con ID {per_id} no encontrada")

    # Bloquear si la persona es hijo con regalos consolidados
    consolidados = conn.execute(
        """
        SELECT COUNT(*) FROM hijo h
        JOIN regalo r ON h.hij_id = r.hij_id
        WHERE h.per_id = ? AND (r.reg_entregado = 1 OR r.reg_firma_recibida = 1)
        """,
        (per_id,),
    ).fetchone()[0]

    if consolidados > 0:
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   f"No se puede corregir el RUT: la persona tiene {consolidados} "
                   f"regalo(s) consolidado(s). El RUT es parte del registro histórico.")

    try:
        with conn:
            conn.execute(
                "UPDATE persona SET per_rut = ? WHERE per_id = ?",
                (rut_nuevo, per_id),
            )
    except sqlite3.IntegrityError as e:
        if "per_rut" in str(e):
            return Err(ErrorCodigo.RUT_DUPLICADO,
                       f"El RUT {rut_nuevo} ya está registrado en otra persona")
        return Err(ErrorCodigo.RESTRICCION_BD, f"Restricción de base de datos: {e}")
    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")

    return Ok(None)


# ─────────────────────────────────────────────────────────────────────────────
# UC-03: obtener_hijos_de_empleado
# ─────────────────────────────────────────────────────────────────────────────

def obtener_hijos_de_empleado(
    emp_id: int,
    conn:   sqlite3.Connection,
) -> Result[list[HijoActivoRead]]:
    """
    UC-03: Lista los hijos activos (hij_activo=1) de un empleado.

    La consulta se hace directamente en la tabla hijo — NO usa la vista
    v_hijos_con_edad, que filtra adicionalmente por emp_activo=1.
    Esto permite consultar hijos de empleados inactivos (histórico).

    La edad mostrada (HijoActivoRead.edad) es al día de hoy, NO al
    31-dic. UC-03 es informativa. La elegibilidad para regalos la
    determina UC-06 usando la lógica de edad_en_año_regalo.

    Retorna:
        Ok([])                 — empleado existe pero sin hijos activos
        Ok([HijoActivoRead,…]) — lista de hijos activos
        Err(NO_ENCONTRADO)     — emp_id no existe en la tabla empleado
        Err(ERROR_BD)          — error inesperado de SQLite
    """
    try:
        existe = conn.execute(
            "SELECT emp_id FROM empleado WHERE emp_id = ?", (emp_id,)
        ).fetchone()
    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")

    if existe is None:
        return Err(ErrorCodigo.NO_ENCONTRADO,
                   f"Empleado con ID {emp_id} no encontrado")

    try:
        rows = conn.execute(
            """
            SELECT h.hij_id, p.per_rut, p.per_nombre, p.per_fecha_nac, p.per_sexo
            FROM hijo h
            JOIN persona p ON h.per_id = p.per_id
            WHERE h.emp_id = ? AND h.hij_activo = 1
            ORDER BY p.per_nombre
            """,
            (emp_id,),
        ).fetchall()
    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")

    return Ok([HijoActivoRead.desde_row(r) for r in rows])


# ─────────────────────────────────────────────────────────────────────────────
# UC-04: actualizar_empleado
# ─────────────────────────────────────────────────────────────────────────────

def actualizar_empleado(
    cmd:    ActualizarEmpleadoInput,
    emp_id: int,
    conn:   sqlite3.Connection,
) -> Result[None]:
    """
    UC-04: Actualiza los datos de un empleado existente.

    Actualiza persona (nombre, fecha_nac, sexo, salud, direccion, comuna)
    y empleado (tipo_contrato, fecha_inicio) en una sola transacción atómica.

    El RUT NO se modifica aquí — usar corregir_rut() para eso.
    Permite actualizar empleados inactivos (corrección histórica).

    Retorna:
        Ok(None)            — actualización exitosa
        Err(NO_ENCONTRADO)  — emp_id no existe
        Err(VALOR_INVALIDO) — salud no está en catálogo
        Err(RESTRICCION_BD) — violación de constraint (ej: fecha futura por trigger)
        Err(ERROR_BD)       — error inesperado de SQLite
    """
    # Validar salud contra catálogo antes de tocar la BD
    if (err_salud := _validar_salud_en_catalogo(cmd.salud, conn)) is not None:
        return err_salud

    try:
        row = conn.execute(
            "SELECT per_id FROM empleado WHERE emp_id = ?", (emp_id,)
        ).fetchone()
    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")

    if row is None:
        return Err(ErrorCodigo.NO_ENCONTRADO,
                   f"Empleado con ID {emp_id} no encontrado")

    per_id: int = row["per_id"]

    try:
        with conn:
            conn.execute(
                """
                UPDATE persona SET
                    per_nombre    = ?,
                    per_fecha_nac = ?,
                    per_sexo      = ?,
                    per_salud     = ?,
                    per_direccion = ?,
                    per_comuna    = ?
                WHERE per_id = ?
                """,
                (cmd.nombre, cmd.fecha_nac, cmd.sexo,
                 cmd.salud, cmd.direccion, cmd.comuna,
                 per_id),
            )
            conn.execute(
                """
                UPDATE empleado SET
                    emp_tipo_contrato = ?,
                    emp_fecha_inicio  = ?
                WHERE emp_id = ?
                """,
                (cmd.tipo_contrato, cmd.fecha_inicio, emp_id),
            )
    except sqlite3.IntegrityError as e:
        return Err(ErrorCodigo.RESTRICCION_BD,
                   f"Restricción de base de datos: {e}")
    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")

    return Ok(None)


# ─────────────────────────────────────────────────────────────────────────────
# UC-04: actualizar_hijo
# ─────────────────────────────────────────────────────────────────────────────

def actualizar_hijo(
    cmd:    ActualizarHijoInput,
    hij_id: int,
    conn:   sqlite3.Connection,
) -> Result[None]:
    """
    UC-04: Actualiza los datos de un hijo existente.

    Solo actualiza persona (nombre, fecha_nac, sexo).
    El RUT NO se modifica aquí — usar corregir_rut() para eso.

    BLOQUEADO si el hijo está archivado (hij_activo=0). Editar datos de
    un registro archivado generaría inconsistencia histórica.

    Retorna:
        Ok(None)            — actualización exitosa
        Err(NO_ENCONTRADO)  — hij_id no existe
        Err(VALOR_INVALIDO) — hijo está archivado
        Err(RESTRICCION_BD) — violación de constraint (ej: fecha futura por trigger)
        Err(ERROR_BD)       — error inesperado de SQLite
    """
    try:
        row = conn.execute(
            "SELECT per_id, hij_activo FROM hijo WHERE hij_id = ?", (hij_id,)
        ).fetchone()
    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")

    if row is None:
        return Err(ErrorCodigo.NO_ENCONTRADO,
                   f"Hijo con ID {hij_id} no encontrado")

    if not row["hij_activo"]:
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   f"El hijo {hij_id} está archivado. "
                   f"No se pueden editar registros archivados.")

    per_id: int = row["per_id"]

    try:
        with conn:
            conn.execute(
                """
                UPDATE persona SET
                    per_nombre    = ?,
                    per_fecha_nac = ?,
                    per_sexo      = ?
                WHERE per_id = ?
                """,
                (cmd.nombre, cmd.fecha_nac, cmd.sexo, per_id),
            )
    except sqlite3.IntegrityError as e:
        return Err(ErrorCodigo.RESTRICCION_BD,
                   f"Restricción de base de datos: {e}")
    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")

    return Ok(None)


# ─────────────────────────────────────────────────────────────────────────────
# UC-19: buscar_persona
# ─────────────────────────────────────────────────────────────────────────────

def buscar_persona(
    termino: str,
    conn:    sqlite3.Connection,
) -> list[PersonaBusquedaRead]:
    """
    UC-19: Búsqueda global de personas (empleados e hijos) por RUT o nombre.

    Busca en ambos mundos — empleados y hijos — y devuelve una lista unificada
    de PersonaBusquedaRead. Incluye registros inactivos/archivados (búsqueda
    informativa, no un listado operativo).

    Normalización del término:
        - Se eliminan puntos y guiones (permite buscar '12.345.678-5')
        - La búsqueda de nombre es insensible a mayúsculas/minúsculas
        - Se usa LIKE con comodines en ambos extremos

    Término vacío o solo espacios → devuelve lista vacía (sin consulta a BD).
    Metacaracteres SQL (%, _, \\) se escapan para evitar inyección.

    Retorna:
        list[PersonaBusquedaRead] — resultados (puede ser vacío; nunca None)
    """
    termino_norm = termino.strip()
    if not termino_norm:
        return []

    # Normalizar RUT: quitar puntos y guión para buscar como se almacena
    rut_term = termino_norm.replace(".", "").replace("-", "")

    # Escapar metacaracteres LIKE para evitar SQL injection en el patrón
    def _escape_like(s: str) -> str:
        return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    patron_nombre = f"%{_escape_like(termino_norm.upper())}%"
    patron_rut    = f"%{_escape_like(rut_term)}%"

    sql_empleados = """
        SELECT
            p.per_rut,
            p.per_nombre,
            p.per_fecha_nac,
            p.per_sexo,
            'EMPLEADO'         AS tipo,
            e.emp_activo       AS activo,
            e.emp_tipo_contrato AS contexto
        FROM empleado e
        JOIN persona p ON e.per_id = p.per_id
        WHERE UPPER(p.per_nombre) LIKE ? ESCAPE '\\'
           OR p.per_rut           LIKE ? ESCAPE '\\'
    """

    sql_hijos = """
        SELECT
            p.per_rut,
            p.per_nombre,
            p.per_fecha_nac,
            p.per_sexo,
            'HIJO'             AS tipo,
            h.hij_activo       AS activo,
            ('Hijo de ' || ep.per_nombre) AS contexto
        FROM hijo h
        JOIN persona   p  ON h.per_id  = p.per_id
        JOIN empleado  e  ON h.emp_id  = e.emp_id
        JOIN persona   ep ON e.per_id  = ep.per_id
        WHERE UPPER(p.per_nombre) LIKE ? ESCAPE '\\'
           OR p.per_rut           LIKE ? ESCAPE '\\'
    """

    resultados: list[PersonaBusquedaRead] = []
    try:
        for row in conn.execute(sql_empleados, (patron_nombre, patron_rut)).fetchall():
            resultados.append(PersonaBusquedaRead(
                rut       = row["per_rut"],
                nombre    = row["per_nombre"],
                fecha_nac = date.fromisoformat(row["per_fecha_nac"]),
                sexo      = row["per_sexo"],
                tipo      = row["tipo"],
                activo    = bool(row["activo"]),
                contexto  = row["contexto"],
            ))
        for row in conn.execute(sql_hijos, (patron_nombre, patron_rut)).fetchall():
            resultados.append(PersonaBusquedaRead(
                rut       = row["per_rut"],
                nombre    = row["per_nombre"],
                fecha_nac = date.fromisoformat(row["per_fecha_nac"]),
                sexo      = row["per_sexo"],
                tipo      = row["tipo"],
                activo    = bool(row["activo"]),
                contexto  = row["contexto"],
            ))
    except sqlite3.Error:
        # Búsqueda informativa: en caso de error de BD devolver vacío,
        # no propagar excepción. La UI puede reintentar si necesita.
        return []

    return resultados
