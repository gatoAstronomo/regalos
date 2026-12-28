# empleados/ui/dialogo_nuevo_empleado.py — UC-01: Registrar nuevo empleado
#
# Flujo de validación (plan_ui.md — Contratos Arquitectónicos):
#   Capa 1 (tiempo real):  editingFinished en RUT y Nombre → validar_* → set_error()
#   Capa 2 (submit):       _on_guardar() → NuevoEmpleadoInput.crear() → registrar_empleado()
#
# El dict self._campos permite que _mostrar_error() resalte el widget exacto
# usando Err.campo, sin parsear el mensaje.
from __future__ import annotations

import sqlite3
from datetime import date

from PyQt6.QtCore import QDate, Qt
from PyQt6.QtWidgets import (
    QComboBox,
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

from bienstar.core.formato import (
    CONTRATOS_ORDENADOS,
    SEXOS_DISPLAY,
    contrato_display,
    contrato_desde_display,
    sexo_desde_display,
)
from bienstar.core.result import Err, Ok
from bienstar.empleados.models import NuevoEmpleadoInput
from bienstar.empleados.services import agregar_salud, listar_saludes, registrar_empleado
from bienstar.ui.widgets.campo_validado import CampoValidado, ComboValidado, FechaValidada


class DialogoNuevoEmpleado(QDialog):
    """
    Diálogo modal para registrar un nuevo empleado (UC-01).

    Emite accepted() si el empleado se guardó con éxito en la BD.
    El panel padre escucha accepted() para recargar la tabla.
    """

    def __init__(self, conn: sqlite3.Connection, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._conn = conn
        self.setWindowTitle("Registrar Nuevo Empleado")
        self.setMinimumWidth(440)
        self.setModal(True)
        self._setup_ui()
        self._conectar_validaciones()

    # ── Construcción de UI ─────────────────────────────────────────────────

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(6)
        root.setContentsMargins(20, 20, 20, 20)

        # Título
        lbl_titulo = QLabel("Registrar Nuevo Empleado")
        lbl_titulo.setProperty("rol", "titulo")
        root.addWidget(lbl_titulo)
        root.addSpacing(8)

        # Formulario
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(6)

        self._rut    = CampoValidado("Ej: 12.345.678-9")
        self._nombre = CampoValidado("Nombre completo en mayúsculas")
        self._nombre.setMaximumWidth(9999)

        self._fecha_nac   = FechaValidada(fecha_inicial=date.today().replace(year=date.today().year - 35))
        self._sexo        = ComboValidado(SEXOS_DISPLAY)
        self._contrato    = ComboValidado([contrato_display(c) for c in CONTRATOS_ORDENADOS])
        self._fecha_inicio = FechaValidada(fecha_inicial=date.today())
        self._salud         = self._crear_combo_salud()

        form.addRow("RUT *",              self._rut)
        form.addRow("Nombre completo *",  self._nombre)
        form.addRow("Fecha nacimiento *", self._fecha_nac)
        form.addRow("Sexo *",             self._sexo)
        form.addRow("Tipo contrato *",    self._contrato)
        form.addRow("Fecha ingreso *",    self._fecha_inicio)
        form.addRow("Previsión salud",    self._salud)

        root.addLayout(form)
        root.addSpacing(12)

        # Botones
        botones = QHBoxLayout()
        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.setProperty("estilo", "secundario")
        btn_cancelar.clicked.connect(self.reject)

        self._btn_guardar = QPushButton("Guardar")
        self._btn_guardar.clicked.connect(self._on_guardar)
        self._btn_guardar.setDefault(True)

        botones.addStretch()
        botones.addWidget(btn_cancelar)
        botones.addWidget(self._btn_guardar)
        root.addLayout(botones)

        # Dict para manejo uniforme de errores por campo
        self._campos: dict[str, CampoValidado | ComboValidado | FechaValidada] = {
            "rut":           self._rut,
            "nombre":        self._nombre,
            "fecha_nac":     self._fecha_nac,
            "sexo":          self._sexo,
            "tipo_contrato": self._contrato,
            "fecha_inicio":  self._fecha_inicio,
        }

    # ── Validación Capa 1 (tiempo real) ────────────────────────────────────
    def _crear_combo_salud(self) -> QComboBox:
        """Combo con opciones del catálogo + acceso a agregar nueva ISAPRE."""
        combo = QComboBox()
        self._recargar_combo_salud(combo)
        combo.activated.connect(lambda _idx: self._on_nueva_isapre_si_aplica(combo))
        return combo

    def _recargar_combo_salud(self, combo: QComboBox, seleccionar: str | None = None) -> None:
        combo.blockSignals(True)
        combo.clear()
        combo.addItem("(Sin registrar)")
        for nombre in listar_saludes(self._conn):
            combo.addItem(nombre)
        combo.addItem("+ Nueva ISAPRE...")
        if seleccionar:
            idx = combo.findText(seleccionar)
            if idx >= 0:
                combo.setCurrentIndex(idx)
        combo.blockSignals(False)

    def _on_nueva_isapre_si_aplica(self, combo: QComboBox) -> None:
        if combo.currentText() != "+ Nueva ISAPRE...":
            return
        nombre, ok = QInputDialog.getText(
            self, "Nueva ISAPRE", "Nombre de la nueva ISAPRE:")
        if ok and nombre.strip():
            match agregar_salud(nombre.strip(), self._conn):
                case Ok(guardado):
                    self._recargar_combo_salud(combo, seleccionar=guardado)
                case Err() as e:
                    QMessageBox.warning(self, "Error", e.mensaje)
                    combo.setCurrentIndex(0)
        else:
            combo.setCurrentIndex(0)

    def _salud_seleccionada(self) -> str | None:
        texto = self._salud.currentText()
        return None if texto in ("(Sin registrar)", "+ Nueva ISAPRE...") else texto
    def _conectar_validaciones(self) -> None:
        """Conecta editingFinished a los validadores de Capa 1."""
        self._rut.editingFinished.connect(
            lambda: self._rut.set_error(
                NuevoEmpleadoInput.validar_rut(self._rut.texto())
            )
        )
        self._nombre.editingFinished.connect(
            lambda: self._nombre.set_error(
                NuevoEmpleadoInput.validar_nombre(self._nombre.texto())
            )
        )

    # ── Submit (Capa 2) ────────────────────────────────────────────────────

    def _on_guardar(self) -> None:
        # Capa 2: validación completa antes de llamar al servicio
        resultado = NuevoEmpleadoInput.crear(
            rut           = self._rut.texto(),
            nombre        = self._nombre.texto(),
            fecha_nac     = self._fecha_nac.fecha_iso(),
            sexo          = sexo_desde_display(self._sexo.valor()),
            tipo_contrato = contrato_desde_display(self._contrato.valor()),
            fecha_inicio  = self._fecha_inicio.fecha_iso(),
            salud         = self._salud_seleccionada(),
        )

        match resultado:
            case Err() as e:
                self._mostrar_error(e)
                return
            case Ok(cmd):
                pass

        match registrar_empleado(cmd, self._conn):
            case Ok(_):
                self.accept()
            case Err() as e:
                self._mostrar_error(e)

    # ── Helpers ────────────────────────────────────────────────────────────

    def _mostrar_error(self, err: Err) -> None:
        """
        Si Err.campo identifica un widget, lo resalta y pone el foco allí.
        Si el error es general (campo=None), muestra un QMessageBox.
        """
        if err.campo and err.campo in self._campos:
            widget = self._campos[err.campo]
            widget.set_error(err)
            widget.poner_foco()
        else:
            QMessageBox.warning(self, "Error al guardar", err.mensaje)
