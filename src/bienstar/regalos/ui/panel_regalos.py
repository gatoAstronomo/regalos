# regalos/ui/panel_regalos.py — Vista principal del módulo Regalos
#
# Diseño (plan_ui.md — Fase 2):
#
#   ┌── Año: [2026▲▼]  [🔍 Buscar...]        [N hijos elegibles] ──┐
#   ├──────────────────────────────────────────────────────────────┤
#   │  Empleado │ Hijo │ Edad │ Estado │ Descripción │ Monto │ ... │
#   │ (tabla con colores por estado)                               │
#   ├──────────────────────────────────────────────────────────────┤
#   │  [Planificar Regalo]  [Registrar Compra]  [Registrar Entrega]│
#   └──────────────────────────────────────────────────────────────┘
#
# UC-06: Vista hijos elegibles con estado de su regalo
# UC-07: Planificar → DialogoPlanificarRegalo
# UC-08: Registrar Compra → DialogoRegistrarCompra
# UC-09: Registrar Entrega → DialogoRegistrarEntrega
# UC-10: Tabla filtrada por año (el año selector controla la vista)
# UC-11: Editar compra/entrega → mismo dialog (idempotente en servicio)
from __future__ import annotations

import sqlite3
from datetime import date

from PyQt6.QtCore import Qt, QSortFilterProxyModel
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from bienstar.core.formato import fecha_display, rut_display
from bienstar.regalos.services import obtener_vista_regalos_año
from bienstar.regalos.ui.dialogo_planificar import DialogoPlanificarRegalo
from bienstar.regalos.ui.dialogo_compra import DialogoRegistrarCompra
from bienstar.regalos.ui.dialogo_entrega import DialogoRegistrarEntrega
from bienstar.ui.widgets.tabla_base import ColumnaTabla, ModeloTablaBase, crear_tabla_view


# ─────────────────────────────────────────────────────────────────────────────
# Helper: estado semántico desde fila de la vista combinada
# ─────────────────────────────────────────────────────────────────────────────

def _estado_desde_fila(row: sqlite3.Row) -> str:
    """
    Calcula el estado del regalo a partir de los campos reg_* del row.
    Espeja la lógica de RegaloRead.estado (models.py).
    """
    if row["reg_año"] is None:
        return "Sin regalo"
    if row["reg_firma_recibida"]:
        return "Firmado"
    if row["reg_entregado"]:
        return "Entregado"
    if row["reg_fecha_compra"]:
        return "Comprado"
    return "Planificado"


# Colores por estado (fondo de fila muy suave, no interfiere con lectura)
_COLORES_ESTADO: dict[str, QColor] = {
    "Sin regalo": QColor(245, 245, 245),     # gris muy claro
    "Planificado": QColor(255, 249, 196),    # amarillo suave
    "Comprado":   QColor(187, 222, 251),     # azul claro
    "Entregado":  QColor(225, 190, 231),     # lila claro
    "Firmado":    QColor(200, 230, 201),     # verde suave
}

# ─────────────────────────────────────────────────────────────────────────────
# Columnas de la tabla de regalos
# ─────────────────────────────────────────────────────────────────────────────

def _fmt_monto(row: sqlite3.Row) -> str:
    m = row["reg_monto"]
    return f"${m:,}".replace(",", ".") if m is not None else "—"


def _fmt_fecha(iso_str: str | None) -> str:
    """Convierte string ISO o None a display DD/MM/AAAA / '—'."""
    if not iso_str:
        return "—"
    return fecha_display(date.fromisoformat(iso_str))


COLUMNAS_REGALOS: list[ColumnaTabla] = [
    ColumnaTabla("Empleado",    220, lambda r: r["nombre_empleado"] or ""),
    ColumnaTabla("Hijo",        200, lambda r: r["per_nombre"] or ""),
    ColumnaTabla("Edad",         60,
                 lambda r: str(r["edad_en_año_regalo"]),
                 Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter),
    ColumnaTabla("Estado",      105,
                 _estado_desde_fila,
                 Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter),
    ColumnaTabla("Descripción", 210, lambda r: r["reg_descripcion"] or "—"),
    ColumnaTabla("Monto",       100,
                 _fmt_monto,
                 Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
    ColumnaTabla("F. Compra",   110,
                 lambda r: _fmt_fecha(r["reg_fecha_compra"]),
                 Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter),
    ColumnaTabla("F. Entrega",  110,
                 lambda r: _fmt_fecha(r["reg_fecha_entrega"]),
                 Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter),
    ColumnaTabla("Firma",        55,
                 lambda r: "✓" if r["reg_firma_recibida"] else "—",
                 Qt.AlignmentFlag.AlignCenter | Qt.AlignmentFlag.AlignVCenter),
]

# Índice de la columna "Estado" (para colorear fila completa)
_COL_ESTADO = 3


# ─────────────────────────────────────────────────────────────────────────────
# Modelo con color por estado
# ─────────────────────────────────────────────────────────────────────────────

class _ModeloRegalos(ModeloTablaBase):
    """
    Extiende ModeloTablaBase añadiendo color de fondo por estado de regalo.
    """

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.BackgroundRole:
            if not index.isValid() or index.row() >= len(self._datos):
                return None
            row = self._datos[index.row()]
            return _COLORES_ESTADO.get(_estado_desde_fila(row))
        return super().data(index, role)


# ─────────────────────────────────────────────────────────────────────────────
# Panel principal
# ─────────────────────────────────────────────────────────────────────────────

class PanelRegalos(QWidget):
    """
    Panel del módulo Regalos: UC-06 a UC-11.

    Recibe la conexión ya configurada desde VentanaPrincipal.
    """

    def __init__(self, conn: sqlite3.Connection, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._conn = conn
        self._setup_ui()
        self._cargar()

    # ── Construcción ──────────────────────────────────────────────────────

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(8)

        # ── Toolbar ──────────────────────────────────────────────────────
        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        lbl_año = QLabel("Año:")
        lbl_año.setStyleSheet("font-weight: bold;")
        toolbar.addWidget(lbl_año)

        self._spin_año = QSpinBox()
        self._spin_año.setMinimum(2020)
        self._spin_año.setMaximum(2100)
        self._spin_año.setValue(date.today().year)
        self._spin_año.setFixedWidth(80)
        self._spin_año.valueChanged.connect(self._cargar)
        toolbar.addWidget(self._spin_año)

        toolbar.addSpacing(12)

        self._buscar = QLineEdit()
        self._buscar.setPlaceholderText("🔍  Buscar por empleado, hijo o estado...")
        toolbar.addWidget(self._buscar, stretch=1)

        toolbar.addSpacing(12)

        self._lbl_count = QLabel("0 hijos elegibles")
        self._lbl_count.setStyleSheet("color: #555; font-size: 12px;")
        toolbar.addWidget(self._lbl_count)

        toolbar.addSpacing(12)

        btn_excel = QPushButton("📊 Exportar Excel")
        btn_excel.setProperty("estilo", "secundario")
        btn_excel.clicked.connect(self._on_exportar_excel)
        toolbar.addWidget(btn_excel)

        root.addLayout(toolbar)

        # ── Tabla ─────────────────────────────────────────────────────────
        self._modelo = _ModeloRegalos(COLUMNAS_REGALOS)
        self._vista, self._proxy = crear_tabla_view(self._modelo)

        # Filtro en todas las columnas
        self._proxy.setFilterKeyColumn(-1)
        self._buscar.textChanged.connect(self._proxy.setFilterFixedString)

        self._vista.selectionModel().currentRowChanged.connect(
            self._on_seleccion_cambiada
        )

        root.addWidget(self._vista, stretch=1)

        # ── Botones de acción ─────────────────────────────────────────────
        acciones = QHBoxLayout()
        acciones.setSpacing(8)

        self._btn_planificar = QPushButton("Planificar Regalo")
        self._btn_compra     = QPushButton("Registrar Compra")
        self._btn_entrega    = QPushButton("Registrar Entrega")
        self._btn_compra.setProperty("estilo", "secundario")
        self._btn_entrega.setProperty("estilo", "secundario")

        self._btn_planificar.setEnabled(False)
        self._btn_compra.setEnabled(False)
        self._btn_entrega.setEnabled(False)

        self._btn_planificar.clicked.connect(self._on_planificar)
        self._btn_compra.clicked.connect(self._on_registrar_compra)
        self._btn_entrega.clicked.connect(self._on_registrar_entrega)

        acciones.addWidget(self._btn_planificar)
        acciones.addWidget(self._btn_compra)
        acciones.addWidget(self._btn_entrega)
        acciones.addStretch()

        root.addLayout(acciones)

    # ── Carga de datos ────────────────────────────────────────────────────

    def _cargar(self) -> None:
        """Recarga la tabla para el año seleccionado."""
        año = self._spin_año.value()
        filas = obtener_vista_regalos_año(self._conn, año)
        self._modelo.recargar(filas)
        n = self._modelo.total_filas()
        self._lbl_count.setText(f"{n} hijo{'s' if n != 1 else ''} elegible{'s' if n != 1 else ''}")
        self._actualizar_botones(None)

    # ── Selección ─────────────────────────────────────────────────────────

    def _fila_seleccionada(self) -> "sqlite3.Row | None":
        """
        Devuelve el sqlite3.Row de la fila actualmente seleccionada,
        o None si no hay selección.
        """
        idx = self._vista.selectionModel().currentIndex()
        if not idx.isValid():
            return None
        fila_fuente = self._proxy.mapToSource(idx).row()
        if fila_fuente < 0:
            return None
        return self._modelo.dato(fila_fuente)

    def _on_seleccion_cambiada(self) -> None:
        self._actualizar_botones(self._fila_seleccionada())

    def _actualizar_botones(self, fila: "sqlite3.Row | None") -> None:
        if fila is None:
            self._btn_planificar.setEnabled(False)
            self._btn_compra.setEnabled(False)
            self._btn_entrega.setEnabled(False)
            return

        tiene_regalo = fila["reg_año"] is not None
        self._btn_planificar.setEnabled(not tiene_regalo)
        self._btn_compra.setEnabled(tiene_regalo)
        self._btn_entrega.setEnabled(tiene_regalo)

    # ── Acciones ──────────────────────────────────────────────────────────

    def _on_planificar(self) -> None:
        fila = self._fila_seleccionada()
        if fila is None:
            return
        dlg = DialogoPlanificarRegalo(
            conn=self._conn,
            hij_id=fila["hij_id"],
            año=self._spin_año.value(),
            nombre_hijo=fila["per_nombre"],
            nombre_empleado=fila["nombre_empleado"],
            parent=self,
        )
        if dlg.exec():
            self._cargar()

    def _on_registrar_compra(self) -> None:
        fila = self._fila_seleccionada()
        if fila is None:
            return
        dlg = DialogoRegistrarCompra(
            conn=self._conn,
            hij_id=fila["hij_id"],
            año=self._spin_año.value(),
            nombre_hijo=fila["per_nombre"],
            nombre_empleado=fila["nombre_empleado"],
            fila_regalo=fila,
            parent=self,
        )
        if dlg.exec():
            self._cargar()

    def _on_registrar_entrega(self) -> None:
        fila = self._fila_seleccionada()
        if fila is None:
            return
        dlg = DialogoRegistrarEntrega(
            conn=self._conn,
            hij_id=fila["hij_id"],
            año=self._spin_año.value(),
            nombre_hijo=fila["per_nombre"],
            nombre_empleado=fila["nombre_empleado"],
            fila_regalo=fila,
            parent=self,
        )
        if dlg.exec():
            self._cargar()

    def _on_exportar_excel(self) -> None:
        """UC-14: Exporta planilla completa de hijos (todos, con columna elegible)."""
        año = self._spin_año.value()
        ruta, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar planilla de hijos",
            f"hijos_elegibles_{año}.xlsx",
            "Planilla Excel (*.xlsx)",
        )
        if not ruta:
            return
        try:
            from bienstar.reportes.services import hijos_para_planilla
            from bienstar.reportes.excel import exportar_planilla_hijos
            filas = hijos_para_planilla(self._conn, año)
            exportar_planilla_hijos(filas, año, ruta)
            QMessageBox.information(
                self,
                "Exportación exitosa",
                f"Planilla guardada en:\n{ruta}",
            )
        except Exception as e:
            QMessageBox.critical(
                self,
                "Error al exportar",
                f"No se pudo guardar el archivo:\n{e}",
            )
