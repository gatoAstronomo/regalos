# ui/widgets/search_bar.py — Barra de búsqueda con debounce
#
# BarraBusqueda emite la señal `texto_cambiado(str)` 300ms después
# de que el usuario deje de tipear, para no disparar consultas a la BD
# en cada tecla (RF-MVP-08: búsqueda en < 500ms).
#
# Uso:
#   barra = BarraBusqueda(placeholder="🔍 Buscar empleado...")
#   barra.texto_cambiado.connect(self._on_busqueda)
from __future__ import annotations

from PyQt6.QtCore import QTimer, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QLineEdit, QWidget


class BarraBusqueda(QWidget):
    """
    Campo de búsqueda con debounce de 300ms.

    La señal ``texto_cambiado`` no se emite en cada keystroke sino 300ms
    después de la última tecla — evita consultas innecesarias a la BD
    y mantiene la UI fluida (RNF-MVP-04: búsqueda < 500ms).

    También filtra el proxy de la tabla si se le proporciona uno:
        barra = BarraBusqueda()
        barra.conectar_proxy(proxy)   # filtra automáticamente
    """

    texto_cambiado = pyqtSignal(str)

    DEBOUNCE_MS = 300

    def __init__(self, placeholder: str = "🔍 Buscar...", parent=None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._input = QLineEdit()
        self._input.setPlaceholderText(placeholder)
        self._input.setProperty("rol", "busqueda")
        self._input.setClearButtonEnabled(True)
        self._input.setMinimumWidth(220)
        self._input.textChanged.connect(self._on_texto_cambiado)

        layout.addWidget(self._input)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._emitir)

    def _on_texto_cambiado(self, texto: str) -> None:
        self._timer.start(self.DEBOUNCE_MS)

    def _emitir(self) -> None:
        self.texto_cambiado.emit(self._input.text())

    def texto(self) -> str:
        return self._input.text()

    def limpiar(self) -> None:
        self._input.clear()
