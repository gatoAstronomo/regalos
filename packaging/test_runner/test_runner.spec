# =============================================================================
# test_runner.spec
# Archivo de configuración de PyInstaller para el Test Runner
#
# Uso en Windows 11 (desde la raíz del proyecto):
#   pyinstaller test_runner/test_runner.spec
#
# Resultado:
#   dist/SistemaRegalos_TestRunner/SistemaRegalos_TestRunner.exe
# =============================================================================
# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

ROOT      = Path(SPECPATH).parent.parent  # raíz del proyecto
TESTS_DIR = ROOT / "src" / "tests"
COMPATIBILITY_TESTS_DIR = TESTS_DIR / "compatibility"
RUNNER_DIR= ROOT / "packaging" / "test_runner"

block_cipher = None

a = Analysis(
    [str(RUNNER_DIR / "test_runner_app.py")],
    pathex=[str(ROOT), str(COMPATIBILITY_TESTS_DIR)],
    binaries=[],
    datas=[
        # Empaquetar los archivos de tests dentro del .exe
        (str(COMPATIBILITY_TESTS_DIR / "conftest.py"),                    "tests"),
        (str(COMPATIBILITY_TESTS_DIR / "test_01_sqlite_operations.py"),   "tests"),
        (str(COMPATIBILITY_TESTS_DIR / "test_02_pandas_sqlite.py"),       "tests"),
        (str(COMPATIBILITY_TESTS_DIR / "test_03_pandas_manipulation.py"), "tests"),
        (str(COMPATIBILITY_TESTS_DIR / "test_04_pyqt6_grids.py"),         "tests"),
        (str(COMPATIBILITY_TESTS_DIR / "test_05_pyqt6_inputs.py"),        "tests"),
        (str(COMPATIBILITY_TESTS_DIR / "test_06_openpyxl_export.py"),     "tests"),
        (str(COMPATIBILITY_TESTS_DIR / "test_07_crossplatform.py"),        "tests"),
    ],
    hiddenimports=[
        # PyQt6
        "PyQt6",
        "PyQt6.QtCore",
        "PyQt6.QtWidgets",
        "PyQt6.QtGui",
        "PyQt6.sip",

        # Pandas y dependencias
        "pandas",
        "pandas._libs",
        "pandas._libs.tslibs",
        "pandas.core.arrays.masked",

        # openpyxl
        "openpyxl",
        "openpyxl.styles",
        "openpyxl.utils",
        "openpyxl.writer.excel",

        # pytest y plugins necesarios
        "pytest",
        "_pytest",
        "_pytest.assertion",
        "_pytest.assertion.rewrite",
        "_pytest.config",
        "_pytest.python",
        "_pytest.fixtures",
        "_pytest.runner",
        "pluggy",

        # SQLite (incluido en Python stdlib, pero declarar explícitamente)
        "sqlite3",

        # Stdlib que pandas/openpyxl pueden necesitar
        "tempfile",
        "pathlib",
        "ast",
        "collections",
        "datetime",
        "platform",
    
        "conftest",
        "test_01_sqlite_operations",
        "test_02_pandas_sqlite",
        "test_03_pandas_manipulation",
        "test_04_pyqt6_grids",
        "test_05_pyqt6_inputs",
        "test_06_openpyxl_export",
        "test_07_crossplatform",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # Excluir módulos que NO existen en Windows y NO usamos
        # (PyInstaller los detecta en Linux pero no puede incluirlos para Windows)
        # "fcntl",
        # "termios",
        # "grp",
        # "pwd",
        # "pty",
        # "curses",
        # "readline",
        # "resource",
        # "tty",

        # Excluir módulos pesados no necesarios
        "PyQt5",
        "matplotlib",
        "scipy",
        "PIL",
        "cv2",
        "tkinter",
        "PyInstaller",   # No incluir el propio PyInstaller en el bundle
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
    name="SistemaRegalos_TestRunner",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,     # Sin ventana de consola — solo la GUI PyQt6
    icon=None,         # Reemplazar con: icon="assets/icon.ico"
    version=None,      # Reemplazar con archivo de versión si se necesita
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="SistemaRegalos_TestRunner",
)
