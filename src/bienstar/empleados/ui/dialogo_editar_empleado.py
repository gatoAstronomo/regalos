# empleados/ui/dialogo_editar_empleado.py — UC-04: Modificar datos de empleado
#
# Muestra los datos actuales del empleado pre-cargados.
# Permite editar: nombre, fecha_nac, sexo, tipo_contrato, fecha_inicio, salud.
# El RUT se muestra como solo-lectura con botón "Corregir RUT" separado (UC-04 RUT).
# El submit llama a actualizar_empleado(ActualizarEmpleadoInput, emp_id, conn).
from __future__ import annotations

import sqlite3
from datetime import date

from PyQt6.QtCore import Qt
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
    rut_display,
    sexo_display,
    sexo_desde_display,
)
from bienstar.core.result import Err, Ok
from bienstar.empleados.models import ActualizarEmpleadoInput, EmpleadoActivoRead
from bienstar.empleados.services import actualizar_empleado, agregar_salud, corregir_rut, listar_saludes
from bienstar.ui.widgets.campo_validado import CampoValidado, ComboValidado, FechaValidada


class DialogoEditarEmpleado(QDialog):
    """
    Diálogo modal para editar datos de un empleado existente (UC-04).
    Pre-carga todos los campos con los valores actuales del empleado.
    """

    def __init__(
        self,
        empleado: EmpleadoActivoRead,
        conn:     sqlite3.Connection,
        parent:   QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._conn    = conn
        self._emp     = empleado
        self.setWindowTitle(f"Editar Empleado — {empleado.nombre}")
        self.setMinimumWidth(440)
        self.setModal(True)
        self._setup_ui()
        self._precargar_datos()
        self._conectar_validaciones()

    # ── UI ─────────────────────────────────────────────────────────────────

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(6)
        root.setContentsMargins(20, 20, 20, 20)

        lbl_titulo = QLabel(f"Editar empleado: {self._emp.nombre}")
        lbl_titulo.setProperty("rol", "titulo")
        root.addWidget(lbl_titulo)
        root.addSpacing(8)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(6)

        # RUT: solo-lectura + botón "Corregir"
        rut_row = QHBoxLayout()
        self._lbl_rut = QLabel(rut_display(self._emp.rut))
        self._lbl_rut.setProperty("rol", "detalle")
        btn_corregir_rut = QPushButton("Corregir RUT")
        btn_corregir_rut.setProperty("estilo", "secundario")
        btn_corregir_rut.setToolTip(
            "Solo si hubo error de digitación. "
            "Bloqueado si el hijo tiene regalos entregados o firmados."
        )
        btn_corregir_rut.clicked.connect(self._on_corregir_rut)
        rut_row.addWidget(self._lbl_rut)
        rut_row.addWidget(btn_corregir_rut)
        rut_row.addStretch()
        rut_widget = QWidget()
        rut_widget.setLayout(rut_row)
        form.addRow("RUT", rut_widget)

        self._nombre      = CampoValidado()
        self._fecha_nac   = FechaValidada()
        self._sexo        = ComboValidado(SEXOS_DISPLAY)
        self._contrato    = ComboValidado([contrato_display(c) for c in CONTRATOS_ORDENADOS])
        self._fecha_inicio = FechaValidada()
        self._salud        = self._crear_combo_salud()

        form.addRow("Nombre completo *",  self._nombre)
        form.addRow("Fecha nacimiento *", self._fecha_nac)
        form.addRow("Sexo *",             self._sexo)
        form.addRow("Tipo contrato *",    self._contrato)
        form.addRow("Fecha ingreso *",    self._fecha_inicio)
        form.addRow("Previsión salud",    self._salud)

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
            "nombre":        self._nombre,
            "fecha_nac":     self._fecha_nac,
            "sexo":          self._sexo,
            "tipo_contrato": self._contrato,
            "fecha_inicio":  self._fecha_inicio,
        }

    def _precargar_datos(self) -> None:
        self._nombre.set_texto(self._emp.nombre)
        self._fecha_nac.set_fecha_iso(self._emp.fecha_nac.isoformat())
        self._sexo.set_valor(sexo_display(self._emp.sexo))
        self._contrato.set_valor(contrato_display(self._emp.tipo_contrato))
        self._fecha_inicio.set_fecha_iso(self._emp.fecha_inicio.isoformat())
        if self._emp.salud:
            idx = self._salud.findText(self._emp.salud)
            if idx >= 0:
                self._salud.setCurrentIndex(idx)

    def _conectar_validaciones(self) -> None:
        self._nombre.editingFinished.connect(
            lambda: self._nombre.set_error(
                ActualizarEmpleadoInput.validar_nombre(self._nombre.texto())
            )
        )

    # ── Helpers combo salud ─────────────────────────────────────────────

    def _crear_combo_salud(self) -> QComboBox:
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

    # ── Submit ─────────────────────────────────────────────────────────────

    def _on_guardar(self) -> None:
        resultado = ActualizarEmpleadoInput.crear(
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

        match actualizar_empleado(cmd, self._emp.emp_id, self._conn):
            case Ok(_):
                self.accept()
            case Err() as e:
                self._mostrar_error(e)

    # ── Corregir RUT ──────────────────────────────────────────────────────

    def _on_corregir_rut(self) -> None:
        """
        UC-04 RUT — Corrección de RUT (solo error de digitación).
        Bloqueado si la persona tiene regalos consolidados (entregados o firmados).
        """
        nuevo_rut, ok = QInputDialog.getText(
            self,
            "Corregir RUT",
            f"RUT actual: {rut_display(self._emp.rut)}\n\nIngrese el RUT correcto:",
        )
        if not ok or not nuevo_rut.strip():
            return

        # Obtener per_id desde la BD (no está en EmpleadoActivoRead por ser interno)
        try:
            row = self._conn.execute(
                "SELECT per_id FROM empleado WHERE emp_id = ?", (self._emp.emp_id,)
            ).fetchone()
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Error", f"Error al consultar la base de datos:\n{e}")
            return

        if row is None:
            QMessageBox.warning(self, "Error", "No se encontró el empleado.")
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
