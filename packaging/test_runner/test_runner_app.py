# =============================================================================
# test_runner_app.py
# Aplicación PyQt6 standalone que ejecuta la suite de tests del stack
# y muestra resultados en tiempo real con exportación a Excel.
#
# Ubicación en el proyecto:
#   packaging/test_runner/test_runner_app.py
#
# Uso desarrollo (Arch Linux):
#   cd proyecto/
#   python packaging/test_runner/test_runner_app.py
#
# Uso producción (Windows .exe):
#   SistemaRegalos_TestRunner.exe   ← doble clic
# =============================================================================

import io
import sys
import os
import platform
import tempfile
import sqlite3
import traceback
from pathlib import Path
from datetime import datetime

from pytestqt import plugin

# =============================================================================
# RESOLUCIÓN DE RUTAS — fuente de verdad única
# =============================================================================
#
# Estructura real del proyecto:
#   proyecto/                          ← PROJECT_ROOT
#   ├── packaging/
#   │   └── test_runner/
#   │       └── test_runner_app.py     ← __file__ (este archivo)
#   └── src/
#       └── tests/
#           └── compatibility/         ← TESTS_DIR
#
# Conteo de niveles desde __file__:
#   .parent           → packaging/test_runner/
#   .parent.parent    → packaging/
#   .parent.parent.parent → proyecto/   ← PROJECT_ROOT

FROZEN = getattr(sys, "frozen", False)

if FROZEN:
    # ── Modo bundle PyInstaller (.exe) ────────────────────────────────────────
    # sys._MEIPASS: directorio temporal donde PyInstaller extrae los archivos.
    # El .spec declara: (str(COMPATIBILITY_TESTS_DIR / "*.py"), "tests")
    # → los tests quedan en BUNDLE_DIR / "tests" / "*.py" (sin subdirectorio)
    BUNDLE_DIR   = Path(sys._MEIPASS)
    PROJECT_ROOT = Path(sys.executable).parent   # carpeta del .exe
    TESTS_DIR    = BUNDLE_DIR / "tests"          # donde spec empaquetó los tests
    WORK_DIR     = PROJECT_ROOT                  # para escribir reportes Excel
    sys.path.insert(0, str(BUNDLE_DIR))
    sys.path.insert(0, str(TESTS_DIR))

else:
    # ── Modo script (desarrollo en Arch Linux) ────────────────────────────────
    # __file__ = proyecto/packaging/test_runner/test_runner_app.py
    # Necesitamos subir 3 niveles para llegar a la raíz del proyecto.
    BUNDLE_DIR   = Path(__file__).parent                    # packaging/test_runner/
    PROJECT_ROOT = Path(__file__).parent.parent.parent      # proyecto/   ← 3 niveles
    TESTS_DIR    = PROJECT_ROOT / "src" / "tests" / "compatibility" # tests reales
    WORK_DIR     = PROJECT_ROOT                             # para escribir reportes

# ── Validación temprana de rutas (falla rápido con mensaje claro) ─────────────
# No esperar hasta main() para detectar el problema.
_TESTS_OK = TESTS_DIR.exists()

# ── Agregar rutas al sys.path para que pytest pueda importar los tests ─────────
for _p in [str(PROJECT_ROOT), str(TESTS_DIR)]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

# ── Modo headless si no hay display (solo Linux sin DISPLAY) ──────────────────
if sys.platform != "win32" and not os.environ.get("DISPLAY"):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# =============================================================================
# Imports PyQt6
# =============================================================================
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QTableWidget, QTableWidgetItem, QLabel, QProgressBar,
    QHeaderView, QFrame, QTextEdit, QSplitter, QGroupBox, QMessageBox
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QColor, QFont

import pytest


# =============================================================================
# Plugin pytest: captura resultados y comunica al hilo principal de Qt
# =============================================================================
class QtTestPlugin:
    """
    Plugin de pytest que intercepta cada resultado y lo comunica
    al hilo principal de Qt mediante callbacks (evita dependencia de Qt
    en el thread de pytest).
    """
    def __init__(self, on_result_callback, on_log_callback):
        self._on_result = on_result_callback
        self._on_log    = on_log_callback
        self.resultados = []

    def pytest_runtest_logreport(self, report):
        if report.when == "call" or (report.when == "setup" and report.failed):
            estado   = "PASS" if report.passed else ("FAIL" if report.failed else "SKIP")
            duracion = getattr(report, "duration", 0.0)

            error_msg = ""
            if report.failed and report.longrepr:
                error_msg = str(report.longrepr)

            resultado = {
                "nodeid":    report.nodeid,
                "modulo":    report.nodeid.split("::")[0].replace("tests/", "").replace(".py", ""),
                "test":      "::".join(report.nodeid.split("::")[1:]),
                "estado":    estado,
                "duracion":  round(duracion, 3),
                "error_msg": error_msg,
            }
            self.resultados.append(resultado)
            self._on_result(resultado)

    def pytest_warning_recorded(self, warning_message, *args, **kwargs):
        self._on_log(f"WARN: {warning_message.message}")


# =============================================================================
# QThread: ejecuta pytest sin bloquear la UI
# =============================================================================
class TestRunnerThread(QThread):
    resultado_signal  = pyqtSignal(dict)
    log_signal        = pyqtSignal(str)
    finalizado_signal = pyqtSignal(dict)

    def __init__(self, tests_dir: Path, parent=None):
        super().__init__(parent)
        self.tests_dir = tests_dir

    def run(self):
        # ── 1. Restaurar streams si estamos en modo frozen ────────────
        # console=False en PyInstaller pone sys.stderr/stdout en None.
        # Pytest (y otras librerías) asumen que siempre existen.
        if FROZEN:
            if sys.stderr is None:
                sys.stderr = io.StringIO()
            if sys.stdout is None:
                sys.stdout = io.StringIO()

        resultados_acumulados = []

        def on_result(r):
            resultados_acumulados.append(r)
            self.resultado_signal.emit(r)

        def on_log(msg):
            self.log_signal.emit(msg)

        plugin = QtTestPlugin(on_result, on_log)

        # ── 2. Diagnóstico previo ─────────────────────────────────────
        test_files = list(self.tests_dir.glob("test_*.py"))
        self.log_signal.emit(f"Tests encontrados: {len(test_files)}")
        for f in test_files:
            self.log_signal.emit(f"  → {f.name}")

        if not test_files:
            self.log_signal.emit("⚠️  No se encontraron archivos de test")
            self.finalizado_signal.emit({
                "resultados": [], "total": 0, "pasados": 0,
                "fallidos": 0, "saltados": 0, "exit_code": -1,
            })
            return

        # ── 3. Construir args base ────────────────────────────────────
        args_base = [
            str(self.tests_dir),
            "-v",
            "--tb=short",
            "--no-header",
            "-p", "no:warnings",
        ]
        
        if FROZEN:
            args_base += [
                # assertrewrite: reescribe el AST de los .py para mejores mensajes
                # de error en assert. Requiere acceso al código fuente (.py),
                # que no está disponible en el bundle PyInstaller (solo .pyc).
                "-p", "no:assertrewrite",
        
                # faulthandler: captura crashes de bajo nivel y los escribe en
                # sys.stderr. Llama a sys.stderr.fileno() que falla porque
                # console=False pone sys.stderr=None o StringIO (sin fileno real).
                "-p", "no:faulthandler",
        
                "--assert=plain",           # asserts nativos de Python, sin reescritura
                "--override-ini=addopts=",  # ignorar pytest.ini si existiera cerca del .exe
                f"--rootdir={self.tests_dir}",  # anclar rootdir al bundle, no buscar hacia arriba
            ]

        self.log_signal.emit(f"Args pytest: {args_base}")

        # ── 4. Ejecutar pytest dentro del directorio temporal ─────────
        with tempfile.TemporaryDirectory(prefix="sgregalos_test_") as tmpdir:
            args = args_base + ["--basetemp", tmpdir]

            self.log_signal.emit(f"Directorio temporal: {tmpdir}")
            self.log_signal.emit(f"Ejecutando tests desde: {self.tests_dir}")

            try:
                exit_code = pytest.main(args, plugins=[plugin])
            except Exception as e:
                self.log_signal.emit(f"ERROR al ejecutar pytest: {e}")
                self.log_signal.emit(traceback.format_exc())
                exit_code = -1

        total    = len(resultados_acumulados)
        pasados  = sum(1 for r in resultados_acumulados if r["estado"] == "PASS")
        fallidos = sum(1 for r in resultados_acumulados if r["estado"] == "FAIL")
        saltados = sum(1 for r in resultados_acumulados if r["estado"] == "SKIP")

        self.finalizado_signal.emit({
            "resultados": resultados_acumulados,
            "total":      total,
            "pasados":    pasados,
            "fallidos":   fallidos,
            "saltados":   saltados,
            "exit_code":  exit_code,
        })
# =============================================================================
# Panel de información del sistema
# =============================================================================
class SysInfoPanel(QGroupBox):
    def __init__(self, parent=None):
        super().__init__("Información del Sistema", parent)
        layout = QHBoxLayout(self)

        info = {
            "SO":           f"{platform.system()} {platform.release()}",
            "Arquitectura": platform.machine(),
            "Python":       sys.version.split()[0],
            "SQLite":       sqlite3.sqlite_version,
            "Modo":         "Empaquetado (.exe)" if FROZEN else "Script desarrollo",
            "Tests en":     str(TESTS_DIR),
        }

        for clave, valor in info.items():
            lbl_clave = QLabel(f"<b>{clave}:</b>")
            lbl_valor = QLabel(valor)
            lbl_valor.setStyleSheet("color: #2c5f8a; font-family: monospace;")
            lbl_valor.setToolTip(valor)   # tooltip para rutas largas
            layout.addWidget(lbl_clave)
            layout.addWidget(lbl_valor)
            layout.addSpacing(12)

        layout.addStretch()


# =============================================================================
# Tabla de resultados
# =============================================================================
class ResultsTable(QTableWidget):

    COLORES = {
        "PASS": QColor("#c6efce"),
        "FAIL": QColor("#ffc7ce"),
        "SKIP": QColor("#ffeb9c"),
    }
    ICONOS = {"PASS": "✅", "FAIL": "❌", "SKIP": "⏭️"}

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup()

    def _setup(self):
        self.setColumnCount(4)
        self.setHorizontalHeaderLabels(["Estado", "Módulo", "Test", "Tiempo (s)"])
        self.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.setColumnWidth(0, 80)
        self.setColumnWidth(3, 90)
        self.setAlternatingRowColors(False)
        self.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.verticalHeader().setVisible(False)
        self.setShowGrid(True)

    def agregar_resultado(self, r: dict):
        row = self.rowCount()
        self.insertRow(row)
        color = self.COLORES.get(r["estado"], QColor("white"))
        items = [
            self.ICONOS.get(r["estado"], "?") + " " + r["estado"],
            r["modulo"],
            r["test"],
            str(r["duracion"]),
        ]
        aligns = [
            Qt.AlignmentFlag.AlignCenter,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            Qt.AlignmentFlag.AlignCenter,
        ]
        for col, (texto, align) in enumerate(zip(items, aligns)):
            item = QTableWidgetItem(texto)
            item.setBackground(color)
            item.setTextAlignment(align)
            if r["estado"] == "FAIL" and col == 2:
                font = item.font()
                font.setBold(True)
                item.setFont(font)
            if r.get("error_msg"):
                item.setToolTip(r["error_msg"][:500])
            self.setItem(row, col, item)
        self.scrollToBottom()

    def limpiar(self):
        self.setRowCount(0)


# =============================================================================
# Ventana principal
# =============================================================================
class MainWindow(QMainWindow):

    def __init__(self, tests_dir: Path):
        super().__init__()
        self.tests_dir  = tests_dir
        self.runner     = None
        self.resultados = []
        self._inicio    = None
        self._setup_ui()
        self._apply_styles()

    def _setup_ui(self):
        self.setWindowTitle("Sistema de Gestión de Regalos — Validador de Stack")
        self.setMinimumSize(1000, 680)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setSpacing(8)
        root.setContentsMargins(12, 12, 12, 12)

        titulo = QLabel("🎁 Validador del Stack Tecnológico")
        titulo.setObjectName("titulo")
        root.addWidget(titulo)

        subtitulo = QLabel(
            "Verifica que todos los componentes del sistema funcionan "
            "correctamente en este entorno."
        )
        subtitulo.setObjectName("subtitulo")
        root.addWidget(subtitulo)

        root.addWidget(SysInfoPanel())

        ctrl = QHBoxLayout()
        self.btn_run = QPushButton("▶  Ejecutar Tests")
        self.btn_run.setObjectName("btn_run")
        self.btn_run.clicked.connect(self._ejecutar_tests)
        ctrl.addWidget(self.btn_run)

        self.btn_export = QPushButton("📊  Exportar Reporte Excel")
        self.btn_export.setObjectName("btn_export")
        self.btn_export.setEnabled(False)
        self.btn_export.clicked.connect(self._exportar_excel)
        ctrl.addWidget(self.btn_export)

        ctrl.addStretch()
        self.lbl_estado = QLabel("Listo para ejecutar.")
        self.lbl_estado.setObjectName("lbl_estado")
        ctrl.addWidget(self.lbl_estado)
        root.addLayout(ctrl)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        self.progress.setTextVisible(False)
        root.addWidget(self.progress)

        splitter = QSplitter(Qt.Orientation.Vertical)
        self.tabla = ResultsTable()
        splitter.addWidget(self.tabla)

        log_group = QGroupBox("Log de ejecución")
        log_layout = QVBoxLayout(log_group)
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMaximumHeight(140)
        self.log_box.setFont(QFont("Courier New", 9))
        log_layout.addWidget(self.log_box)
        splitter.addWidget(log_group)

        splitter.setSizes([480, 140])
        root.addWidget(splitter)
        root.addWidget(self._crear_barra_resumen())

    def _crear_barra_resumen(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("barra_resumen")
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(12, 6, 12, 6)
        self.lbl_total    = QLabel("Total: —")
        self.lbl_pasados  = QLabel("✅ Pasados: —")
        self.lbl_fallidos = QLabel("❌ Fallidos: —")
        self.lbl_saltados = QLabel("⏭️ Saltados: —")
        self.lbl_tiempo   = QLabel("Tiempo: —")
        for lbl in [self.lbl_total, self.lbl_pasados,
                    self.lbl_fallidos, self.lbl_saltados, self.lbl_tiempo]:
            layout.addWidget(lbl)
            layout.addSpacing(20)
        layout.addStretch()
        return frame

    def _apply_styles(self):
        self.setStyleSheet("""
            QMainWindow, QWidget { background: #f5f7fa; }
            QLabel#titulo {
                font-size: 20px; font-weight: bold;
                color: #1f4e79; padding: 4px 0;
            }
            QLabel#subtitulo { color: #555; font-size: 12px; padding-bottom: 4px; }
            QLabel#lbl_estado { color: #444; font-style: italic; }
            QPushButton#btn_run {
                background: #1f4e79; color: white; border: none;
                padding: 8px 24px; border-radius: 4px;
                font-size: 13px; font-weight: bold;
            }
            QPushButton#btn_run:hover    { background: #2e6da8; }
            QPushButton#btn_run:disabled { background: #999; }
            QPushButton#btn_export {
                background: #217346; color: white; border: none;
                padding: 8px 20px; border-radius: 4px; font-size: 13px;
            }
            QPushButton#btn_export:hover    { background: #2a9258; }
            QPushButton#btn_export:disabled { background: #999; }
            QTableWidget {
                background: white; gridline-color: #dde;
                border: 1px solid #ccd; border-radius: 4px; font-size: 12px;
            }
            QHeaderView::section {
                background: #1f4e79; color: white;
                padding: 6px; font-weight: bold; border: none;
            }
            QFrame#barra_resumen { background: #e8f0fb; border-radius: 4px; }
            QGroupBox {
                font-weight: bold; color: #333;
                border: 1px solid #ccd; border-radius: 4px;
                margin-top: 8px; padding-top: 4px;
            }
            QGroupBox::title { subcontrol-origin: margin; left: 8px; padding: 0 4px; }
            QProgressBar { border: 1px solid #aac; border-radius: 3px; height: 6px; }
            QProgressBar::chunk { background: #1f4e79; }
            QTextEdit { background: #1e1e1e; color: #d4d4d4; border: none; border-radius: 3px; }
        """)

    def _ejecutar_tests(self):
        self.tabla.limpiar()
        self.log_box.clear()
        self.resultados = []
        self.btn_run.setEnabled(False)
        self.btn_export.setEnabled(False)
        self.progress.setVisible(True)
        self.progress.setRange(0, 0)
        self._inicio = datetime.now()
        self.lbl_estado.setText("Ejecutando tests…")
        self._actualizar_resumen(0, 0, 0, 0)

        self.runner = TestRunnerThread(self.tests_dir)
        self.runner.resultado_signal.connect(self._on_resultado)
        self.runner.log_signal.connect(self._on_log)
        self.runner.finalizado_signal.connect(self._on_finalizado)
        self.runner.start()

    def _on_resultado(self, r: dict):
        self.resultados.append(r)
        self.tabla.agregar_resultado(r)
        pasados  = sum(1 for x in self.resultados if x["estado"] == "PASS")
        fallidos = sum(1 for x in self.resultados if x["estado"] == "FAIL")
        saltados = sum(1 for x in self.resultados if x["estado"] == "SKIP")
        self._actualizar_resumen(len(self.resultados), pasados, fallidos, saltados)

    def _on_log(self, msg: str):
        self.log_box.append(msg)

    def _on_finalizado(self, resumen: dict):
        self.progress.setVisible(False)
        self.btn_run.setEnabled(True)
        duracion = (datetime.now() - self._inicio).total_seconds()
        self.lbl_tiempo.setText(f"Tiempo: {duracion:.2f}s")

        if resumen["fallidos"] == 0:
            self.lbl_estado.setText(
                f"✅ Suite completada — {resumen['pasados']}/{resumen['total']} tests pasaron"
            )
            self.lbl_estado.setStyleSheet("color: #217346; font-weight: bold;")
        else:
            self.lbl_estado.setText(
                f"❌ {resumen['fallidos']} test(s) fallaron — revisar detalles"
            )
            self.lbl_estado.setStyleSheet("color: #c00; font-weight: bold;")

        self._actualizar_resumen(
            resumen["total"], resumen["pasados"],
            resumen["fallidos"], resumen["saltados"]
        )
        if resumen["total"] > 0:
            self.btn_export.setEnabled(True)

        self._on_log(
            f"\n{'='*50}\n"
            f"Resultado: {resumen['pasados']} pasados, "
            f"{resumen['fallidos']} fallidos, "
            f"{resumen['saltados']} saltados\n"
            f"Tiempo total: {duracion:.2f}s"
        )

    def _actualizar_resumen(self, total, pasados, fallidos, saltados):
        self.lbl_total.setText(f"Total: {total}")
        self.lbl_pasados.setText(f"✅ Pasados: {pasados}")
        self.lbl_pasados.setStyleSheet(
            f"color: {'#217346' if pasados > 0 else '#555'}; font-weight: bold;"
        )
        self.lbl_fallidos.setText(f"❌ Fallidos: {fallidos}")
        self.lbl_fallidos.setStyleSheet(
            f"color: {'#c00' if fallidos > 0 else '#555'}; font-weight: bold;"
        )
        self.lbl_saltados.setText(f"⏭️ Saltados: {saltados}")

    def _exportar_excel(self):
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils import get_column_letter
        from collections import defaultdict

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        nombre    = f"reporte_validacion_stack_{timestamp}.xlsx"
        ruta      = WORK_DIR / nombre   # WORK_DIR = raíz del proyecto

        wb = Workbook()
        ws = wb.active
        ws.title = "Resultados Tests"

        ws.merge_cells("A1:F1")
        ws["A1"] = "REPORTE DE VALIDACIÓN DEL STACK TECNOLÓGICO"
        ws["A1"].font      = Font(bold=True, size=14, color="FFFFFF")
        ws["A1"].fill      = PatternFill("solid", fgColor="1F4E79")
        ws["A1"].alignment = Alignment(horizontal="center")
        ws.row_dimensions[1].height = 28

        ws["A2"] = (
            f"Sistema: {platform.system()} {platform.release()} | "
            f"Python: {sys.version.split()[0]} | "
            f"Fecha: {datetime.now().strftime('%d/%m/%Y %H:%M')}"
        )
        ws["A2"].font = Font(italic=True, size=10)
        ws.merge_cells("A2:F2")
        ws.append([])

        headers = ["#", "Estado", "Módulo", "Test", "Tiempo (s)", "Error"]
        ws.append(headers)
        borde = Side(style="thin", color="CCCCCC")
        for col_idx in range(1, 7):
            cell = ws.cell(row=4, column=col_idx)
            cell.font      = Font(bold=True, color="FFFFFF")
            cell.fill      = PatternFill("solid", fgColor="1F4E79")
            cell.alignment = Alignment(horizontal="center")
            cell.border    = Border(left=borde, right=borde, top=borde, bottom=borde)
        ws.row_dimensions[4].height = 22

        COLORES_FILL = {"PASS": "C6EFCE", "FAIL": "FFC7CE", "SKIP": "FFEB9C"}
        for i, r in enumerate(self.resultados, start=1):
            ws.append([
                i, r["estado"], r["modulo"], r["test"],
                r["duracion"], r["error_msg"][:200] if r["error_msg"] else "",
            ])
            fill = PatternFill("solid", fgColor=COLORES_FILL.get(r["estado"], "FFFFFF"))
            for col in range(1, 7):
                cell = ws.cell(row=ws.max_row, column=col)
                cell.fill      = fill
                cell.border    = Border(left=borde, right=borde, top=borde, bottom=borde)
                cell.alignment = Alignment(vertical="center", wrap_text=(col == 6))

        ws.append([])
        total_row = ws.max_row + 1
        pasados  = sum(1 for r in self.resultados if r["estado"] == "PASS")
        fallidos = sum(1 for r in self.resultados if r["estado"] == "FAIL")
        ws.cell(row=total_row, column=1, value="RESUMEN").font = Font(bold=True)
        ws.cell(row=total_row, column=2, value=f"Total: {len(self.resultados)}").font = Font(bold=True)
        ws.cell(row=total_row, column=3, value=f"✅ Pasados: {pasados}").font = Font(bold=True, color="217346")
        ws.cell(row=total_row, column=4, value=f"❌ Fallidos: {fallidos}").font = Font(bold=True, color="C00000")

        ws2 = wb.create_sheet("Resumen por Módulo")
        ws2["A1"] = "Resumen por Módulo"
        ws2["A1"].font = Font(bold=True, size=12)
        ws2.append(["Módulo", "Total", "Pasados", "Fallidos", "% Éxito"])
        for col in range(1, 6):
            ws2.cell(row=2, column=col).font = Font(bold=True, color="FFFFFF")
            ws2.cell(row=2, column=col).fill = PatternFill("solid", fgColor="1F4E79")

        por_modulo = defaultdict(lambda: {"total": 0, "pass": 0, "fail": 0})
        for r in self.resultados:
            m = r["modulo"]
            por_modulo[m]["total"] += 1
            if r["estado"] == "PASS":
                por_modulo[m]["pass"] += 1
            elif r["estado"] == "FAIL":
                por_modulo[m]["fail"] += 1

        for modulo, stats in sorted(por_modulo.items()):
            pct = round(stats["pass"] / stats["total"] * 100, 1) if stats["total"] else 0
            ws2.append([modulo, stats["total"], stats["pass"], stats["fail"], f"{pct}%"])

        for ws_obj in [ws, ws2]:
            for col in ws_obj.columns:
                max_len = max((len(str(c.value or "")) for c in col), default=8)
                ws_obj.column_dimensions[get_column_letter(col[0].column)].width = min(max_len + 4, 60)

        ws.auto_filter.ref = f"A4:F{ws.max_row}"
        ws.freeze_panes = "A5"

        wb.save(str(ruta))
        self._on_log(f"\n📊 Reporte exportado: {ruta}")
        self.lbl_estado.setText(f"✅ Reporte guardado en: {ruta}")

        try:
            if sys.platform == "win32":
                os.startfile(str(WORK_DIR))
            else:
                import subprocess
                subprocess.run(["xdg-open", str(WORK_DIR)])
        except Exception:
            pass


# =============================================================================
# Entry point
# =============================================================================
def main():
    app = QApplication(sys.argv)
    app.setApplicationName("SistemaRegalos TestRunner")

    # Las rutas ya están resueltas en las constantes globales.
    # Solo verificar que existan antes de abrir la ventana.
    if not _TESTS_OK:
        msg = QMessageBox()
        msg.setIcon(QMessageBox.Icon.Critical)
        msg.setWindowTitle("Error de configuración")
        msg.setText(
            f"No se encontró el directorio de tests:\n\n"
            f"{TESTS_DIR}\n\n"
            f"Estructura esperada:\n"
            f"  proyecto/\n"
            f"  ├── packaging/test_runner/test_runner_app.py  (este archivo)\n"
            f"  └── src/tests/compatibility/  (tests del stack)"
        )
        msg.exec()
        sys.exit(1)

    window = MainWindow(TESTS_DIR)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()