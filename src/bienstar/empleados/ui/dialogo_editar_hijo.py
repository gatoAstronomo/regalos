# empleados/ui/dialogo_editar_hijo.py — UC-04: Modificar datos de hijo
#
# Pre-carga los datos actuales del hijo.
# Permite editar: nombre, fecha_nac, sexo.
# El RUT es solo-lectura con botón "Corregir RUT" separado (UC-04 RUT).
# Submit llama a actualizar_hijo(ActualizarHijoInput, hij_id, conn).
from __future__ import annotations

import sqlite3

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from bienstar.core.formato import SEXOS_DISPLAY, rut_display, sexo_display, sexo_desde_display
from bienstar.core.result import Err, Ok
from bienstar.empleados.models import ActualizarHijoInput, HijoActivoRead
from bienstar.empleados.services import actualizar_hijo, corregir_rut
from bienstar.ui.widgets.campo_validado import CampoValidado, ComboValidado, FechaValidada


class DialogoEditarHijo(QDialog):
    """
    Diálogo modal para editar datos de un hijo (UC-04).
    Pre-carga nombre, fecha_nac y sexo.
    """

    def __init__(
        self,
        hijo:   HijoActivoRead,
        conn:   sqlite3.Connection,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._hijo = hijo
        self._conn = conn
        self.setWindowTitle(f"Editar Hijo — {hijo.nombre}")
        self.setMinimumWidth(400)
        self.setModal(True)
        self._setup_ui()
        self._precargar_datos()
        self._conectar_validaciones()

    # ── UI ─────────────────────────────────────────────────────────────────

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(6)
        root.setContentsMargins(20, 20, 20, 20)

        lbl_titulo = QLabel(f"Editar: {self._hijo.nombre}")
        lbl_titulo.setProperty("rol", "titulo")
        root.addWidget(lbl_titulo)
        root.addSpacing(8)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(6)

        # RUT solo-lectura + botón corregir
        rut_row = QHBoxLayout()
        self._lbl_rut = QLabel(rut_display(self._hijo.rut))
        self._lbl_rut.setProperty("rol", "detalle")
        btn_corregir_rut = QPushButton("Corregir RUT")
        btn_corregir_rut.setProperty("estilo", "secundario")
        btn_corregir_rut.setToolTip("Solo si hubo error de digitación. Bloqueado si tiene regalos entregados.")
        btn_corregir_rut.clicked.connect(self._on_corregir_rut)
        rut_row.addWidget(self._lbl_rut)
        rut_row.addWidget(btn_corregir_rut)
        rut_row.addStretch()
        rut_widget = QWidget()
        rut_widget.setLayout(rut_row)
        form.addRow("RUT", rut_widget)

        self._nombre    = CampoValidado()
        self._fecha_nac = FechaValidada()
        self._sexo      = ComboValidado(SEXOS_DISPLAY)

        form.addRow("Nombre completo *",  self._nombre)
        form.addRow("Fecha nacimiento *", self._fecha_nac)
        form.addRow("Sexo *",             self._sexo)

        root.addLayout(form)
        root.addSpacing(12)

        botones = QHBoxLayout()
        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.setProperty("estilo", "secundario")
        btn_cancelar.clicked.connect(self.reject)
        btn_guardar = QPushButton("Guardar cambios")
        btn_guardar.clicked.connect(self._on_guardar)
        btn_guardar.setDefault(True)
        botones.addStretch()
        botones.addWidget(btn_cancelar)
        botones.addWidget(btn_guardar)
        root.addLayout(botones)

        self._campos: dict[str, CampoValidado | ComboValidado | FechaValidada] = {
            "nombre":    self._nombre,
            "fecha_nac": self._fecha_nac,
            "sexo":      self._sexo,
        }

    def _precargar_datos(self) -> None:
        self._nombre.set_texto(self._hijo.nombre)
        self._fecha_nac.set_fecha_iso(self._hijo.fecha_nac.isoformat())
        self._sexo.set_valor(sexo_display(self._hijo.sexo))

    def _conectar_validaciones(self) -> None:
        self._nombre.editingFinished.connect(
            lambda: self._nombre.set_error(
                ActualizarHijoInput.validar_nombre(self._nombre.texto())
            )
        )

    # ── Submit ─────────────────────────────────────────────────────────────

    def _on_guardar(self) -> None:
        resultado = ActualizarHijoInput.crear(
            nombre    = self._nombre.texto(),
            fecha_nac = self._fecha_nac.fecha_iso(),
            sexo      = sexo_desde_display(self._sexo.valor()),
        )

        match resultado:
            case Err() as e:
                self._mostrar_error(e)
                return
            case Ok(cmd):
                pass

        match actualizar_hijo(cmd, self._hijo.hij_id, self._conn):
            case Ok(_):
                self.accept()
            case Err() as e:
                self._mostrar_error(e)

    # ── Corregir RUT ──────────────────────────────────────────────────────

    def _on_corregir_rut(self) -> None:
        nuevo_rut, ok = QInputDialog.getText(
            self,
            "Corregir RUT",
            f"RUT actual: {rut_display(self._hijo.rut)}\n\nIngrese el RUT correcto:",
        )
        if not ok or not nuevo_rut.strip():
            return

        # Obtener per_id del hijo desde la BD
        try:
            row = self._conn.execute(
                "SELECT per_id FROM hijo WHERE hij_id = ?", (self._hijo.hij_id,)
            ).fetchone()
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Error", f"Error al consultar la base de datos:\n{e}")
            return

        if row is None:
            QMessageBox.warning(self, "Error", "No se encontró el hijo.")
            return

        per_id = row["per_id"]

        match corregir_rut(per_id, nuevo_rut.strip(), self._conn):
            case Ok(_):
                QMessageBox.information(
                    self, "RUT corregido",
                    f"El RUT fue actualizado correctamente.\n"
                    f"Nuevo RUT: {rut_display(nuevo_rut.strip())}"
                )
                self.accept()
            case Err() as e:
                QMessageBox.warning(self, "No se puede corregir el RUT", e.mensaje)

    # ── Helpers ────────────────────────────────────────────────────────────

    def _mostrar_error(self, err: Err) -> None:
        if err.campo and err.campo in self._campos:
            widget = self._campos[err.campo]
            widget.set_error(err)
            widget.poner_foco()
        else:
            QMessageBox.warning(self, "Error al guardar", err.mensaje)
