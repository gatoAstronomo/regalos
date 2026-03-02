# regalos/ui/dialogo_compra.py — UC-08: Registrar compra de regalo
#
# Permite registrar (o actualizar) los datos de compra de un regalo:
#   descripcion (texto libre, opcional, RN-MVP-08)
#   monto       (entero >= 0, opcional, RN-MVP-09)
#   fecha_compra (fecha, opcional)
#
# Se puede llamar sobre un regalo ya en estado "Comprado" para editar datos.
from __future__ import annotations

import sqlite3
from datetime import date

from PyQt6.QtCore import QDate, Qt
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
from bienstar.regalos.services import registrar_compra
from bienstar.ui.widgets.campo_validado import CampoValidado, FechaValidada


class DialogoRegistrarCompra(QDialog):
    """
    UC-08: Registrar o actualizar datos de compra de un regalo.

    *fila_regalo* es el sqlite3.Row de la vista obtener_vista_regalos_año
    (puede tener los campos reg_* en NULL si se llama sobre estado Planificado,
    o con datos previos si se re-edita).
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
        self.setWindowTitle("Registrar Compra")
        self.setMinimumWidth(440)
        self.setModal(True)
        self._setup_ui()
        self._prefill()

    # ── Construcción ──────────────────────────────────────────────────────

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(8)
        root.setContentsMargins(20, 20, 20, 20)

        lbl_titulo = QLabel("Registrar Compra de Regalo")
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
        form.setVerticalSpacing(6)

        self._descripcion = CampoValidado("Descripción del regalo (opcional)")
        self._monto       = CampoValidado("Monto en pesos (opcional, entero)")
        self._chk_fecha   = QCheckBox("Registrar fecha de compra")
        self._fecha_compra = FechaValidada(fecha_inicial=date.today())
        self._fecha_compra.setEnabled(False)
        self._chk_fecha.toggled.connect(self._fecha_compra.setEnabled)

        form.addRow("Descripción:",   self._descripcion)
        form.addRow("Monto ($):",     self._monto)
        form.addRow("",               self._chk_fecha)
        form.addRow("Fecha compra:",  self._fecha_compra)

        root.addLayout(form)
        root.addSpacing(8)

        # Botones
        botones = QHBoxLayout()
        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.setProperty("estilo", "secundario")
        btn_cancelar.clicked.connect(self.reject)
        self._btn_guardar = QPushButton("Guardar Compra")
        self._btn_guardar.clicked.connect(self._on_guardar)
        botones.addWidget(btn_cancelar)
        botones.addStretch()
        botones.addWidget(self._btn_guardar)
        root.addLayout(botones)

    def _prefill(self) -> None:
        """Pre-carga los valores existentes si se está editando."""
        if self._fila is None:
            return
        if self._fila["reg_descripcion"]:
            self._descripcion.set_texto(self._fila["reg_descripcion"])
        if self._fila["reg_monto"] is not None:
            self._monto.set_texto(str(self._fila["reg_monto"]))
        if self._fila["reg_fecha_compra"]:
            self._chk_fecha.setChecked(True)
            self._fecha_compra.set_fecha_iso(self._fila["reg_fecha_compra"])

    # ── Acción ────────────────────────────────────────────────────────────

    def _on_guardar(self) -> None:
        # Validar monto
        monto_txt = self._monto.texto().strip()
        monto: int | None = None
        if monto_txt:
            try:
                monto = int(monto_txt)
                if monto < 0:
                    raise ValueError
                self._monto.set_error(None)
            except ValueError:
                from bienstar.core.result import Err as ErrT, ErrorCodigo
                self._monto.set_error(
                    ErrT(ErrorCodigo.VALOR_INVALIDO, "El monto debe ser un número entero positivo")
                )
                return

        descripcion = self._descripcion.texto().strip() or None
        fecha_compra = self._fecha_compra.fecha_iso() if self._chk_fecha.isChecked() else None

        self._btn_guardar.setEnabled(False)
        resultado = registrar_compra(
            self._hij_id,
            self._año,
            descripcion=descripcion,
            monto=monto,
            fecha_compra=fecha_compra,
            conn=self._conn,
        )
        match resultado:
            case Ok():
                self.accept()
            case Err() as e:
                QMessageBox.warning(self, "No se pudo registrar", e.mensaje)
                self._btn_guardar.setEnabled(True)
