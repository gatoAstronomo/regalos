# =============================================================================
# core/validaciones.py — Validaciones de dominio reutilizables
#
# FUENTE ÚNICA DE VERDAD para lógica de validación.
# Importada por:
#   - db/connection.py      → es_rut_valido_sqlite() como UDF SQLite
#   - empleados/services.py → es_rut_valido() antes del INSERT
#
# NUNCA duplicar esta lógica en otro módulo.
#
# DISEÑO:
#   - _calcular_dv()         → función interna pura, puede lanzar ValueError
#                              porque sus precondiciones son responsabilidad
#                              del llamador interno (no del usuario final).
#   - es_rut_valido()        → API pública, retorna bool, NUNCA lanza.
#   - es_rut_valido_sqlite() → wrapper int para UDF SQLite.
# =============================================================================

from __future__ import annotations

# ---------------------------------------------------------------------------
# Normalización — paso 1 del procedimiento
# ---------------------------------------------------------------------------

def limpiar_rut(rut: str | int) -> str:
    """
    Normaliza cualquier representación de RUT al formato interno limpio.

    Procedimiento:
        str(rut) -> strip -> upper -> eliminar '.', '-', ' '

    Acepta:
        "12.345.678-9"  -> "123456789"
        "12345678-K"    -> "12345678K"
        "5.765.437-k"   -> "5765437K"    (k -> K)
        12345678        -> "12345678"    (int, sin DV)

    Retorna siempre str en mayusculas sin puntos, guion ni espacios.
    No valida nada - solo normaliza.
    """
    return (
        str(rut)
        .strip()
        .upper()
        .replace(".", "")
        .replace("-", "")
        .replace(" ", "")
    )


# ---------------------------------------------------------------------------
# Calculo de DV — paso 4 del procedimiento (funcion interna)
# ---------------------------------------------------------------------------

def _calcular_dv(cuerpo: str | int) -> str:
    """
    Calcula el digito verificador para el cuerpo numerico de un RUT.

    Precondiciones (responsabilidad del llamador):
        - cuerpo debe ser numerico
        - cuerpo debe tener entre 7 y 8 digitos

    Puede lanzar ValueError si las precondiciones no se cumplen.
    Esta excepcion NO es un error de negocio - es un error de programacion
    (llamador paso datos sin validar previamente).

    Retorna: "0"-"9" o "K"
    """
    cuerpo = str(cuerpo)

    if not cuerpo.isdigit():
        raise ValueError(
            f"Precondicion violada: cuerpo debe ser numerico, recibido '{cuerpo}'"
        )
    if len(cuerpo) not in (7, 8):
        raise ValueError(
            f"Precondicion violada: cuerpo debe tener 7 u 8 digitos, "
            f"recibido {len(cuerpo)} en '{cuerpo}'"
        )

    factors = [2, 3, 4, 5, 6, 7]
    total = sum(
        int(d) * factors[i % len(factors)]
        for i, d in enumerate(reversed(cuerpo))
    )
    remainder = 11 - (total % 11)

    if remainder == 11:
        return "0"
    if remainder == 10:
        return "K"
    return str(remainder)


# ---------------------------------------------------------------------------
# Validacion publica — API para la capa de servicio
# ---------------------------------------------------------------------------

def es_rut_valido(rut: str | int) -> bool:
    """
    Valida si un RUT chileno.

    Args:
        rut: RUT en cualquier formato. str o int.

    Returns:
        True            -> RUT valido, valor es el rut normalizado
        False           -> RUT invalido
    """
    rut_limpio = limpiar_rut(rut)

    if len(rut_limpio) not in (8, 9):
        return False

    cuerpo = rut_limpio[:-1]
    dv     = rut_limpio[-1]

    if not cuerpo.isdigit():
        return False

    dv_esperado = _calcular_dv(cuerpo)
    if dv != dv_esperado:
        return False

    return True

# ---------------------------------------------------------------------------
# Wrapper para UDF SQLite — solo para db/connection.py
# ---------------------------------------------------------------------------

def es_rut_valido_sqlite(rut: str | int) -> int:
    """
    Wrapper para uso como UDF en SQLite.
    SQLite no maneja bool — retorna 1 (valido) o 0 (invalido).

    Registrar en connection.py:
        conn.create_function("es_rut_valido", 1, es_rut_valido_sqlite)

    NO usar esta funcion en la capa de servicio — usar es_rut_valido().
    """
    return 1 if es_rut_valido(rut) else 0