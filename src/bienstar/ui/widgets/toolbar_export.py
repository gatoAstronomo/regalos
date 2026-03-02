# ui/widgets/toolbar_export.py — Botón "Exportar a Excel"
#
# BarraExportar: widget contenedor del botón de exportación.
# Se añade a cualquier panel que tenga tabla exportable (UC-16).
#
# El callback de exportación lo provee el panel padre —
# BarraExportar no sabe nada del dominio ni del tipo de datos.
#
# Uso:
#   toolbar = BarraExportar()
#   toolbar.exportar_solicitado.connect(self._on_exportar)
#
# Fase 2: se ampliará con dropdown "Exportar lista" / "Exportar formato firmas"
from __future__ import annotations

from typing import Any

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget


class BarraExportar(QWidget):
    """
    Botón "Exportar a Excel" con señal exportar_solicitado.

    El panel padre conecta la señal y llama al exportador correspondiente.
    RNF-MVP-02: "un solo clic para exportar, sin diálogos complejos".
    (El QFileDialog de guardado es el único paso adicional.)
    """

    exportar_solicitado = pyqtSignal()

    def __init__(self, label: str = "Exportar Excel", parent=None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._btn = QPushButton(f"📊  {label}")
        self._btn.setToolTip("Exportar tabla actual a archivo .xlsx")
        self._btn.clicked.connect(self.exportar_solicitado)

        layout.addWidget(self._btn)

    def habilitar(self, habilitado: bool = True) -> None:
        self._btn.setEnabled(habilitado)
