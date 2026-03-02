# ui/widgets/tabla_base.py — Tabla genérica con ordenamiento tipo Excel
#
# ModeloTablaBase: QAbstractTableModel genérico que envuelve list[Any Read model].
# Cada columna se define con un ColumnaTabla que incluye el extractor de texto.
# Se usa siempre junto a QSortFilterProxyModel para ordenamiento por cabecera.
#
# Patrón de uso:
#
#   COLUMNAS = [
#       ColumnaTabla("RUT",    120, lambda e: rut_display(e.rut)),
#       ColumnaTabla("Nombre", 280, lambda e: e.nombre),
#   ]
#   modelo = ModeloTablaBase(COLUMNAS)
#   vista, proxy = crear_tabla_view(modelo)
#   # Al hacer clic en cabecera → orden automático (QSortFilterProxyModel)
#   # Para obtener el Read model de la fila seleccionada:
#   #   fila_fuente = proxy.mapToSource(current).row()
#   #   item = modelo.dato(fila_fuente)
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from PyQt6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QSortFilterProxyModel,
    Qt,
)
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import QHeaderView, QTableView


# ─────────────────────────────────────────────────────────────────────────────
# Definición de columna
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class ColumnaTabla:
    """
    Define una columna en ModeloTablaBase.

    Atributos:
        encabezado  — texto del header (QHeaderView)
        ancho       — ancho inicial en píxeles
        extractor   — función que recibe el Read model y retorna el string de display
        alineacion  — alineación del contenido de la celda
    """
    encabezado: str
    ancho:      int
    extractor:  Callable[[Any], str]
    alineacion: Qt.AlignmentFlag = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter


# ─────────────────────────────────────────────────────────────────────────────
# Modelo
# ─────────────────────────────────────────────────────────────────────────────

class ModeloTablaBase(QAbstractTableModel):
    """
    Modelo genérico para cualquier list[Read model].

    No sabe nada del dominio — todo el conocimiento de qué mostrar
    está en los ColumnaTabla que se le pasan al construirlo.
    El proxy (QSortFilterProxyModel) agregado por crear_tabla_view()
    provee ordenamiento por clic en cabecera y filtrado por texto.
    """

    def __init__(
        self,
        columnas: list[ColumnaTabla],
        datos:    list[Any] | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._columnas: list[ColumnaTabla] = columnas
        self._datos:    list[Any]          = datos or []

    # ── Interfaz QAbstractTableModel ──────────────────────────────────────

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: B008
        return 0 if parent.isValid() else len(self._datos)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: B008
        return 0 if parent.isValid() else len(self._columnas)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid():
            return None
        row, col = index.row(), index.column()
        if row >= len(self._datos) or col >= len(self._columnas):
            return None

        if role == Qt.ItemDataRole.DisplayRole:
            try:
                return self._columnas[col].extractor(self._datos[row])
            except Exception:
                return ""

        if role == Qt.ItemDataRole.TextAlignmentRole:
            return int(self._columnas[col].alineacion)

        return None

    def headerData(
        self,
        section:     int,
        orientation: Qt.Orientation,
        role:        int = Qt.ItemDataRole.DisplayRole,
    ) -> Any:
        if (
            orientation == Qt.Orientation.Horizontal
            and role == Qt.ItemDataRole.DisplayRole
            and 0 <= section < len(self._columnas)
        ):
            return self._columnas[section].encabezado
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.FontRole:
            f = QFont()
            f.setBold(True)
            return f
        return None

    # ── API pública ────────────────────────────────────────────────────────

    def dato(self, fila: int) -> Any:
        """
        Retorna el Read model original de ``fila`` (índice en el modelo fuente,
        NO en el proxy).  Convertir siempre antes de llamar:
            fila_fuente = proxy.mapToSource(proxy_index).row()
        """
        return self._datos[fila]

    def recargar(self, datos: list[Any]) -> None:
        """
        Reemplaza todos los datos y emite reset para que la vista se refresque.
        Preserva la selección automáticamente (la vista pierde el índice, pero
        eso es el comportamiento esperado tras una recarga completa).
        """
        self.beginResetModel()
        self._datos = list(datos)
        self.endResetModel()

    def total_filas(self) -> int:
        """Total de items en el modelo fuente (sin filtros del proxy)."""
        return len(self._datos)


# ─────────────────────────────────────────────────────────────────────────────
# Factory: QTableView preconfigurado
# ─────────────────────────────────────────────────────────────────────────────

def crear_tabla_view(
    modelo:           ModeloTablaBase,
    seleccion_simple: bool = True,
) -> tuple[QTableView, QSortFilterProxyModel]:
    """
    Crea un QTableView listo para usar con:
        - QSortFilterProxyModel para ordenamiento por clic en cabecera
        - Selección por fila completa
        - Sin edición
        - Cabeceras verticales ocultas (sin números de fila)
        - Anchos iniciales desde ColumnaTabla.ancho

    Retorna (view, proxy).

    Para obtener el dato al seleccionar una fila:
        fila_fuente = proxy.mapToSource(current).row()
        item = modelo.dato(fila_fuente)
    """
    proxy = QSortFilterProxyModel()
    proxy.setSourceModel(modelo)
    proxy.setSortCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
    proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)

    view = QTableView()
    view.setModel(proxy)
    view.setSortingEnabled(True)
    view.setAlternatingRowColors(True)

    if seleccion_simple:
        view.setSelectionMode(QTableView.SelectionMode.SingleSelection)
    else:
        view.setSelectionMode(QTableView.SelectionMode.ExtendedSelection)

    view.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
    view.setEditTriggers(QTableView.EditTrigger.NoEditTriggers)
    view.verticalHeader().hide()
    view.setShowGrid(False)

    header = view.horizontalHeader()
    header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    header.setStretchLastSection(True)
    header.setHighlightSections(False)

    # Aplicar anchos iniciales
    for i, col in enumerate(modelo._columnas):
        view.setColumnWidth(i, col.ancho)

    return view, proxy
