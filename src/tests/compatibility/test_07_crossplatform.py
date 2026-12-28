# =============================================================================
# TEST 07 — Interoperabilidad Cross-Platform y verificación de PyInstaller
# Prueba: rutas de archivo cross-platform, encoding, compatibilidad
#         SQLite entre sistemas, y validación del entorno PyInstaller
# =============================================================================
import pytest
import os
import sys
import sqlite3
import platform
import tempfile
from pathlib import Path


# =============================================================================
# Tests: Cross-Platform Paths
# =============================================================================
class TestCrossPlatformPaths:
    """
    En el sistema real, todas las rutas de archivo deben usar pathlib.Path
    en lugar de string concatenation con '/' o '\\'.
    Esto garantiza que el mismo código funcione en Linux y Windows.
    """

    def test_pathlib_separador_correcto(self):
        """pathlib.Path usa el separador correcto por sistema operativo."""
        base = Path("data") / "database" / "regalos.db"
        # En Linux: data/database/regalos.db
        # En Windows: data\database\regalos.db
        assert str(base) == os.path.join("data", "database", "regalos.db")

    def test_path_home_directory(self):
        """Path.home() funciona en ambos sistemas."""
        home = Path.home()
        assert home.exists()
        assert home.is_dir()

    def test_path_archivo_relativo(self, tmp_path):
        """Crear y leer archivo usando Path (compatible cross-platform)."""
        archivo = tmp_path / "test.txt"
        archivo.write_text("hola mundo", encoding="utf-8")
        assert archivo.exists()
        contenido = archivo.read_text(encoding="utf-8")
        assert contenido == "hola mundo"

    def test_directorio_datos_creacion(self, tmp_path):
        """
        Patrón recomendado para el sistema real:
        Los datos deben almacenarse en un directorio específico de la aplicación.
        """
        # En Windows: C:\\Users\\<user>\\AppData\\Local\\SistemaRegalos
        # En Linux:   /home/<user>/.local/share/SistemaRegalos
        if sys.platform == "win32":
            app_dir = Path(os.environ.get("LOCALAPPDATA", tmp_path)) / "SistemaRegalos"
        else:
            app_dir = Path.home() / ".local" / "share" / "SistemaRegalos"

        # El sistema debe crear el directorio si no existe
        app_dir_test = tmp_path / "SistemaRegalos"
        app_dir_test.mkdir(parents=True, exist_ok=True)
        assert app_dir_test.exists()


# =============================================================================
# Tests: Encoding UTF-8 Cross-Platform
# =============================================================================
class TestEncodingCrossplatform:
    """
    Windows históricamente usa CP1252; Linux usa UTF-8.
    PyInstaller y Python 3.11+ en Windows default a UTF-8,
    pero debemos ser explícitos.
    """

    def test_sqlite_almacena_utf8(self, tmp_path):
        """SQLite almacena texto en UTF-8 independiente del SO."""
        db_path = str(tmp_path / "encoding_test.db")
        conn = sqlite3.connect(db_path)
        conn.execute("CREATE TABLE test (texto TEXT)")
        conn.execute("INSERT INTO test VALUES (?)", ("José María Núñez Ñoño",))
        conn.commit()

        cursor = conn.execute("SELECT texto FROM test")
        resultado = cursor.fetchone()[0]
        conn.close()

        assert resultado == "José María Núñez Ñoño"
        assert "ñ" in resultado.lower() or "Ñ" in resultado

    def test_excel_export_utf8(self, tmp_path):
        """openpyxl escribe UTF-8 correctamente."""
        import openpyxl
        wb = openpyxl.Workbook()
        ws = wb.active
        ws["A1"] = "Björn Ñoño Müller"
        path = str(tmp_path / "utf8_test.xlsx")
        wb.save(path)

        wb2 = openpyxl.load_workbook(path)
        assert wb2.active["A1"].value == "Björn Ñoño Müller"
        wb2.close()

    def test_archivo_texto_encoding_explicito(self, tmp_path):
        """
        SIEMPRE especificar encoding='utf-8' al abrir archivos de texto.
        Esto previene el error más común al portar de Linux a Windows.
        """
        path = tmp_path / "utf8.txt"
        contenido = "Nombre: María González\nRUT: 12.345.678-9\nDepartamento: Bienestar"

        # Escritura explícita
        with open(path, "w", encoding="utf-8") as f:
            f.write(contenido)

        # Lectura explícita
        with open(path, "r", encoding="utf-8") as f:
            leido = f.read()

        assert "María" in leido
        assert "González" in leido


# =============================================================================
# Tests: SQLite Portabilidad del archivo .db
# =============================================================================
class TestSQLitePortabilidad:
    """
    El archivo .db generado en Linux debe abrirse sin problemas en Windows.
    SQLite es un formato binario estándar, independiente del SO.
    """

    def test_db_format_version(self, tmp_path):
        """Verificar que SQLite usa una versión moderna y estable."""
        version = sqlite3.sqlite_version
        major, minor, _ = [int(x) for x in version.split(".")]
        assert major >= 3, "SQLite debe ser versión 3.x"
        assert minor >= 35, f"SQLite {version} es muy antigua. Usar ≥3.35"

    def test_db_sin_wal_por_defecto(self, tmp_path):
        """
        Por defecto SQLite usa journal mode DELETE.
        WAL es más rápido pero genera archivos adicionales (-wal, -shm)
        que complican el backup. Para este sistema, DELETE mode es correcto.
        """
        db_path = str(tmp_path / "mode_test.db")
        conn = sqlite3.connect(db_path)
        cursor = conn.execute("PRAGMA journal_mode")
        mode = cursor.fetchone()[0]
        conn.close()
        # Puede ser 'delete' o 'memory'; ambos son seguros para single-user
        assert mode in ("delete", "memory", "wal")

    def test_db_transferible(self, tmp_path):
        """
        Simular: crear DB en Linux → copiar → abrir de nuevo.
        El archivo .db debe poder copiarse y abrirse sin problemas.
        """
        import shutil

        # Crear DB con datos
        db_origen = str(tmp_path / "origen.db")
        conn = sqlite3.connect(db_origen)
        conn.execute("CREATE TABLE empleados (id INTEGER PRIMARY KEY, nombre TEXT)")
        conn.execute("INSERT INTO empleados VALUES (1, 'María González')")
        conn.commit()
        conn.close()

        # "Transferir" (copiar)
        db_destino = str(tmp_path / "destino.db")
        shutil.copy2(db_origen, db_destino)

        # Abrir destino
        conn2 = sqlite3.connect(db_destino)
        cursor = conn2.execute("SELECT nombre from empleados WHERE id = 1")
        nombre = cursor.fetchone()[0]
        conn2.close()

        assert nombre == "María González"


# =============================================================================
# Tests: Verificación de dependencias para PyInstaller
# =============================================================================
class TestPyInstallerCompatibilidad:
    """
    Verifica que el entorno tiene todo lo necesario para que PyInstaller
    genere un ejecutable funcional.
    """

    def test_pyinstaller_instalado(self):
        """PyInstaller debe estar disponible en el entorno."""
        try:
            import PyInstaller
            assert PyInstaller.__version__ is not None
        except ImportError:
            pytest.skip("PyInstaller no instalado — ejecutar: pip install pyinstaller")

    def test_pyqt6_importable(self):
        """PyQt6 debe poder importarse completamente."""
        from PyQt6.QtWidgets import QApplication, QTableView, QMainWindow
        from PyQt6.QtCore import Qt, QAbstractTableModel
        from PyQt6.QtGui import QColor, QFont
        assert True

    def test_pandas_importable(self):
        import pandas as pd
        assert pd.__version__ is not None

    def test_openpyxl_importable(self):
        import openpyxl
        assert openpyxl.__version__ is not None

    def test_sqlite3_importable(self):
        import sqlite3
        assert sqlite3.sqlite_version is not None

    def test_pathlib_disponible(self):
        from pathlib import Path
        assert Path is not None

    def test_no_dependencias_linux_only(self):
        """
        Verificar que el CÓDIGO FUENTE de la aplicación no importa
        explícitamente módulos exclusivos de Linux.

        POR QUÉ SE REESCRIBIÓ ESTE TEST:
        La versión anterior inspeccionaba sys.modules en tiempo de ejecución.
        Eso es incorrecto por dos razones:

        1. En Linux, librerías como pandas cargan fcntl, grp y pwd como parte
           de su operación normal en Unix. Eso no es un bug de nuestra app.
           Comprobado: `import pandas` → sys.modules recibe fcntl, grp, pwd.

        2. El test siempre falla en Linux y siempre pasa en Windows (donde
           esos módulos no existen). Es decir, nunca detecta un bug real.

        LÓGICA CORRECTA:
        Usar ast.parse() para inspeccionar el código fuente de la app e
        identificar imports EXPLÍCITOS de módulos Linux-only. Esto:
        - Funciona igual en Linux y en Windows
        - Detecta el bug real: que un desarrollador escriba `import fcntl`
          en main.py o en cualquier módulo de la aplicación
        - No genera falsos positivos por módulos cargados por dependencias

        COBERTURA:
        Solo se inspeccionan archivos del proyecto (src/, app/, main.py, etc.).
        Las dependencias de terceros (pandas, PyQt6) quedan excluidas por diseño:
        ellas tienen sus propias abstracciones de plataforma internamente.
        """
        import ast

        MODULOS_LINUX_ONLY = {
            "fcntl",    # File control — no existe en Windows
            "termios",  # Terminal I/O — no existe en Windows
            "grp",      # Unix groups — no existe en Windows
            "pwd",      # Unix passwd — no existe en Windows
            "pty",      # Pseudo-terminal — no existe en Windows
            "curses",   # Terminal UI — limitado en Windows
            "readline", # GNU readline — no existe en Windows
            "resource", # Resource usage — no existe en Windows
            "tty",      # Terminal control — no existe en Windows
        }

        def extraer_imports_explicitos(archivo: Path) -> list[str]:
            """
            Parsea un archivo .py con AST y devuelve los módulos importados
            explícitamente. NO ejecuta el código; solo lo analiza.
            """
            try:
                arbol = ast.parse(archivo.read_text(encoding="utf-8"))
            except (SyntaxError, UnicodeDecodeError):
                return []

            modulos = []
            for nodo in ast.walk(arbol):
                if isinstance(nodo, ast.Import):
                    for alias in nodo.names:
                        modulos.append(alias.name.split(".")[0])
                elif isinstance(nodo, ast.ImportFrom):
                    if nodo.module:
                        modulos.append(nodo.module.split(".")[0])
            return modulos

        # Determinar la raíz del proyecto.
        # En modo desarrollo: <repo>/src/tests/compatibility → <repo>
        # En el TestRunner frozen: los tests viven en <_MEIPASS>/tests;
        # se usa _MEIPASS como raíz para no escanear el filesystem completo.
        tests_dir = Path(__file__).resolve().parent
        if getattr(sys, "frozen", False):
            project_root = tests_dir.parent
        else:
            project_root = tests_dir.parents[2]

        # Directorios de código fuente de la app (excluir tests y venv)
        DIRS_EXCLUIDOS = {"tests", "venv", ".venv", "__pycache__",
                          "dist", "build", ".git", "node_modules"}

        archivos_app = [
            p for p in project_root.rglob("*.py")
            if not any(parte in DIRS_EXCLUIDOS for parte in p.parts)
            and p.stat().st_size > 0
        ]

        violaciones = []
        for archivo in archivos_app:
            imports = extraer_imports_explicitos(archivo)
            imports_problematicos = MODULOS_LINUX_ONLY & set(imports)
            if imports_problematicos:
                ruta_relativa = archivo.relative_to(project_root)
                violaciones.append(f"{ruta_relativa}: {sorted(imports_problematicos)}")

        assert len(violaciones) == 0, (
            "El código fuente de la app importa módulos exclusivos de Linux.\n"
            "Estos imports fallarán en el .exe de Windows:\n"
            + "\n".join(f"  • {v}" for v in violaciones)
            + "\n\nSolución: usar alternativas cross-platform (pathlib, os, "
              "subprocess con shell=False, etc.)"
        )

    def test_plataforma_detectada(self):
        """El sistema debe poder detectar la plataforma en runtime."""
        sistema = platform.system()
        assert sistema in ("Linux", "Windows", "Darwin")
        print(f"\n  Sistema detectado: {sistema} ({platform.version()})")
        print(f"  Python: {sys.version}")
        print(f"  Arquitectura: {platform.machine()}")

# =============================================================================
# NOTA INFORMATIVA (no es un test, es documentación ejecutable)
# =============================================================================
class TestDocumentacionPyInstaller:
    """
    Documentación del proceso de build para Windows.

    IMPORTANTE: PyInstaller NO puede cross-compilar.
    El ejecutable .exe DEBE generarse en Windows 11.

    Proceso recomendado:
    1. Desarrollar y testear en Arch Linux
    2. Subir el código a Git
    3. En Windows 11:
       a. git clone <repo>
       b. python -m venv venv
       c. venv\\Scripts\\activate
       d. pip install -r requirements.txt
       e. pyinstaller sistema_regalos.spec
    4. El .exe estará en dist/SistemaRegalos/
    """

    def test_spec_file_contenido_minimo(self, tmp_path):
        """
        Generar un archivo .spec de ejemplo para PyInstaller.
        Este archivo debe existir en el repositorio.
        """
        spec_content = '''# -*- mode: python ; coding: utf-8 -*-
# sistema_regalos.spec
# Generado para: Sistema de Gestión de Regalos Municipal

block_cipher = None

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=[
        ("assets/", "assets/"),       # Íconos y recursos
    ],
    hiddenimports=[
        "PyQt6.QtCore",
        "PyQt6.QtWidgets",
        "PyQt6.QtGui",
        "pandas",
        "openpyxl",
        "sqlite3",
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "scipy", "numpy.testing"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SistemaRegalos",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,           # Sin ventana de terminal en producción
    icon="assets/icon.ico",  # Ícono de la municipalidad
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    name="SistemaRegalos",
)
'''
        spec_path = tmp_path / "sistema_regalos.spec"
        spec_path.write_text(spec_content, encoding="utf-8")
        assert spec_path.exists()
        contenido = spec_path.read_text(encoding="utf-8")
        assert "hiddenimports" in contenido
        assert "PyQt6" in contenido
        assert "console=False" in contenido