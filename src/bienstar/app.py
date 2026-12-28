# app.py — Punto de entrada del Sistema de Bienestar Municipal
#
# Uso en desarrollo (dos formas equivalentes):
#   python src/bienstar/app.py          ← este archivo agrega src/ al path
#   python -m bienstar.app              ← desde src/ con src/ ya en el path
#
# En producción (PyInstaller):
#   La spec en packaging/ genera el ejecutable que llama a main().
import sys
from pathlib import Path

# Cuando se ejecuta como script directo, Python pone src/bienstar/ en sys.path[0].
# Necesitamos src/ para que "import bienstar" funcione.
_src = Path(__file__).resolve().parent.parent  # src/bienstar/ -> src/
if str(_src) not in sys.path:
    sys.path.insert(0, str(_src))


def main() -> None:
    from PyQt6.QtWidgets import QApplication, QMessageBox

    from bienstar import config
    from bienstar.db.connection import apply_schema, get_connection
    from bienstar.ui.main_window import VentanaPrincipal

    # Crear directorio de datos si no existe (necesario en primera ejecución)
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)

    # Inicializar BD (idempotente — no hace nada si las tablas ya existen)
    try:
        conn = get_connection(config.DB_PATH)
        apply_schema(conn)
    except Exception as e:
        # La app no puede arrancar sin BD — mostrarlo antes de crear la ventana
        app = QApplication(sys.argv)
        QMessageBox.critical(
            None,
            "Error al iniciar",
            f"No se pudo inicializar la base de datos:\n{config.DB_PATH}\n\n{e}",
        )
        sys.exit(1)

    app = QApplication(sys.argv)
    app.setApplicationName("Sistema Bienestar Municipal")
    app.setOrganizationName("Municipalidad")

    ventana = VentanaPrincipal(conn)
    ventana.show()

    exit_code = app.exec()
    conn.close()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
