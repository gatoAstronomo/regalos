# ui/styles.py — Hoja de estilos global del sistema
#
# Paleta municipal:
#   Azul  #1F4E79 — headers, botones primarios, título
#   Verde #70AD47 — campo válido
#   Rojo  #C00000 — campo inválido, botón de baja/archivado
#   Gris  #F5F5F5 — filas alternas en tablas

AZUL_MUNICIPAL  = "#1F4E79"
AZUL_HOVER      = "#2E75B6"
VERDE_OK        = "#70AD47"
ROJO_ERROR      = "#C00000"
AMARILLO_ALERTA = "#FFEB9C"
GRIS_FILA_PAR   = "#F5F5F5"

QSS_GLOBAL = """
/* ── Ventana principal ───────────────────────────────────────── */
QMainWindow, QDialog {
    background-color: #FFFFFF;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 13px;
}

/* ── Tabs ────────────────────────────────────────────────────── */
QTabWidget::pane {
    border: 1px solid #DDDDDD;
    top: -1px;
}
QTabBar::tab {
    background: #F0F0F0;
    color: #333333;
    padding: 8px 20px;
    border: 1px solid #CCCCCC;
    border-bottom: none;
    border-radius: 3px 3px 0 0;
    margin-right: 2px;
}
QTabBar::tab:selected {
    background: #1F4E79;
    color: #FFFFFF;
    font-weight: bold;
    border-color: #1F4E79;
}
QTabBar::tab:hover:!selected {
    background: #E0EBFF;
}

/* ── Botones ─────────────────────────────────────────────────── */
QPushButton {
    background-color: #1F4E79;
    color: #FFFFFF;
    border: none;
    border-radius: 4px;
    padding: 6px 16px;
    font-size: 13px;
    font-weight: bold;
    min-height: 28px;
}
QPushButton:hover {
    background-color: #2E75B6;
}
QPushButton:pressed {
    background-color: #17375E;
}
QPushButton:disabled {
    background-color: #AAAAAA;
}
QPushButton[estilo="secundario"] {
    background-color: #FFFFFF;
    color: #1F4E79;
    border: 1px solid #1F4E79;
}
QPushButton[estilo="secundario"]:hover {
    background-color: #EAF2FF;
}
QPushButton[estilo="peligro"] {
    background-color: #C00000;
}
QPushButton[estilo="peligro"]:hover {
    background-color: #E00000;
}

/* ── Campos de texto ─────────────────────────────────────────── */
QLineEdit {
    border: 1px solid #AAAAAA;
    border-radius: 3px;
    padding: 5px 8px;
    font-size: 13px;
    min-height: 26px;
}
QLineEdit:focus {
    border: 1px solid #2E75B6;
    outline: none;
}
QLineEdit:read-only {
    background-color: #F8F8F8;
    color: #666666;
}

/* ── ComboBox ────────────────────────────────────────────────── */
QComboBox {
    border: 1px solid #AAAAAA;
    border-radius: 3px;
    padding: 4px 8px;
    font-size: 13px;
    min-height: 26px;
    background-color: #FFFFFF;
}
QComboBox:focus {
    border: 1px solid #2E75B6;
}
QComboBox::drop-down {
    border: none;
    width: 24px;
}

/* ── DateEdit ────────────────────────────────────────────────── */
QDateEdit {
    border: 1px solid #AAAAAA;
    border-radius: 3px;
    padding: 4px 8px;
    font-size: 13px;
    min-height: 26px;
    background-color: #FFFFFF;
}
QDateEdit:focus {
    border: 1px solid #2E75B6;
}

/* ── Tabla / QTableView ──────────────────────────────────────── */
QTableView {
    gridline-color: transparent;
    selection-background-color: #BDD7EE;
    selection-color: #000000;
    font-size: 13px;
    border: 1px solid #DDDDDD;
    border-radius: 2px;
    alternate-background-color: #F5F5F5;
}
QTableView:focus {
    border: 1px solid #2E75B6;
}
QHeaderView::section {
    background-color: #1F4E79;
    color: #FFFFFF;
    padding: 6px 8px;
    font-weight: bold;
    font-size: 13px;
    border: none;
    border-right: 1px solid #2E75B6;
}
QHeaderView::section:hover {
    background-color: #2E75B6;
}
QHeaderView::section:last {
    border-right: none;
}

/* ── Labels de título ────────────────────────────────────────── */
QLabel[rol="titulo"] {
    font-size: 15px;
    font-weight: bold;
    color: #1F4E79;
}
QLabel[rol="error"] {
    color: #C00000;
    font-size: 11px;
}
QLabel[rol="detalle"] {
    color: #444444;
    font-size: 13px;
}

/* ── Splitter ────────────────────────────────────────────────── */
QSplitter::handle {
    background-color: #DDDDDD;
}
QSplitter::handle:horizontal {
    width: 2px;
}

/* ── Frame de detalle ────────────────────────────────────────── */
QFrame[rol="detalle"] {
    border: 1px solid #DDDDDD;
    border-radius: 4px;
    background-color: #FAFAFA;
    padding: 8px;
}

/* ── Búsqueda ────────────────────────────────────────────────── */
QLineEdit[rol="busqueda"] {
    border: 1px solid #AAAAAA;
    border-radius: 14px;
    padding: 5px 12px;
    min-width: 200px;
}
"""
