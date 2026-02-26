# =============================================================================
# config.py — Configuración global y reglas de negocio
# Modificar aquí cambia el comportamiento en todo el sistema.
# =============================================================================

# ---------------------------------------------------------------------------
# RN-MVP-05: Edad máxima para elegibilidad de regalo (en años cumplidos
# durante el año calendario del regalo).
# Criterio: año_regalo - año_nacimiento <= EDAD_MAX_REGALO
# ---------------------------------------------------------------------------
EDAD_MAX_REGALO: int = 14

# ---------------------------------------------------------------------------
# Base de datos
# ---------------------------------------------------------------------------
DB_NAME: str = "bienstar.db"