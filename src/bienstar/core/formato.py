# core/formato.py — Funciones de presentación para la interfaz gráfica
#
# Convierte valores internos (ISO, enteros, MAYÚSCULAS) a texto legible
# para la encargada. NUNCA se usan para lógica de negocio ni almacenamiento.
#
# Regla de oro:
#   BD ↔ servicios: fechas ISO (YYYY-MM-DD), montos int, strings MAYÚSCULAS
#   BD → UI:        fecha_display / monto_display / contrato_display
#   UI → BD:        fecha_a_iso (único punto de conversión inversa)
from __future__ import annotations
from datetime import date


# ─────────────────────────────────────────────────────────────────────────────
# Fechas
# ─────────────────────────────────────────────────────────────────────────────

def fecha_display(d: date) -> str:
    """
    date → "20/03/1975"  (formato chileno DD/MM/AAAA).
    Uso: columnas de tabla, labels de detalle, placeholders.
    """
    return d.strftime("%d/%m/%Y")


def fecha_desde_iso(iso: str) -> str:
    """
    "1975-03-20" → "20/03/1975"
    Convierte string ISO que viene de la BD al formato de display.
    Levanta ValueError si iso no es ISO válido — el caller debe manejar.
    """
    return fecha_display(date.fromisoformat(iso))


def fecha_a_iso(display: str) -> str:
    """
    "20/03/1975" → "1975-03-20"
    Única función que convierte de display (UI) a ISO (BD/servicios).
    Levanta ValueError si display no tiene formato DD/MM/AAAA.

    Uso: en diálogos, al leer el texto del input antes de llamar a .crear().
    """
    d = date(
        day=int(display[0:2]),
        month=int(display[3:5]),
        year=int(display[6:10]),
    )
    return d.isoformat()


def fecha_a_iso_o_none(display: str) -> str | None:
    """
    Igual que fecha_a_iso pero retorna None si display está vacío.
    Útil para campos opcionales de fecha.
    """
    if not display.strip():
        return None
    return fecha_a_iso(display)


# ─────────────────────────────────────────────────────────────────────────────
# Edad
# ─────────────────────────────────────────────────────────────────────────────

def edad_display(d: date) -> str:
    """
    date → "50 años"  (calculado al día de hoy).
    Solo para display — RN-MVP-06 prohíbe almacenar la edad.
    """
    from bienstar.core.fechas import edad_hoy
    return f"{edad_hoy(d)} años"


# ─────────────────────────────────────────────────────────────────────────────
# Sexo
# ─────────────────────────────────────────────────────────────────────────────

_SEXO_DISPLAY: dict[str, str] = {
    "MASCULINO": "Masculino",
    "FEMENINO":  "Femenino",
}

_SEXO_COMPACTO: dict[str, str] = {
    "MASCULINO": "M",
    "FEMENINO":  "F",
}


def sexo_display(sexo: str) -> str:
    """
    "MASCULINO" → "Masculino"  /  "FEMENINO" → "Femenino"
    Para labels en panel de detalle y formularios.
    """
    return _SEXO_DISPLAY.get(sexo.upper(), sexo)


def sexo_compacto(sexo: str) -> str:
    """
    "MASCULINO" → "M"  /  "FEMENINO" → "F"
    Para columnas compactas en tablas.
    """
    return _SEXO_COMPACTO.get(sexo.upper(), sexo)


# ─────────────────────────────────────────────────────────────────────────────
# Tipo de contrato
# ─────────────────────────────────────────────────────────────────────────────

_CONTRATO_DISPLAY: dict[str, str] = {
    "PLANTA":       "Planta",
    "CONTRATA":     "Contrata",
    "EDUCACION":    "Educación",
    "CEMENTERIO":   "Cementerio",
    "JUBILADO":     "Jubilado",
    "PSICOTECNICO": "Psicotécnico",
}

# Lista ordenada para poblar QComboBox — orden refleja frecuencia de uso
CONTRATOS_ORDENADOS: list[str] = [
    "PLANTA", "CONTRATA", "EDUCACION",
    "CEMENTERIO", "JUBILADO", "PSICOTECNICO",
]


def contrato_display(contrato: str) -> str:
    """
    "EDUCACION" → "Educación"
    Para panel de detalle, columna de tabla y ComboBox items.
    """
    return _CONTRATO_DISPLAY.get(contrato.upper(), contrato)


def contrato_desde_display(display: str) -> str:
    """
    "Educación" → "EDUCACION"
    Inverso de contrato_display — usado al leer QComboBox antes de llamar a .crear().
    """
    inverso = {v: k for k, v in _CONTRATO_DISPLAY.items()}
    return inverso.get(display, display.upper())


# ─────────────────────────────────────────────────────────────────────────────
# Montos (pesos chilenos)
# ─────────────────────────────────────────────────────────────────────────────

def monto_display(monto: int | None) -> str:
    """
    1234567 → "$1.234.567"
    None    → "Sin registrar"

    Usa puntos como separador de miles (convención chilena).
    Solo para display — los montos se almacenan como int sin formato.
    """
    if monto is None:
        return "Sin registrar"
    # Formato con puntos como separador de miles (es_CL)
    return "$" + f"{monto:,}".replace(",", ".")


# ─────────────────────────────────────────────────────────────────────────────
# RUT — display con puntos y guión
# ─────────────────────────────────────────────────────────────────────────────

def rut_display(rut: str) -> str:
    """
    "50000007" → "50.000.000-7"
    "12345678K" → "12.345.678-K"

    El RUT se almacena limpio (sin puntos ni guión). Esta función
    lo formatea para mostrar en tablas, labels y reportes.
    Si el formato ya incluye guión, lo normaliza de todas formas.
    """
    # Extraer dígitos + posible K del almacenamiento limpio
    limpio = rut.replace(".", "").replace("-", "").upper()
    if len(limpio) < 2:
        return rut  # demasiado corto para formatear
    cuerpo = limpio[:-1]
    dv = limpio[-1]
    # Insertar puntos cada 3 dígitos desde la derecha
    partes: list[str] = []
    while len(cuerpo) > 3:
        partes.insert(0, cuerpo[-3:])
        cuerpo = cuerpo[:-3]
    if cuerpo:
        partes.insert(0, cuerpo)
    return ".".join(partes) + "-" + dv


# ─────────────────────────────────────────────────────────────────────────────
# Listas de opciones para QComboBox
# ─────────────────────────────────────────────────────────────────────────────

SEXOS_DISPLAY: list[str] = ["Masculino", "Femenino"]

def sexo_desde_display(display: str) -> str:
    """
    "Masculino" → "MASCULINO"  /  "Femenino" → "FEMENINO"
    Inverso de sexo_display — usado al leer QComboBox antes de llamar a .crear().
    """
    return display.upper()
