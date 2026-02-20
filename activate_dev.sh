#!/usr/bin/env bash
# Activación rápida del entorno de desarrollo
export QT_QPA_PLATFORM=offscreen
source "$HOME/.venvs/regalo_system/bin/activate"
echo "Entorno activado. Python: $(which python)"
echo "Para correr tests: pytest tests/ -v"
