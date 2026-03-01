# =============================================================================
# TEST 04 — Visualización de datos en grillas PyQt6
# Prueba: QTableView + modelo pandas, ordenamiento, filtros,
#         comportamiento de la grilla en modo headless (offscreen)
# =============================================================================
import os
import pytest
import pandas as pd
import sqlite3

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import (
    QApplication, QTableView, QWidget, QVBoxLayout,
    QLineEdit, QLabel, QHeaderView
)
from PyQt6.QtCore import (
    Qt, QAbstractTableModel, QModelIndex, QSortFilterProxyModel
)
from PyQt6.QtGui import QColor


# =============================================================================
# Modelo reutilizable: PandasTableModel
# Este es el modelo central que usará el sistema real.
# =============================================================================
class PandasTableModel(QAbstractTableModel):
    """
    Modelo Qt que envuelve un DataFrame de pandas.
    Permite mostrar DataFrames en QTableView con soporte de
    edición, colores por fila y ordenamiento.
    """

    def __init__(self, dataframe: pd.DataFrame, parent=None):
        super().__init__(parent)
        self._df = dataframe.copy()

    # --- Métodos obligatorios de QAbstractTableModel ---

    def rowCount(self, parent=QModelIndex()):
        return len(self._df)

    def columnCount(self, parent=QModelIndex()):
        return len(self._df.columns)

    def data(self, index: QModelIndex, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None

        row = index.row()
        col = index.column()
        value = self._df.iloc[row, col]

        if role == Qt.ItemDataRole.DisplayRole:
            if pd.isna(value):
                return "—"
            return str(value)

        if role == Qt.ItemDataRole.TextAlignmentRole:
            # Alinear números a la derecha
            if isinstance(value, (int, float)) and not pd.isna(value):
                return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            return Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter

        if role == Qt.ItemDataRole.BackgroundRole:
            # Colorear filas según estado de entrega (si existe la columna)
            if "entregado" in self._df.columns:
                estado = self._df.iloc[row]["entregado"]
                if estado == 1:
                    return QColor("#d4edda")  # verde claro → entregado
                else:
                    return QColor("#fff3cd")  # amarillo → pendiente
            return None

        return None

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            return str(self._df.columns[section])
        return str(section + 1)

    def update_dataframe(self, new_df: pd.DataFrame):
        """Reemplaza el DataFrame y notifica a la vista."""
        self.beginResetModel()
        self._df = new_df.copy()
        self.endResetModel()


# =============================================================================
# Tests
# =============================================================================
@pytest.fixture
def df_regalos(db_file):
    with sqlite3.connect(db_file) as conn:
        return pd.read_sql_query("""
            SELECT
                e.nombre || ' ' || e.apellido_p AS empleado,
                e.departamento,
                h.nombre   AS hijo,
                r.valor,
                r.entregado,
                r.fecha_entrega
            FROM regalos r
            JOIN hijos     h ON h.id     = r.hijo_id
            JOIN empleados e ON e.id     = h.empleado_id
            WHERE r.periodo_id = 1
        """, conn)


class TestPandasTableModel:

    def test_model_row_count(self, qapp, df_regalos):
        model = PandasTableModel(df_regalos)
        assert model.rowCount() == len(df_regalos)

    def test_model_column_count(self, qapp, df_regalos):
        model = PandasTableModel(df_regalos)
        assert model.columnCount() == len(df_regalos.columns)

    def test_model_header_data(self, qapp, df_regalos):
        model = PandasTableModel(df_regalos)
        # Primera columna debe ser "empleado"
        header = model.headerData(0, Qt.Orientation.Horizontal)
        assert header == "empleado"

    def test_model_data_display(self, qapp, df_regalos):
        model = PandasTableModel(df_regalos)
        # El primer registro debe tener datos en la primera columna
        idx = model.index(0, 0)
        value = model.data(idx, Qt.ItemDataRole.DisplayRole)
        assert isinstance(value, str)
        assert len(value) > 0

    def test_model_nan_muestra_guion(self, qapp, df_regalos):
        """NaN debe mostrarse como '—' en la grilla."""
        model = PandasTableModel(df_regalos)
        # La columna fecha_entrega tiene NULL para los pendientes
        col_idx = list(df_regalos.columns).index("fecha_entrega")
        for row in range(model.rowCount()):
            idx = model.index(row, col_idx)
            val = model.data(idx, Qt.ItemDataRole.DisplayRole)
            assert val != "nan", "NaN no debe mostrarse como 'nan', usar '—'"

    def test_model_background_color_por_estado(self, qapp, df_regalos):
        """Filas deben tener color según estado de entrega."""
        model = PandasTableModel(df_regalos)
        col = 0
        colores_obtenidos = set()
        for row in range(model.rowCount()):
            idx = model.index(row, col)
            color = model.data(idx, Qt.ItemDataRole.BackgroundRole)
            if color is not None:
                colores_obtenidos.add(color.name())

        # Debe haber al menos dos colores (entregados y pendientes)
        assert len(colores_obtenidos) >= 2, \
            f"Se esperaban ≥2 colores, solo se encontraron: {colores_obtenidos}"

    def test_model_update_dataframe(self, qapp, df_regalos):
        """update_dataframe debe refrescar el modelo sin errores."""
        model = PandasTableModel(df_regalos)
        df_filtrado = df_regalos[df_regalos["entregado"] == 1]
        model.update_dataframe(df_filtrado)
        assert model.rowCount() == len(df_filtrado)


class TestQTableViewConModelo:

    def test_tableview_instancia(self, qapp, df_regalos):
        """QTableView debe crearse y aceptar el modelo sin errores."""
        model = PandasTableModel(df_regalos)
        view = QTableView()
        view.setModel(model)
        assert view.model() is not None
        assert view.model().rowCount() == len(df_regalos)

    def test_tableview_resize_columns(self, qapp, df_regalos):
        """ResizeToContents no debe lanzar excepciones."""
        model = PandasTableModel(df_regalos)
        view = QTableView()
        view.setModel(model)
        header = view.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        # Si no lanza excepción, el test pasa
        assert header is not None

    def test_proxy_model_filtro_texto(self, qapp, df_regalos):
        """
        QSortFilterProxyModel permite filtrar la grilla por texto.
        Este es el mecanismo del buscador en la UI del sistema.
        """
        source_model = PandasTableModel(df_regalos)
        proxy = QSortFilterProxyModel()
        proxy.setSourceModel(source_model)
        proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)

        # Sin filtro: todos los registros
        proxy.setFilterFixedString("")
        assert proxy.rowCount() == len(df_regalos)

        # Filtrar por "González" en cualquier columna
        proxy.setFilterKeyColumn(-1)  # -1 = buscar en todas las columnas
        proxy.setFilterFixedString("González")
        gonzalez_count = proxy.rowCount()
        assert gonzalez_count >= 1, "Debe haber al menos 1 registro con 'González'"
        assert gonzalez_count < len(df_regalos), "El filtro debe reducir los resultados"

    def test_proxy_model_ordenamiento(self, qapp, df_regalos):
        """QSortFilterProxyModel debe ordenar por columna sin errores."""
        source_model = PandasTableModel(df_regalos)
        proxy = QSortFilterProxyModel()
        proxy.setSourceModel(source_model)

        # Ordenar por columna "valor" (índice 3) ascendente
        proxy.sort(3, Qt.SortOrder.AscendingOrder)
        assert proxy.rowCount() == len(df_regalos)

        # Obtener valores ordenados
        valores = []
        col_idx = list(df_regalos.columns).index("valor")
        for row in range(proxy.rowCount()):
            source_row = proxy.mapToSource(proxy.index(row, col_idx)).row()
            val_str = source_model.data(
                source_model.index(source_row, col_idx),
                Qt.ItemDataRole.DisplayRole
            )
            try:
                valores.append(float(val_str))
            except (ValueError, TypeError):
                pass

        assert valores == sorted(valores), "Los valores deben estar ordenados ascendentemente"