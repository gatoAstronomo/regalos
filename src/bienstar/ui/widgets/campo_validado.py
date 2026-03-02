# ui/widgets/campo_validado.py — Widgets de formulario con validación de Capa 1
#
# Tres widgets con interfaz uniforme (.set_error / .poner_foco):
#
#   CampoValidado   — QLineEdit + label de error
#   ComboValidado   — QComboBox + label de error
#   FechaValidada   — QDateEdit (calendario) + label de error
#
# Todos exponen:
#   .set_error(err: Err | None) → borde rojo + mensaje / limpiar
#   .poner_foco()               → setFocus() + selectAll() en el input interno
#   .limpiar_error()            → restablecer estilo a neutral
#
# Uso en diálogos:
#   self._rut = CampoValidado("Ej: 12.345.678-9")
#   self._rut.editingFinished.connect(
#       lambda: self._rut.set_error(NuevoEmpleadoInput.validar_rut(self._rut.texto()))
#   )
from __future__ import annotations

from datetime import date

from PyQt6.QtCore import QDate, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from bienstar.core.result import Err

# ─────────────────────────────────────────────────────────────────────────────
# Estilos inline por estado de validación
# ─────────────────────────────────────────────────────────────────────────────

_BORDE_NORMAL  = "border: 1px solid #AAAAAA;"
_BORDE_ERROR   = "border: 2px solid #C00000;"
_BORDE_OK      = "border: 2px solid #70AD47;"
_BASE_LINE     = "border-radius: 3px; padding: 5px 8px; font-size: 13px; min-height: 26px;"
_BASE_COMBO    = "border-radius: 3px; padding: 4px 8px; font-size: 13px; min-height: 26px; background: white;"
_BASE_DATE     = "border-radius: 3px; padding: 4px 8px; font-size: 13px; min-height: 26px; background: white;"

LINE_NORMAL  = f"QLineEdit {{ {_BORDE_NORMAL} {_BASE_LINE} }}"
LINE_ERROR   = f"QLineEdit {{ {_BORDE_ERROR}  {_BASE_LINE} }}"
LINE_OK      = f"QLineEdit {{ {_BORDE_OK}     {_BASE_LINE} }}"

COMBO_NORMAL = f"QComboBox {{ {_BORDE_NORMAL} {_BASE_COMBO} }}"
COMBO_ERROR  = f"QComboBox {{ {_BORDE_ERROR}  {_BASE_COMBO} }}"
COMBO_OK     = f"QComboBox {{ {_BORDE_OK}     {_BASE_COMBO} }}"

DATE_NORMAL  = f"QDateEdit {{ {_BORDE_NORMAL} {_BASE_DATE} }}"
DATE_ERROR   = f"QDateEdit {{ {_BORDE_ERROR}  {_BASE_DATE} }}"
DATE_OK      = f"QDateEdit {{ {_BORDE_OK}     {_BASE_DATE} }}"


# ─────────────────────────────────────────────────────────────────────────────
# Label de error (común a los tres widgets)
# ─────────────────────────────────────────────────────────────────────────────

class _LabelError(QLabel):
    """Label pequeño en rojo que aparece bajo el campo cuando hay error."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setStyleSheet("color: #C00000; font-size: 11px;")
        self.setWordWrap(True)
        self.hide()

    def mostrar(self, mensaje: str) -> None:
        self.setText("⚠  " + mensaje)
        self.show()

    def limpiar(self) -> None:
        self.setText("")
        self.hide()


# ─────────────────────────────────────────────────────────────────────────────
# CampoValidado — QLineEdit
# ─────────────────────────────────────────────────────────────────────────────

class CampoValidado(QWidget):
    """
    QLineEdit con label de error debajo.

    Señal editingFinished se re-emite desde el QLineEdit interno,
    para que el diálogo pueda conectar la validación de Capa 1:
        self._campo.editingFinished.connect(
            lambda: self._campo.set_error(Model.validar_campo(self._campo.texto()))
        )
    """

    editingFinished = pyqtSignal()

    def __init__(self, placeholder: str = "", max_length: int = 0, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        self._input = QLineEdit()
        self._input.setPlaceholderText(placeholder)
        self._input.setStyleSheet(LINE_NORMAL)
        if max_length:
            self._input.setMaxLength(max_length)
        self._input.editingFinished.connect(self.editingFinished)

        self._label_error = _LabelError()

        layout.addWidget(self._input)
        layout.addWidget(self._label_error)

    # ── Leer / escribir valor ─────────────────────────────────────────────

    def texto(self) -> str:
        return self._input.text()

    def set_texto(self, txt: str) -> None:
        self._input.setText(txt)

    # ── Validación ────────────────────────────────────────────────────────

    def set_error(self, err: "Err | None") -> None:
        """
        err=None  → borde verde + ocultar label (campo ok)
        err=Err() → borde rojo + mostrar err.mensaje bajo el campo
        """
        if err is None:
            self._input.setStyleSheet(LINE_OK)
            self._label_error.limpiar()
        else:
            self._input.setStyleSheet(LINE_ERROR)
            self._label_error.mostrar(err.mensaje)

    def limpiar_error(self) -> None:
        """Restablece el estado neutral (sin validar)."""
        self._input.setStyleSheet(LINE_NORMAL)
        self._label_error.limpiar()

    def poner_foco(self) -> None:
        self._input.setFocus()
        self._input.selectAll()


# ─────────────────────────────────────────────────────────────────────────────
# ComboValidado — QComboBox
# ─────────────────────────────────────────────────────────────────────────────

class ComboValidado(QWidget):
    """
    QComboBox con label de error debajo.

    opciones: lista de strings para poblar el combo.
    valor() retorna el texto del item actualmente seleccionado.
    """

    def __init__(self, opciones: list[str], parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        self._combo = QComboBox()
        self._combo.setStyleSheet(COMBO_NORMAL)
        for op in opciones:
            self._combo.addItem(op)

        self._label_error = _LabelError()

        layout.addWidget(self._combo)
        layout.addWidget(self._label_error)

    # ── Leer / escribir valor ─────────────────────────────────────────────

    def valor(self) -> str:
        return self._combo.currentText()

    def set_valor(self, texto: str) -> None:
        idx = self._combo.findText(texto, Qt.MatchFlag.MatchFixedString)
        if idx >= 0:
            self._combo.setCurrentIndex(idx)

    # ── Validación ────────────────────────────────────────────────────────

    def set_error(self, err: "Err | None") -> None:
        if err is None:
            self._combo.setStyleSheet(COMBO_OK)
            self._label_error.limpiar()
        else:
            self._combo.setStyleSheet(COMBO_ERROR)
            self._label_error.mostrar(err.mensaje)

    def limpiar_error(self) -> None:
        self._combo.setStyleSheet(COMBO_NORMAL)
        self._label_error.limpiar()

    def poner_foco(self) -> None:
        self._combo.setFocus()


# ─────────────────────────────────────────────────────────────────────────────
# FechaValidada — QDateEdit
# ─────────────────────────────────────────────────────────────────────────────

class FechaValidada(QWidget):
    """
    QDateEdit en formato DD/MM/AAAA con calendario desplegable + label de error.

    fecha_iso() → str ISO "YYYY-MM-DD" para pasar a los servicios.
    set_fecha_iso(iso) → carga una fecha desde un string ISO.

    QDateEdit garantiza que la fecha siempre sea estructuralmente válida.
    La validación de rango (p.ej. no futura) se realiza conectando
    el resultado de NuevoEmpleadoInput.validar_fecha_nac() a set_error().
    """

    def __init__(self, fecha_inicial: date | None = None, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        self._date_edit = QDateEdit()
        self._date_edit.setDisplayFormat("dd/MM/yyyy")
        self._date_edit.setCalendarPopup(True)
        self._date_edit.setStyleSheet(DATE_NORMAL)

        if fecha_inicial:
            self._date_edit.setDate(QDate(fecha_inicial.year, fecha_inicial.month, fecha_inicial.day))
        else:
            self._date_edit.setDate(QDate.currentDate())

        self._label_error = _LabelError()

        layout.addWidget(self._date_edit)
        layout.addWidget(self._label_error)

    # ── Leer / escribir valor ─────────────────────────────────────────────

    def fecha_iso(self) -> str:
        """Retorna la fecha seleccionada en formato ISO YYYY-MM-DD."""
        return self._date_edit.date().toPyDate().isoformat()

    def set_fecha_iso(self, iso: str) -> None:
        """Carga una fecha desde un string ISO (YYYY-MM-DD)."""
        d = date.fromisoformat(iso)
        self._date_edit.setDate(QDate(d.year, d.month, d.day))

    # ── Validación ────────────────────────────────────────────────────────

    def set_error(self, err: "Err | None") -> None:
        if err is None:
            self._date_edit.setStyleSheet(DATE_OK)
            self._label_error.limpiar()
        else:
            self._date_edit.setStyleSheet(DATE_ERROR)
            self._label_error.mostrar(err.mensaje)

    def limpiar_error(self) -> None:
        self._date_edit.setStyleSheet(DATE_NORMAL)
        self._label_error.limpiar()

    def poner_foco(self) -> None:
        self._date_edit.setFocus()
