# regalos/ui/dialogo_entrega.py — UC-09: Registrar entrega de regalo
#
# Captura:
#   fecha_entrega  (requerido)
#   firma_recibida (checkbox — comprobante legal, RN-MVP-10)
#
# Es idempotente: puede llamarse sobre un regalo ya Entregado para
# actualizar la firma o la fecha (igual que el servicio subyacente).
from __future__ import annotations

import sqlite3
from datetime import date

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from bienstar.core.result import Err, Ok
from bienstar.regalos.services import registrar_entrega
from bienstar.ui.widgets.campo_validado import FechaValidada


class DialogoRegistrarEntrega(QDialog):
    """
    UC-09: Registrar la entrega del regalo y la firma de recepción.

    *fila_regalo* permite pre-cargar fecha y firma si ya existen.
    """

    def __init__(
        self,
        conn:            sqlite3.Connection,
        hij_id:          int,
        año:             int,
        nombre_hijo:     str,
        nombre_empleado: str,
        fila_regalo:     "sqlite3.Row | None" = None,
        parent:          QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._conn            = conn
        self._hij_id          = hij_id
        self._año             = año
        self._nombre_hijo     = nombre_hijo
        self._nombre_empleado = nombre_empleado
        self._fila            = fila_regalo
        self.setWindowTitle("Registrar Entrega")
        self.setMinimumWidth(400)
        self.setModal(True)
        self._setup_ui()
        self._prefill()

    # ── Construcción ──────────────────────────────────────────────────────

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(8)
        root.setContentsMargins(20, 20, 20, 20)

        lbl_titulo = QLabel("Registrar Entrega de Regalo")
        lbl_titulo.setProperty("rol", "titulo")
        root.addWidget(lbl_titulo)

        info = QLabel(
            f"<b>Hijo:</b> {self._nombre_hijo} &nbsp;|&nbsp; "
            f"<b>Empleado:</b> {self._nombre_empleado} &nbsp;|&nbsp; "
            f"<b>Año:</b> {self._año}"
        )
        info.setTextFormat(Qt.TextFormat.RichText)
        info.setWordWrap(True)
        root.addWidget(info)

        # Formulario
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(10)

        self._fecha_entrega  = FechaValidada(fecha_inicial=date.today())
        self._firma_recibida = QCheckBox("Firma de recepción recibida (RN-MVP-10)")

        form.addRow("Fecha de entrega *:", self._fecha_entrega)
        form.addRow("Firma:",              self._firma_recibida)

        root.addLayout(form)

        lbl_nota = QLabel(
            "La firma de recepción es el comprobante legal del beneficio entregado."
        )
        lbl_nota.setWordWrap(True)
        lbl_nota.setStyleSheet("color: #666; font-size: 11px;")
        root.addWidget(lbl_nota)
        root.addSpacing(8)

        # Botones
        botones = QHBoxLayout()
        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.setProperty("estilo", "secundario")
        btn_cancelar.clicked.connect(self.reject)
        self._btn_guardar = QPushButton("Guardar Entrega")
        self._btn_guardar.clicked.connect(self._on_guardar)
        botones.addWidget(btn_cancelar)
        botones.addStretch()
        botones.addWidget(self._btn_guardar)
        root.addLayout(botones)

    def _prefill(self) -> None:
        """Pre-carga valores existentes si ya hay entrega registrada."""
        if self._fila is None:
            return
        if self._fila["reg_fecha_entrega"]:
            self._fecha_entrega.set_fecha_iso(self._fila["reg_fecha_entrega"])
        if self._fila["reg_firma_recibida"]:
            self._firma_recibida.setChecked(True)

    # ── Acción ────────────────────────────────────────────────────────────

    def _on_guardar(self) -> None:
        self._btn_guardar.setEnabled(False)
        resultado = registrar_entrega(
            self._hij_id,
            self._año,
            fecha_entrega=self._fecha_entrega.fecha_iso(),
            firma_recibida=self._firma_recibida.isChecked(),
            conn=self._conn,
        )
        match resultado:
            case Ok():
                self.accept()
            case Err() as e:
                QMessageBox.warning(self, "No se pudo registrar", e.mensaje)
                self._btn_guardar.setEnabled(True)
