# =============================================================================
# tests/_catalogo_ruts.py
#
# PROPÓSITO: Fuente única de verdad para RUTs de prueba.
#
# PROBLEMA QUE RESUELVE:
#   Desde que el schema incluye CHECK(es_rut_valido(per_rut) = 1), todo INSERT
#   directo en tests (sin pasar por la capa de servicio) debe usar RUTs
#   matemáticamente válidos según el algoritmo módulo 11.
#
# DISEÑO:
#   Se calculan en tiempo de importación usando el mismo _calcular_dv de producción.
#   Esto garantiza que el catálogo nunca quede desactualizado si cambia el
#   algoritmo, y documenta explícitamente la dependencia.
#
#   Series escogidas:
#     EMP    → cuerpos 50.000.000+  (empleados en tests de integridad)
#     HIJ    → cuerpos 60.000.000+  (hijos en tests de integridad)
#     SCHEMA → cuerpos 55.000.000+  (personas en tests de constraints de schema)
#
#   Los cuerpos en el rango 50M–75M están fuera del espacio actualmente asignado
#   a personas naturales en Chile (~1M–27M en uso activo al 2026). Esto elimina
#   el riesgo de coincidir con ciudadanos reales. El rango 76M+ está reservado
#   para personas jurídicas (RUT empresa), por eso se usa 50M–75M.
#
# USO:
#   from tests._catalogo_ruts import EMP, HIJ, SCHEMA
#
#   insertar_persona(db, per_rut=EMP[0])   # primer empleado de prueba
#   insertar_persona(db, per_rut=HIJ[0])   # primer hijo de prueba
#
# ASIGNACIÓN POR ARCHIVO:
#   test_integridad_operaciones.py  → EMP[0..31], HIJ[0..25]
#   test_schema_constraints.py      → SCHEMA[0..9]
#   (los rangos no se solapan porque cada test usa un `db` con scope=function)
# =============================================================================

from bienstar.core.rut import _calcular_dv


def _rut(cuerpo: int) -> str:
    """Genera RUT normalizado válido a partir del cuerpo numérico."""
    s = str(cuerpo)
    return s + _calcular_dv(s)


# ─── Empleados de prueba ──────────────────────────────────────────────────────
EMP: list[str] = [_rut(50_000_000 + i) for i in range(50)]

# ─── Hijos de prueba ─────────────────────────────────────────────────────────
HIJ: list[str] = [_rut(60_000_000 + i) for i in range(50)]

# ─── Personas genéricas para tests de schema constraints ─────────────────────
SCHEMA: list[str] = [_rut(55_000_000 + i) for i in range(20)]
