# =============================================================================
# regalos/services.py — Lógica de negocio para elegibilidad de regalos
#
# REGLAS IMPLEMENTADAS:
#   RN-MVP-05: Hijo elegible si edad al 31-dic del año de regalo <= EDAD_MAX_REGALO
#   RN-MVP-06: Edad calculada dinámicamente, nunca almacenada
#   RN-MVP-07: Un regalo por hijo por año (UNIQUE hij_id, reg_año)
#   RN-MVP-08: Descripción texto libre, sin validación de formato
#   RN-MVP-09: Monto puede ser NULL hasta que se complete la compra
#   RN-MVP-10: Firma recibida se registra explícitamente (comprobante legal)
#   RN-MVP-11: Hijos de empleados inactivos no son elegibles
#
# CONTEXTO DE EDAD:
#   Este módulo usa exclusivamente edad_al_31dic() — CONTEXTO ELEGIBILIDAD.
#   Ver core/fechas.py para la distinción con edad_hoy() — CONTEXTO DISPLAY.
# =============================================================================
from datetime import date
import sqlite3
from bienstar import config
from bienstar.core.fechas import calcular_edad, edad_al_31dic
from bienstar.core.result import Err, ErrorCodigo, Ok, Result
from bienstar.regalos.models import RegaloRead

# Rango de años permitido (sincronizado con CHECK constraint en schema)
_AÑO_MIN = 2020
_AÑO_MAX = 2100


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


# ---------------------------------------------------------------------------
# Helpers internos
# ---------------------------------------------------------------------------

def _obtener_regalo(
    conn: sqlite3.Connection, hij_id: int, año: int
) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM regalo WHERE hij_id = ? AND reg_año = ?",
        (hij_id, año),
    ).fetchone()


# ---------------------------------------------------------------------------
# UC-07: planificar_regalo
# ---------------------------------------------------------------------------

def planificar_regalo(
    hij_id: int,
    año:    int,
    conn:   sqlite3.Connection,
) -> Result[RegaloRead]:
    """
    UC-07: Crea el registro inicial de un regalo para un hijo elegible.

    Validaciones:
        - Año en rango 2020-2100 (sincronizado con CHECK BD)
        - Hijo existe (hij_id válido)
        - Empleado padre activo — RN-MVP-11
        - Hijo elegible por edad al 31-dic — RN-MVP-05

    Estado resultante (RF-MVP-05): Planificado
        monto=None, descripcion=None, entregado=False, firma_recibida=False

    Retorna:
        Ok(RegaloRead)         — regalo planificado correctamente
        Err(VALOR_INVALIDO)    — año fuera de rango, empleado inactivo, hijo no elegible
        Err(NO_ENCONTRADO)     — hij_id inexistente
        Err(RESTRICCION_BD)    — regalo ya existe para ese hijo y año (RN-MVP-07)
        Err(ERROR_BD)          — error inesperado de SQLite
    """
    # Validar rango de año (antes de tocar la BD)
    if año < _AÑO_MIN or año > _AÑO_MAX:
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   f"Año {año} fuera del rango permitido ({_AÑO_MIN}-{_AÑO_MAX})")

    # Obtener datos del hijo + empleado padre
    try:
        row = conn.execute(
            """
            SELECT h.hij_id, p.per_fecha_nac, e.emp_activo
            FROM hijo h
            JOIN persona  p ON h.per_id = p.per_id
            JOIN empleado e ON h.emp_id = e.emp_id
            WHERE h.hij_id = ?
              AND h.hij_activo = 1
            """,
            (hij_id,),
        ).fetchone()
    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")

    if row is None:
        return Err(ErrorCodigo.NO_ENCONTRADO,
                   f"Hijo con ID {hij_id} no encontrado")

    # RN-MVP-11: empleado archivado no genera elegibilidad nueva
    if not row["emp_activo"]:
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   "RN-MVP-11: el empleado está inactivo; "
                   "sus hijos no pueden generar nuevos beneficios")

    # RN-MVP-05: elegibilidad por edad al 31-dic del año de proceso
    fecha_nac = date.fromisoformat(row["per_fecha_nac"])
    if not es_elegible_regalo_anual(fecha_nac, año):
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   f"El hijo no es elegible para el año {año}: "
                   f"supera la edad máxima de {config.EDAD_MAX_REGALO} años al 31 de diciembre")

    # Insertar regalo con estado Planificado
    try:
        with conn:
            conn.execute(
                "INSERT INTO regalo (hij_id, reg_año) VALUES (?, ?)",
                (hij_id, año),
            )
    except sqlite3.IntegrityError as e:
        return Err(ErrorCodigo.RESTRICCION_BD,
                   f"RN-MVP-07: ya existe un regalo para hijo {hij_id} en el año {año}")
    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")

    return Ok(RegaloRead.desde_row(_obtener_regalo(conn, hij_id, año)))


# ---------------------------------------------------------------------------
# UC-08: registrar_compra
# ---------------------------------------------------------------------------

def registrar_compra(
    hij_id:       int,
    año:          int,
    *,
    descripcion:  str | None,
    monto:        int | None,
    fecha_compra: str | None,
    conn:         sqlite3.Connection,
) -> Result[RegaloRead]:
    """
    UC-08: Registra los datos de compra sobre un regalo planificado.

    La descripción es texto libre (RN-MVP-08); el monto puede ser NULL
    hasta que se confirme (RN-MVP-09); la fecha_compra no puede ser
    posterior a fecha_entrega si ya existe (RNF-MVP-03).

    Estado resultante (RF-MVP-05): Comprado

    Retorna:
        Ok(RegaloRead)       — compra registrada
        Err(VALOR_INVALIDO)  — monto negativo, o fecha de compra posterior a entrega
        Err(NO_ENCONTRADO)   — no existe regalo para ese hijo/año
        Err(ERROR_BD)        — error inesperado de SQLite
    """
    # Validar monto (RN-MVP-09)
    if monto is not None and monto < 0:
        return Err(ErrorCodigo.VALOR_INVALIDO,
                   f"El monto no puede ser negativo (recibido: {monto})")

    # Buscar regalo existente
    try:
        row = _obtener_regalo(conn, hij_id, año)
    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")

    if row is None:
        return Err(ErrorCodigo.NO_ENCONTRADO,
                   f"No existe regalo planificado para hijo {hij_id} en año {año}")

    # RNF-MVP-03: coherencia temporal — compra no puede ser posterior a entrega
    if fecha_compra and row["reg_fecha_entrega"]:
        if fecha_compra > row["reg_fecha_entrega"]:
            return Err(ErrorCodigo.VALOR_INVALIDO,
                       f"La fecha de compra ({fecha_compra}) no puede ser posterior "
                       f"a la fecha de entrega ya registrada ({row['reg_fecha_entrega']})")

    try:
        with conn:
            conn.execute(
                """
                UPDATE regalo
                SET reg_descripcion = ?, reg_monto = ?, reg_fecha_compra = ?
                WHERE hij_id = ? AND reg_año = ?
                """,
                (descripcion, monto, fecha_compra, hij_id, año),
            )
    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")

    return Ok(RegaloRead.desde_row(_obtener_regalo(conn, hij_id, año)))


# ---------------------------------------------------------------------------
# UC-09: registrar_entrega
# ---------------------------------------------------------------------------

def registrar_entrega(
    hij_id:         int,
    año:            int,
    *,
    fecha_entrega:  str,
    firma_recibida: bool,
    conn:           sqlite3.Connection,
) -> Result[RegaloRead]:
    """
    UC-09: Registra la entrega del regalo y la firma de recepción.

    La fecha_entrega no puede ser anterior a fecha_compra si ya existe
    (RNF-MVP-03). La firma_recibida se registra explícitamente como
    comprobante legal del beneficio (RN-MVP-10).

    Este método es idempotente: puede llamarse nuevamente para actualizar
    la firma (ej. registrar entrega sin firma y luego confirmarla).

    Estado resultante (RF-MVP-05): Entregado o Firmado

    Retorna:
        Ok(RegaloRead)       — entrega registrada
        Err(VALOR_INVALIDO)  — fecha_entrega anterior a fecha_compra
        Err(NO_ENCONTRADO)   — no existe regalo para ese hijo/año
        Err(ERROR_BD)        — error inesperado de SQLite
    """
    # Buscar regalo existente
    try:
        row = _obtener_regalo(conn, hij_id, año)
    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")

    if row is None:
        return Err(ErrorCodigo.NO_ENCONTRADO,
                   f"No existe regalo planificado para hijo {hij_id} en año {año}")

    # RNF-MVP-03: coherencia temporal — entrega no puede ser anterior a compra
    if row["reg_fecha_compra"] and fecha_entrega:
        if fecha_entrega < row["reg_fecha_compra"]:
            return Err(ErrorCodigo.VALOR_INVALIDO,
                       f"La fecha de entrega ({fecha_entrega}) no puede ser anterior "
                       f"a la fecha de compra ({row['reg_fecha_compra']})")

    try:
        with conn:
            conn.execute(
                """
                UPDATE regalo
                SET reg_entregado = 1,
                    reg_fecha_entrega = ?,
                    reg_firma_recibida = ?
                WHERE hij_id = ? AND reg_año = ?
                """,
                (fecha_entrega, int(firma_recibida), hij_id, año),
            )
    except sqlite3.Error as e:
        return Err(ErrorCodigo.ERROR_BD, f"Error de base de datos: {e}")

    return Ok(RegaloRead.desde_row(_obtener_regalo(conn, hij_id, año)))


# ---------------------------------------------------------------------------
# UC-06 / UC-10: vista combinada hijos elegibles + estado regalo
# ---------------------------------------------------------------------------

def obtener_vista_regalos_año(
    conn: sqlite3.Connection,
    año:  int,
) -> list[sqlite3.Row]:
    """
    Retorna todos los hijos elegibles para *año* con los datos de su regalo,
    si existe. Si el hijo no tiene regalo planificado, los campos reg_* son NULL.

    Campos por fila:
        hij_id, per_rut, per_nombre, per_fecha_nac, per_sexo,
        nombre_empleado, rut_empleado, edad_en_año_regalo,
        reg_año, reg_descripcion, reg_monto, reg_fecha_compra,
        reg_entregado, reg_fecha_entrega, reg_firma_recibida

    Ordenada por nombre_empleado, per_nombre.
    """
    return conn.execute(
        """
        SELECT
            v.hij_id,
            v.per_rut,
            v.per_nombre,
            v.per_fecha_nac,
            v.per_sexo,
            v.nombre_empleado,
            v.rut_empleado,
            (? - CAST(strftime('%Y', v.per_fecha_nac) AS INTEGER)) AS edad_en_año_regalo,
            r.reg_año,
            r.reg_descripcion,
            r.reg_monto,
            r.reg_fecha_compra,
            r.reg_entregado,
            r.reg_fecha_entrega,
            r.reg_firma_recibida
        FROM v_hijos_con_edad v
        LEFT JOIN regalo r ON v.hij_id = r.hij_id AND r.reg_año = ?
        WHERE (? - CAST(strftime('%Y', v.per_fecha_nac) AS INTEGER)) <= ?
        ORDER BY v.nombre_empleado, v.per_nombre
        """,
        (año, año, año, config.EDAD_MAX_REGALO),
    ).fetchall()
