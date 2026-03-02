# empleados/ui/dialogo_nuevo_hijo.py — UC-02: Registrar hijo de empleado
#
# El diálogo muestra el nombre del empleado padre en el título.
# Valida Capa 1 en RUT y nombre (editingFinished).
# Submit llama a registrar_hijo(NuevoHijoInput, emp_id, conn).
from __future__ import annotations

import sqlite3

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from bienstar.core.formato import SEXOS_DISPLAY, sexo_desde_display
from bienstar.core.result import Err, Ok
from bienstar.empleados.models import NuevoHijoInput
from bienstar.empleados.services import registrar_hijo
from bienstar.ui.widgets.campo_validado import CampoValidado, ComboValidado, FechaValidada


class DialogoNuevoHijo(QDialog):
    """
    Diálogo modal para registrar un hijo asociado a un empleado (UC-02).
    El nombre del empleado padre se muestra en el título.
    """

    def __init__(
        self,
        emp_id:          int,
        nombre_empleado: str,
        conn:            sqlite3.Connection,
        parent:          QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._emp_id = emp_id
        self._conn   = conn
        self.setWindowTitle(f"Agregar Hijo — {nombre_empleado}")
        self.setMinimumWidth(400)
        self.setModal(True)
        self._setup_ui(nombre_empleado)
        self._conectar_validaciones()

    # ── UI ─────────────────────────────────────────────────────────────────

    def _setup_ui(self, nombre_empleado: str) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(6)
        root.setContentsMargins(20, 20, 20, 20)

        lbl_titulo = QLabel(f"Agregar hijo de: {nombre_empleado}")
        lbl_titulo.setProperty("rol", "titulo")
        root.addWidget(lbl_titulo)
        root.addSpacing(8)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(6)

        self._rut      = CampoValidado("Ej: 12.345.678-9")
        self._nombre   = CampoValidado("Nombre completo")
        self._fecha_nac = FechaValidada()
        self._sexo     = ComboValidado(SEXOS_DISPLAY)

        form.addRow("RUT del hijo *",    self._rut)
        form.addRow("Nombre completo *", self._nombre)
        form.addRow("Fecha nacimiento *", self._fecha_nac)
        form.addRow("Sexo *",            self._sexo)

        root.addLayout(form)
        root.addSpacing(12)

        botones = QHBoxLayout()
        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.setProperty("estilo", "secundario")
        btn_cancelar.clicked.connect(self.reject)
        btn_guardar = QPushButton("Guardar")
        btn_guardar.clicked.connect(self._on_guardar)
        btn_guardar.setDefault(True)
        botones.addStretch()
        botones.addWidget(btn_cancelar)
        botones.addWidget(btn_guardar)
        root.addLayout(botones)

        self._campos: dict[str, CampoValidado | ComboValidado | FechaValidada] = {
            "rut":       self._rut,
            "nombre":    self._nombre,
            "fecha_nac": self._fecha_nac,
            "sexo":      self._sexo,
        }

    def _conectar_validaciones(self) -> None:
        self._rut.editingFinished.connect(
            lambda: self._rut.set_error(
                NuevoHijoInput.validar_rut(self._rut.texto())
            )
        )
        self._nombre.editingFinished.connect(
            lambda: self._nombre.set_error(
                NuevoHijoInput.validar_nombre(self._nombre.texto())
            )
        )

    # ── Submit ─────────────────────────────────────────────────────────────

    def _on_guardar(self) -> None:
        resultado = NuevoHijoInput.crear(
            rut       = self._rut.texto(),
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

        match registrar_hijo(cmd, self._emp_id, self._conn):
            case Ok(_):
                self.accept()
            case Err() as e:
                self._mostrar_error(e)

    # ── Helpers ────────────────────────────────────────────────────────────

    def _mostrar_error(self, err: Err) -> None:
        if err.campo and err.campo in self._campos:
            widget = self._campos[err.campo]
            widget.set_error(err)
            widget.poner_foco()
        else:
            QMessageBox.warning(self, "Error al guardar", err.mensaje)
