#!/usr/bin/env bash
# =============================================================================
# SETUP ENTORNO DE DESARROLLO - ARCH LINUX
# Sistema de Gestión de Regalos - Municipalidad
# =============================================================================
# Uso: bash setup_arch.sh
# =============================================================================

set -e  # Detener en caso de error

# ---- Colores para output ----
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

log()    { echo -e "${BLUE}[INFO]${NC} $1"; }
ok()     { echo -e "${GREEN}[OK]${NC} $1"; }
warn()   { echo -e "${YELLOW}[WARN]${NC} $1"; }
error()  { echo -e "${RED}[ERROR]${NC} $1"; exit 1; }

echo ""
echo "============================================================"
echo "  SETUP: Stack PyQt6 + SQLite + pandas + openpyxl"
echo "  Entorno: Arch Linux (desarrollo)"
echo "  Target:  Windows 11 (producción)"
echo "============================================================"
echo ""

# =============================================================================
# 1. DEPENDENCIAS DEL SISTEMA (pacman)
# =============================================================================
log "Actualizando sistema e instalando dependencias del sistema..."

sudo pacman -Sy --noconfirm

# Python y herramientas base
sudo pacman -S --noconfirm --needed \
    python \
    python-pip \
    python-virtualenv \
    tk \
    sqlite \
    git \
    base-devel

# Dependencias Qt6 en Arch
sudo pacman -S --noconfirm --needed \
    qt6-base \
    qt6-tools \
    python-pyqt6

ok "Dependencias del sistema instaladas."

# =============================================================================
# 2. VIRTUAL ENVIRONMENT
# =============================================================================
log "Creando entorno virtual Python..."

VENV_DIR="$HOME/.venvs/regalo_system"

if [ -d "$VENV_DIR" ]; then
    warn "El virtualenv ya existe en $VENV_DIR. Se usará el existente."
    warn "Para recrearlo: rm -rf $VENV_DIR y ejecutar este script de nuevo."
else
    python -m venv "$VENV_DIR" --system-site-packages
    ok "Virtualenv creado en $VENV_DIR"
fi

# Activar virtualenv
source "$VENV_DIR/bin/activate"
ok "Virtualenv activado."

# =============================================================================
# 3. DEPENDENCIAS PYTHON (pip)
# =============================================================================
log "Instalando dependencias Python en el virtualenv..."

pip install --upgrade pip

pip install \
    PyQt6 \
    pandas \
    openpyxl \
    pyinstaller \
    pytest \
    pytest-qt

ok "Dependencias Python instaladas."

# =============================================================================
# 4. VERIFICACIÓN DE VERSIONES
# =============================================================================
log "Verificando versiones instaladas..."

echo ""
echo "  Python:      $(python --version)"
echo "  PyQt6:       $(python -c 'import PyQt6; print(PyQt6.QtCore.PYQT_VERSION_STR)')"
echo "  pandas:      $(python -c 'import pandas; print(pandas.__version__)')"
echo "  openpyxl:    $(python -c 'import openpyxl; print(openpyxl.__version__)')"
echo "  PyInstaller: $(pyinstaller --version)"
echo "  SQLite:      $(python -c 'import sqlite3; print(sqlite3.sqlite_version)')"
echo ""

# =============================================================================
# 5. VARIABLE DE ENTORNO PARA TESTS HEADLESS (PyQt6 sin display)
# =============================================================================
log "Configurando variable para tests headless de PyQt6..."

SHELL_RC=""
if [ -f "$HOME/.bashrc" ]; then
    SHELL_RC="$HOME/.bashrc"
elif [ -f "$HOME/.zshrc" ]; then
    SHELL_RC="$HOME/.zshrc"
fi

QT_LINE='export QT_QPA_PLATFORM=offscreen'

if [ -n "$SHELL_RC" ]; then
    if ! grep -q "QT_QPA_PLATFORM=offscreen" "$SHELL_RC"; then
        echo "" >> "$SHELL_RC"
        echo "# PyQt6 headless testing" >> "$SHELL_RC"
        echo "$QT_LINE" >> "$SHELL_RC"
        ok "Variable QT_QPA_PLATFORM agregada a $SHELL_RC"
    else
        warn "QT_QPA_PLATFORM ya estaba configurado en $SHELL_RC"
    fi
fi

export QT_QPA_PLATFORM=offscreen

# =============================================================================
# 6. ARCHIVO DE ACTIVACIÓN RÁPIDA
# =============================================================================
log "Creando script de activación rápida..."

cat > activate_dev.sh << 'EOF'
#!/usr/bin/env bash
# Activación rápida del entorno de desarrollo
export QT_QPA_PLATFORM=offscreen
source "$HOME/.venvs/regalo_system/bin/activate"
echo "Entorno activado. Python: $(which python)"
echo "Para correr tests: pytest tests/ -v"
EOF

chmod +x activate_dev.sh
ok "Script activate_dev.sh creado. Úsalo con: source activate_dev.sh"

# =============================================================================
# RESUMEN FINAL
# =============================================================================
echo ""
echo "============================================================"
echo -e "  ${GREEN}SETUP COMPLETADO EXITOSAMENTE${NC}"
echo "============================================================"
echo ""
echo "  Para activar el entorno en futuras sesiones:"
echo "    source activate_dev.sh"
echo ""
echo "  Para ejecutar la suite de tests:"
echo "    source activate_dev.sh"
echo "    pytest tests/ -v --tb=short"
echo ""
echo "  Para ejecutar tests headless (sin display):"
echo "    QT_QPA_PLATFORM=offscreen pytest tests/ -v"
echo ""
echo "  Nota importante sobre producción Windows:"
echo "    PyInstaller NO puede cross-compilar."
echo "    El .exe para Windows debes generarlo EN Windows 11"
echo "    con: pip install pyinstaller && pyinstaller app.spec"
echo "============================================================"
echo ""