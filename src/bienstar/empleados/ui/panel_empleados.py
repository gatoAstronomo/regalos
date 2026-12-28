# empleados/ui/panel_empleados.py — Vista principal del módulo Empleados e Hijos
#
# Diseño (plan_ui.md):
#
#   ┌──[+ Nuevo Empleado]──[Buscar...]────────────[Exportar Excel]──┐
#   ├──────────────────────┬───────────────────────────────────────┤
#   │  Tabla empleados     │  JUAN PÉREZ GONZÁLEZ                  │
#   │  (QTableView)        │  RUT: 50.000.000-7  │  PLANTA         │
#   │                      │  Ingreso: 01/03/2010                  │
#   │  ▶ JUAN PÉREZ        │  Salud: FONASA  │ M  │  51 años       │
#   │    MARÍA SOTO        ├───────────────────────────────────────┤
#   │    ...               │  Hijos (2)                            │
#   │                      │  ┌─── Tabla hijos ──────────────────┐ │
#   │                      │  └──────────────────────────────────┘ │
#   │                      │  [+ Agregar Hijo] [Editar] [Archivar] │
#   │                      │                  [Editar Empleado]    │
#   │                      │                  [Dar de Baja]        │
#   └──────────────────────┴───────────────────────────────────────┘
from __future__ import annotations

import sqlite3
from datetime import date

from PyQt6.QtCore import Qt, QSortFilterProxyModel, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from bienstar.core.formato import (
    contrato_display,
    edad_display,
    fecha_display,
    rut_display,
    sexo_compacto,
)
from bienstar.core.result import Err, Ok
from bienstar.empleados.models import EmpleadoActivoRead, HijoActivoRead
from bienstar.empleados.services import (
    archivar_hijo,
    dar_de_baja_empleado,
    listar_empleados_activos,
    obtener_hijos_de_empleado,
)
from bienstar.ui.widgets.tabla_base import ColumnaTabla, ModeloTablaBase, crear_tabla_view

# ── Columnas de la tabla de empleados ─────────────────────────────────────────
COLUMNAS_EMPLEADOS: list[ColumnaTabla] = [
    ColumnaTabla("RUT",       130, lambda e: rut_display(e.rut)),
    ColumnaTabla("Nombre",    260, lambda e: e.nombre),
    ColumnaTabla("Contrato",  110, lambda e: contrato_display(e.tipo_contrato)),
    ColumnaTabla("Ingreso",   100,
                 lambda e: fecha_display(e.fecha_inicio),
                 Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter),
]

# ── Columnas de la tabla de hijos ──────────────────────────────────────────────
COLUMNAS_HIJOS: list[ColumnaTabla] = [
    ColumnaTabla("RUT",       130, lambda h: rut_display(h.rut)),
    ColumnaTabla("Nombre",    220, lambda h: h.nombre),
    ColumnaTabla("Nacimiento", 100,
                 lambda h: fecha_display(h.fecha_nac),
                 Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter),
    ColumnaTabla("Edad",       60,
                 lambda h: f"{h.edad} años",
                 Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter),
    ColumnaTabla("Sexo",       60,
                 lambda h: h.sexo_display,
                 Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter),
]


# ─────────────────────────────────────────────────────────────────────────────
# Panel de detalle (lado derecho del splitter)
# ─────────────────────────────────────────────────────────────────────────────

class _PanelDetalle(QWidget):
    """
    Panel derecho del splitter que muestra el detalle de un empleado seleccionado
    y la tabla de sus hijos con acciones contextuales.

    Señales:
        hijo_modificado       — se emitió cuando se agrega, edita o archiva un hijo.
                                El panel padre lo escucha para actualizar contadores.
        empleado_modificado   — se emitió cuando se edita o da de baja un empleado.
                                El panel padre lo escucha para recargar la tabla.
    """

    hijo_modificado     = pyqtSignal()
    empleado_modificado = pyqtSignal()

    def __init__(self, conn: sqlite3.Connection, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._conn = conn
        self._emp_actual: EmpleadoActivoRead | None = None
        self._setup_ui()

    # ── Construcción ──────────────────────────────────────────────────────

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)

        self._pila = QStackedWidget()

        # ── Placeholder (sin selección) ──
        placeholder = QLabel("Seleccione un empleado de la lista")
        placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        placeholder.setStyleSheet("color: #888; font-size: 14px;")
        self._pila.addWidget(placeholder)   # index 0

        # ── Contenido (empleado seleccionado) ──
        self._contenido = self._crear_contenido()
        self._pila.addWidget(self._contenido)  # index 1

        root.addWidget(self._pila)
        self.limpiar()

    def _crear_contenido(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # ── Frame info del empleado ──
        self._frame_info = QFrame()
        self._frame_info.setProperty("rol", "detalle")
        self._frame_info.setFrameShape(QFrame.Shape.StyledPanel)
        info_layout = QVBoxLayout(self._frame_info)
        info_layout.setSpacing(4)

        self._lbl_nombre   = QLabel()
        self._lbl_nombre.setProperty("rol", "titulo")
        self._lbl_rut_cont = QLabel()
        self._lbl_rut_cont.setProperty("rol", "detalle")
        self._lbl_datos    = QLabel()
        self._lbl_datos.setProperty("rol", "detalle")

        info_layout.addWidget(self._lbl_nombre)
        info_layout.addWidget(self._lbl_rut_cont)
        info_layout.addWidget(self._lbl_datos)
        layout.addWidget(self._frame_info)

        # ── Tabla hijos ──
        hijos_header = QHBoxLayout()
        lbl_hijos = QLabel("Hijos registrados")
        lbl_hijos.setProperty("rol", "titulo")
        self._lbl_n_hijos = QLabel("(0)")
        self._lbl_n_hijos.setProperty("rol", "detalle")
        hijos_header.addWidget(lbl_hijos)
        hijos_header.addWidget(self._lbl_n_hijos)
        hijos_header.addStretch()
        layout.addLayout(hijos_header)

        self._modelo_hijos = ModeloTablaBase(COLUMNAS_HIJOS)
        self._vista_hijos, self._proxy_hijos = crear_tabla_view(self._modelo_hijos)
        self._vista_hijos.setMaximumHeight(220)
        layout.addWidget(self._vista_hijos)

        # ── Botones hijos ──
        btn_hijos = QHBoxLayout()
        self._btn_agregar_hijo  = QPushButton("+ Agregar Hijo")
        self._btn_editar_hijo   = QPushButton("Editar Hijo")
        self._btn_editar_hijo.setProperty("estilo", "secundario")
        self._btn_archivar_hijo = QPushButton("Archivar Hijo")
        self._btn_archivar_hijo.setProperty("estilo", "peligro")

        self._btn_agregar_hijo.clicked.connect(self._on_agregar_hijo)
        self._btn_editar_hijo.clicked.connect(self._on_editar_hijo)
        self._btn_archivar_hijo.clicked.connect(self._on_archivar_hijo)

        btn_hijos.addWidget(self._btn_agregar_hijo)
        btn_hijos.addWidget(self._btn_editar_hijo)
        btn_hijos.addWidget(self._btn_archivar_hijo)
        btn_hijos.addStretch()
        layout.addLayout(btn_hijos)

        # ── Separador visual entre zona hijos y zona empleado ──
        separador = QFrame()
        separador.setFrameShape(QFrame.Shape.HLine)
        separador.setFrameShadow(QFrame.Shadow.Sunken)
        separador.setStyleSheet("color: #ccc; margin-top: 6px; margin-bottom: 2px;")
        layout.addWidget(separador)

        lbl_seccion_emp = QLabel("Acciones del empleado")
        lbl_seccion_emp.setStyleSheet(
            "color: #888; font-size: 11px; font-style: italic; padding-bottom: 2px;"
        )
        layout.addWidget(lbl_seccion_emp)

        # ── Botones empleado ──
        btn_emp = QHBoxLayout()
        self._btn_editar_emp = QPushButton("Editar Empleado")
        self._btn_editar_emp.setProperty("estilo", "secundario")
        self._btn_dar_baja   = QPushButton("Dar de Baja")
        self._btn_dar_baja.setProperty("estilo", "peligro")

        self._btn_editar_emp.clicked.connect(self._on_editar_empleado)
        self._btn_dar_baja.clicked.connect(self._on_dar_de_baja)

        btn_emp.addStretch()
        btn_emp.addWidget(self._btn_editar_emp)
        btn_emp.addSpacing(20)   # distancia extra entre Editar y Dar de Baja
        btn_emp.addWidget(self._btn_dar_baja)
        layout.addLayout(btn_emp)

        layout.addStretch()   # empuja todo el contenido hacia arriba
        return w

    # ── API pública ────────────────────────────────────────────────────────

    def mostrar(self, emp: EmpleadoActivoRead) -> None:
        self._emp_actual = emp
        self._lbl_nombre.setText(emp.nombre)
        self._lbl_rut_cont.setText(
            f"RUT: {rut_display(emp.rut)}   |   {contrato_display(emp.tipo_contrato)}"
        )
        self._lbl_datos.setText(
            f"Ingreso: {fecha_display(emp.fecha_inicio)}   |   "
            f"Salud: {emp.nombre_salud_display}   |   "
            f"Sexo: {sexo_compacto(emp.sexo)}   |   "
            f"{edad_display(emp.fecha_nac)}"
        )
        self._recargar_hijos()
        self._pila.setCurrentIndex(1)

    def limpiar(self) -> None:
        self._emp_actual = None
        self._pila.setCurrentIndex(0)

    # ── Hijos: cargar ──────────────────────────────────────────────────────

    def _recargar_hijos(self) -> None:
        if self._emp_actual is None:
            return
        match obtener_hijos_de_empleado(self._emp_actual.emp_id, self._conn):
            case Ok(hijos):
                self._modelo_hijos.recargar(hijos)
                self._lbl_n_hijos.setText(f"({len(hijos)})")
            case Err() as e:
                QMessageBox.warning(self, "Error", e.mensaje)

    def _hijo_seleccionado(self) -> HijoActivoRead | None:
        current = self._vista_hijos.selectionModel().currentIndex()
        if not current.isValid():
            return None
        fila = self._proxy_hijos.mapToSource(current).row()
        return self._modelo_hijos.dato(fila)

    # ── Hijos: acciones ────────────────────────────────────────────────────

    def _on_agregar_hijo(self) -> None:
        if self._emp_actual is None:
            return
        # Import aquí para evitar importación circular
        from bienstar.empleados.ui.dialogo_nuevo_hijo import DialogoNuevoHijo
        dlg = DialogoNuevoHijo(
            self._emp_actual.emp_id, self._emp_actual.nombre, self._conn, self
        )
        if dlg.exec():
            self._recargar_hijos()
            self.hijo_modificado.emit()

    def _on_editar_hijo(self) -> None:
        hijo = self._hijo_seleccionado()
        if hijo is None:
            QMessageBox.information(self, "Aviso", "Seleccione un hijo de la lista primero.")
            return
        from bienstar.empleados.ui.dialogo_editar_hijo import DialogoEditarHijo
        dlg = DialogoEditarHijo(hijo, self._conn, self)
        if dlg.exec():
            self._recargar_hijos()
            self.hijo_modificado.emit()

    def _on_archivar_hijo(self) -> None:
        hijo = self._hijo_seleccionado()
        if hijo is None:
            QMessageBox.information(self, "Aviso", "Seleccione un hijo de la lista primero.")
            return
        resp = QMessageBox.question(
            self,
            "Confirmar archivado",
            f"¿Está segura que desea archivar a {hijo.nombre}?\n\n"
            "El hijo quedará inactivo y ya no generará elegibilidad para regalos.\n"
            "Los registros históricos se conservan.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if resp != QMessageBox.StandardButton.Yes:
            return
        match archivar_hijo(hijo.hij_id, self._conn):
            case Ok(_):
                self._recargar_hijos()
                self.hijo_modificado.emit()
            case Err() as e:
                QMessageBox.warning(self, "No se puede archivar", e.mensaje)

    # ── Empleado: acciones ────────────────────────────────────────────────

    def _on_editar_empleado(self) -> None:
        if self._emp_actual is None:
            return
        from bienstar.empleados.ui.dialogo_editar_empleado import DialogoEditarEmpleado
        dlg = DialogoEditarEmpleado(self._emp_actual, self._conn, self)
        if dlg.exec():
            self.empleado_modificado.emit()

    def _on_dar_de_baja(self) -> None:
        if self._emp_actual is None:
            return
        resp = QMessageBox.question(
            self,
            "Confirmar baja",
            f"¿Está segura que desea dar de baja a {self._emp_actual.nombre}?\n\n"
            "El empleado quedará archivado y sus hijos dejarán de generar\n"
            "elegibilidad para regalos. El historial se conserva.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if resp != QMessageBox.StandardButton.Yes:
            return
        match dar_de_baja_empleado(
            self._emp_actual.emp_id, date.today().isoformat(), self._conn
        ):
            case Ok(_):
                self.limpiar()
                self.empleado_modificado.emit()
            case Err() as e:
                QMessageBox.warning(self, "No se puede dar de baja", e.mensaje)


# ─────────────────────────────────────────────────────────────────────────────
# Panel principal
# ─────────────────────────────────────────────────────────────────────────────

class PanelEmpleados(QWidget):
    """
    Vista principal del módulo Empleados e Hijos.
    Contiene la barra de herramientas, el QSplitter y conecta todo.
    """

    def __init__(self, conn: sqlite3.Connection, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._conn = conn
        self._setup_ui()
        self._cargar_empleados()

    # ── Construcción ──────────────────────────────────────────────────────

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        # ── Splitter ──
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Izquierda: barra de herramientas + tabla de empleados
        izq = QWidget()
        izq_layout = QVBoxLayout(izq)
        izq_layout.setContentsMargins(0, 0, 0, 0)
        izq_layout.setSpacing(4)

        # Barra superior (dentro del panel izquierdo para no expandirse con la ventana)
        toolbar = QHBoxLayout()
        self._btn_nuevo = QPushButton("+ Nuevo Empleado")
        self._btn_nuevo.clicked.connect(self._on_nuevo_empleado)

        self._input_busqueda = QLineEdit()
        self._input_busqueda.setPlaceholderText("🔍 Buscar por nombre o RUT...")
        self._input_busqueda.setProperty("rol", "busqueda")
        self._input_busqueda.setClearButtonEnabled(True)
        self._input_busqueda.textChanged.connect(self._on_busqueda)

        self._lbl_total = QLabel("0 empleados")
        self._lbl_total.setProperty("rol", "detalle")
        self._lbl_total.setStyleSheet("color: #555; font-size: 12px;")

        toolbar.addWidget(self._btn_nuevo)
        toolbar.addSpacing(6)
        toolbar.addWidget(self._input_busqueda, 1)   # stretch=1: ocupa el espacio restante
        toolbar.addWidget(self._lbl_total)
        izq_layout.addLayout(toolbar)

        self._modelo_empleados = ModeloTablaBase(COLUMNAS_EMPLEADOS)
        self._vista_empleados, self._proxy_empleados = crear_tabla_view(
            self._modelo_empleados
        )
        self._vista_empleados.selectionModel().currentRowChanged.connect(
            self._on_empleado_seleccionado
        )
        self._vista_empleados.doubleClicked.connect(self._on_doble_click_empleado)

        izq_layout.addWidget(self._vista_empleados)
        splitter.addWidget(izq)

        # Derecha: panel detalle
        self._panel_detalle = _PanelDetalle(self._conn)
        self._panel_detalle.hijo_modificado.connect(self._on_hijo_modificado)
        self._panel_detalle.empleado_modificado.connect(self._cargar_empleados)
        splitter.addWidget(self._panel_detalle)

        splitter.setSizes([380, 580])
        splitter.setChildrenCollapsible(False)

        root.addWidget(splitter)

    # ── Carga de datos ─────────────────────────────────────────────────────

    def _cargar_empleados(self) -> None:
        try:
            empleados = listar_empleados_activos(self._conn)
        except Exception as e:
            QMessageBox.critical(
                self, "Error de base de datos",
                f"No se pudieron cargar los empleados:\n{e}"
            )
            return
        self._modelo_empleados.recargar(empleados)
        n = self._modelo_empleados.total_filas()
        self._lbl_total.setText(f"{n} empleado{'s' if n != 1 else ''}")
        # Limpiar panel derecho al recargar
        self._panel_detalle.limpiar()

    # ── Eventos de selección / doble clic ─────────────────────────────────

    def _on_empleado_seleccionado(self, current, previous) -> None:
        if not current.isValid():
            self._panel_detalle.limpiar()
            return
        fila = self._proxy_empleados.mapToSource(current).row()
        emp = self._modelo_empleados.dato(fila)
        self._panel_detalle.mostrar(emp)

    def _on_doble_click_empleado(self, index) -> None:
        """Doble clic → abrir diálogo de edición."""
        fila = self._proxy_empleados.mapToSource(index).row()
        emp = self._modelo_empleados.dato(fila)
        from bienstar.empleados.ui.dialogo_editar_empleado import DialogoEditarEmpleado
        dlg = DialogoEditarEmpleado(emp, self._conn, self)
        if dlg.exec():
            self._cargar_empleados()

    # ── Eventos de barra de herramientas ──────────────────────────────────

    def _on_nuevo_empleado(self) -> None:
        from bienstar.empleados.ui.dialogo_nuevo_empleado import DialogoNuevoEmpleado
        dlg = DialogoNuevoEmpleado(self._conn, self)
        if dlg.exec():
            self._cargar_empleados()

    def _on_busqueda(self, texto: str) -> None:
        self._proxy_empleados.setFilterFixedString(texto)
        self._proxy_empleados.setFilterKeyColumn(-1)  # buscar en todas las columnas

    def _on_hijo_modificado(self) -> None:
        """El panel detalle reporta que un hijo fue modificado — actualizar contador."""
        # La tabla de hijos ya se recargó en _PanelDetalle; aquí solo actualizamos
        # el label si fuera necesario. Por ahora no se requiere acción adicional.
        pass
