# =============================================================================
# bienstar.spec — PyInstaller para la aplicación principal
#
# Uso (desde la raíz del proyecto, con el venv activo):
#   pyinstaller packaging/bienstar/bienstar.spec
#
# Resultado:
#   dist/bienstar/bienstar   (Linux)
# =============================================================================
# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

ROOT    = Path(SPECPATH).parent.parent          # raíz del proyecto
SRC     = ROOT / "src"
PKG     = SRC / "bienstar"                      # src/bienstar/

block_cipher = None

a = Analysis(
    [str(PKG / "app.py")],
    pathex=[
        str(SRC),          # para  import config,  from ui.*
        str(PKG),          # para  from bienstar.*  (por si acaso)
    ],
    binaries=[],
    datas=[],
    hiddenimports=[
        # ── Módulos de la app ──────────────────────────────────────────
        "bienstar",
        "bienstar.app",
        "bienstar.config",
        "bienstar.core.result",
        "bienstar.core.formato",
        "bienstar.core.fechas",
        "bienstar.core.rut",
        "bienstar.db.connection",
        "bienstar.db.schema",
        "bienstar.db.migrations",
        "bienstar.empleados.models",
        "bienstar.empleados.services",
        "bienstar.empleados.ui.panel_empleados",
        "bienstar.empleados.ui.dialogo_nuevo_empleado",
        "bienstar.empleados.ui.dialogo_editar_empleado",
        "bienstar.empleados.ui.dialogo_nuevo_hijo",
        "bienstar.empleados.ui.dialogo_editar_hijo",
        "bienstar.regalos.models",
        "bienstar.regalos.services",
        "bienstar.regalos.ui.panel_regalos",
        "bienstar.regalos.ui.dialogo_planificar",
        "bienstar.regalos.ui.dialogo_compra",
        "bienstar.regalos.ui.dialogo_entrega",
        "bienstar.reportes",
        "bienstar.reportes.services",
        "bienstar.reportes.excel",
        "bienstar.consultas",
        "bienstar.ui.main_window",
        "bienstar.ui.styles",
        "bienstar.ui.widgets.tabla_base",
        "bienstar.ui.widgets.campo_validado",
        "bienstar.ui.widgets.search_bar",
        "bienstar.ui.widgets.toolbar_export",
        # ── PyQt6 ──────────────────────────────────────────────────────
        "PyQt6",
        "PyQt6.QtCore",
        "PyQt6.QtWidgets",
        "PyQt6.QtGui",
        "PyQt6.sip",
        # ── Stdlib ────────────────────────────────────────────────────
        "sqlite3",
        "datetime",
        "pathlib",
        "dataclasses",
        "enum",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "PyQt5",
        "tkinter",
        "matplotlib",
        "scipy",
        "PIL",
        "pytest",
        "_pytest",
        "pandas",
        "PyInstaller",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="bienstar",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,      # Sin terminal — solo ventana PyQt6
    icon=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="bienstar",
)
