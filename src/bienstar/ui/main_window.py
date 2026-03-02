# ui/main_window.py — Ventana principal del sistema
#
# QMainWindow con QTabWidget central.
# Fase 1: tab "Empleados e Hijos" → PanelEmpleados
# Fase 2: tabs "Regalos", "Reportes", "Consultas" (placeholders por ahora)
#
# La conexión SQLite se crea en app.py y se pasa aquí como dependencia.
# Nunca se crea una segunda conexión dentro de la UI.
from __future__ import annotations

import sqlite3

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from bienstar.empleados.ui.panel_empleados import PanelEmpleados
from bienstar.regalos.ui.panel_regalos import PanelRegalos
from bienstar.ui.styles import QSS_GLOBAL


class VentanaPrincipal(QMainWindow):
    """
    Ventana principal del Sistema de Bienestar Municipal.

    Recibe la conexión SQLite ya configurada (row_factory, UDFs, foreign_keys).
    La conexión se mantiene abierta durante toda la vida de la ventana.
    """

    def __init__(self, conn: sqlite3.Connection, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._conn = conn
        self.setWindowTitle("Sistema de Bienestar Municipal")
        self.resize(1200, 720)
        self.setMinimumSize(900, 580)
        self._setup_ui()
        self._aplicar_estilos()

    # ── Construcción ──────────────────────────────────────────────────────

    def _setup_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Header ──
        header = QWidget()
        header.setStyleSheet("background-color: #1F4E79;")
        header.setFixedHeight(48)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 0, 16, 0)

        lbl_titulo = QLabel("Sistema de Bienestar Municipal")
        lbl_titulo.setStyleSheet(
            "color: white; font-size: 16px; font-weight: bold;"
        )
        header_layout.addWidget(lbl_titulo)
        header_layout.addStretch()
        root.addWidget(header)

        # ── Tabs ──
        self._tabs = QTabWidget()
        self._tabs.setDocumentMode(True)

        # Fase 1: módulo activo
        self._panel_empleados = PanelEmpleados(self._conn)
        self._tabs.addTab(self._panel_empleados, "  Empleados e Hijos  ")

        # Fase 2: Regalos activo
        self._panel_regalos = PanelRegalos(self._conn)
        self._tabs.addTab(self._panel_regalos, "  Regalos  ")

        # Fase 3: placeholders
        self._tabs.addTab(self._placeholder("Reportes y Control de Gasto — disponible en Fase 3"), "  Reportes  ")
        self._tabs.addTab(self._placeholder("Consultas Especiales — disponible en Fase 3"), "  Consultas  ")

        root.addWidget(self._tabs)

    @staticmethod
    def _placeholder(mensaje: str) -> QWidget:
        """Widget de placeholder para tabs de Fase 2."""
        w = QWidget()
        lbl = QLabel(mensaje)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setStyleSheet("color: #888; font-size: 14px;")
        lay = QVBoxLayout(w)
        lay.addWidget(lbl)
        return w

    def _aplicar_estilos(self) -> None:
        self.setStyleSheet(QSS_GLOBAL)
