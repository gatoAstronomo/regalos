# regalos/ui/dialogo_planificar.py — UC-07: Planificar regalo para hijo elegible
#
# Diálogo de confirmación. No captura datos adicionales — el regalo se
# crea en estado Planificado con monto=NULL y descripcion=NULL.
# El panel padre controla que el hijo sea elegible antes de abrirlo.
from __future__ import annotations

import sqlite3

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from bienstar.core.result import Err, Ok
from bienstar.regalos.services import planificar_regalo


class DialogoPlanificarRegalo(QDialog):
    """
    Diálogo de confirmación para planificar el regalo anual de un hijo (UC-07).

    Muestra el nombre del hijo, su empleador y el año de proceso.
    Al confirmar llama a planificar_regalo() y cierra con accepted().
    """

    def __init__(
        self,
        conn:            sqlite3.Connection,
        hij_id:          int,
        año:             int,
        nombre_hijo:     str,
        nombre_empleado: str,
        parent:          QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._conn            = conn
        self._hij_id          = hij_id
        self._año             = año
        self._nombre_hijo     = nombre_hijo
        self._nombre_empleado = nombre_empleado
        self.setWindowTitle("Planificar Regalo")
        self.setMinimumWidth(380)
        self.setModal(True)
        self._setup_ui()

    # ── Construcción ──────────────────────────────────────────────────────

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(12)
        root.setContentsMargins(24, 20, 24, 20)

        lbl_titulo = QLabel("Confirmar planificación")
        lbl_titulo.setProperty("rol", "titulo")
        root.addWidget(lbl_titulo)

        # Info
        info = QLabel(
            f"<b>Hijo:</b> {self._nombre_hijo}<br>"
            f"<b>Empleado:</b> {self._nombre_empleado}<br>"
            f"<b>Año regalo:</b> {self._año}"
        )
        info.setTextFormat(Qt.TextFormat.RichText)
        info.setWordWrap(True)
        root.addWidget(info)

        lbl_aviso = QLabel(
            "Se creará el registro de regalo en estado <b>Planificado</b>.<br>"
            "Descripción y monto se registran en el siguiente paso."
        )
        lbl_aviso.setTextFormat(Qt.TextFormat.RichText)
        lbl_aviso.setWordWrap(True)
        lbl_aviso.setStyleSheet("color: #555; font-size: 12px;")
        root.addWidget(lbl_aviso)

        # Botones
        botones = QHBoxLayout()
        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.setProperty("estilo", "secundario")
        btn_cancelar.clicked.connect(self.reject)
        self._btn_planificar = QPushButton("Planificar Regalo")
        self._btn_planificar.clicked.connect(self._on_planificar)
        botones.addWidget(btn_cancelar)
        botones.addStretch()
        botones.addWidget(self._btn_planificar)
        root.addLayout(botones)

    # ── Acción ────────────────────────────────────────────────────────────

    def _on_planificar(self) -> None:
        self._btn_planificar.setEnabled(False)
        resultado = planificar_regalo(self._hij_id, self._año, self._conn)
        match resultado:
            case Ok():
                self.accept()
            case Err() as e:
                QMessageBox.warning(self, "No se pudo planificar", e.mensaje)
                self._btn_planificar.setEnabled(True)
