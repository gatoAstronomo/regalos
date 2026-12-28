#!/usr/bin/env python
# =============================================================================
# seed_demo.py — Datos de demostración para el Sistema de Bienestar Municipal
#
# USO:
#   python seed_demo.py
#   (ejecutar desde la raíz del proyecto, con el virtualenv activo)
#
# DATOS SINTÉTICOS: todos los nombres, RUT, direcciones y fechas son ficticios.
#   ADVERTENCIA: inserta datos sobre la BD local en data/bienstar.db.
#   Para limpiar: eliminar el archivo data/bienstar.db manualmente
#   y volver a ejecutar la aplicación (recreará el schema vacío).
#
# CONTENIDO:
#   10 empleados (9 activos, 1 inactivo)
#   22 hijos (14 elegibles en 2026, 5 no elegibles por edad, 3 de emp. inactivo)
#   14 regalos 2025 (todos firmados — histórico completo)
#   13 regalos 2026 en distintos estados:
#       Sin regalo   : 4 hijos (aún no se gestionó)
#       Planificado  : 3 hijos
#       Comprado     : 3 hijos
#       Entregado    : 2 hijos (sin firma)
#       Firmado      : 3 hijos (proceso completo)
# =============================================================================
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

# ── Resolver rutas ────────────────────────────────────────────────────────────
_root = Path(__file__).resolve().parent
_src  = _root / "src"
sys.path.insert(0, str(_src))

from bienstar.db.connection import apply_schema, configurar_conexion
from bienstar.core.rut import _calcular_dv
from bienstar import config


# ── Generador de RUTs válidos ─────────────────────────────────────────────────

def rut(cuerpo: int) -> str:
    """Genera string RUT válido a partir del cuerpo numérico (sin puntos ni guión)."""
    s = str(cuerpo)
    return s + _calcular_dv(s)


# ─────────────────────────────────────────────────────────────────────────────
# DATOS MAESTROS
# ─────────────────────────────────────────────────────────────────────────────

# Cada tupla: (per_id, cuerpo_rut, nombre, fecha_nac, sexo, salud, direccion, comuna)
PERSONAS = [
    # ── Empleados ──────────────────────────────────────────────────────────
    ( 1, 13_200_001, "PEDRO ANDRÉS VÁSQUEZ HERRERA",     "1978-04-12", "MASCULINO", "FONASA",
      "CALLE LOS AROMOS 234",        "CONCEPCIÓN"),
    ( 2, 12_876_543, "MARÍA ELENA SOTO ROJAS",           "1982-09-25", "FEMENINO",  "CONSALUD",
      "AV. BALMACEDA 1045 DEPTO 3B", "CONCEPCIÓN"),
    ( 3,  9_650_321, "JORGE ANTONIO MEZA SILVA",         "1970-07-03", "MASCULINO", "FONASA",
      "PASAJE LAS ROSAS 12",         "HUALPÉN"),
    ( 4, 13_456_789, "CARMEN BEATRIZ FUENTES DÍAZ",      "1985-11-18", "FEMENINO",  "BANMEDICA",
      "LOS PINOS 678",               "TALCAHUANO"),
    ( 5, 16_789_012, "ROBERTO IGNACIO MIRANDA PEÑA",     "1990-02-28", "MASCULINO", "FONASA",
      "LIBERTAD 2310",               "CONCEPCIÓN"),
    ( 6, 11_234_567, "ANDREA CAROLINA PINTO REYES",      "1980-06-15", "FEMENINO",  "VIDA TRES",
      "PEDRO DE VALDIVIA 88",        "CHIGUAYANTE"),
    ( 7,  8_765_432, "LUIS ALBERTO ROJAS CASTRO",        "1965-03-30", "MASCULINO", "FONASA",
      "O'HIGGINS 1900",              "CONCEPCIÓN"),
    ( 8, 14_567_890, "PATRICIA ALEJANDRA NÚÑEZ ARAYA",   "1983-08-07", "FEMENINO",  "COLMENA GOLDEN CROSS",
      "CERRO CARACOL 450",           "CONCEPCIÓN"),
    ( 9, 17_890_123, "CARLOS ENRIQUE MORALES VEGA",      "1987-12-01", "MASCULINO", "FONASA",
      "SAN MARTÍN 345",              "TALCAHUANO"),
    (10, 10_234_567, "ELENA FRANCISCA TAPIA FLORES",     "1992-05-20", "FEMENINO",  "FONASA",
      "ANIBAL PINTO 234",            "CONCEPCIÓN"),

    # ── Hijos de Pedro Vásquez (per_id 1, emp_id 1) ────────────────────────
    (11, 23_100_001, "CAMILA IGNACIA VÁSQUEZ SOTO",      "2015-06-10", "FEMENINO",  None, None, None),  # 11 años → ELEGIBLE
    (12, 23_100_002, "DIEGO SEBASTIÁN VÁSQUEZ SOTO",     "2012-03-22", "MASCULINO", None, None, None),  # 14 años → ELEGIBLE
    (13, 23_100_003, "PAULA FERNANDA VÁSQUEZ SOTO",      "2009-11-05", "FEMENINO",  None, None, None),  # 17 años → NO elegible

    # ── Hijos de María Elena Soto (per_id 2, emp_id 2) ──────────────────────
    (14, 23_200_001, "TOMÁS IGNACIO SOTO MUÑOZ",         "2018-01-30", "MASCULINO", None, None, None),  # 8 años → ELEGIBLE
    (15, 23_200_002, "VALENTINA ELENA SOTO MUÑOZ",       "2008-07-19", "FEMENINO",  None, None, None),  # 18 años → NO elegible

    # ── Hijos de Jorge Meza (per_id 3, emp_id 3) ────────────────────────────
    (16, 23_300_001, "MARTÍN ALEJANDRO MEZA FARÍAS",     "2020-04-14", "MASCULINO", None, None, None),  # 6 años → ELEGIBLE
    (17, 23_300_002, "ANA SOFÍA MEZA FARÍAS",            "2022-09-02", "FEMENINO",  None, None, None),  # 4 años → ELEGIBLE
    (18, 23_300_003, "LUCAS BENJAMÍN MEZA FARÍAS",       "2024-01-20", "MASCULINO", None, None, None),  # 2 años → ELEGIBLE

    # ── Hijo de Carmen Fuentes (per_id 4, emp_id 4) ─────────────────────────
    (19, 23_400_001, "SEBASTIÁN MATEO FUENTES HENRÍQUEZ","2017-08-25", "MASCULINO", None, None, None),  # 9 años → ELEGIBLE

    # ── Hijos de Roberto Miranda (per_id 5, emp_id 5) ───────────────────────
    (20, 23_500_001, "EMMA VALENTINA MIRANDA VERA",      "2019-02-14", "FEMENINO",  None, None, None),  # 7 años → ELEGIBLE
    (21, 23_500_002, "LUCAS ANDRÉS MIRANDA VERA",        "2023-05-08", "MASCULINO", None, None, None),  # 3 años → ELEGIBLE

    # ── Hija de Andrea Pinto (per_id 6, emp_id 6) ───────────────────────────
    (22, 23_600_001, "ISABELLA ANDREA PINTO CONTRERAS",  "2015-10-31", "FEMENINO",  None, None, None),  # 11 años → ELEGIBLE

    # ── Hijos de Luis Rojas (per_id 7, emp_id 7) ────────────────────────────
    (23, 23_700_001, "IGNACIO MAURICIO ROJAS PÉREZ",     "2010-12-15", "MASCULINO", None, None, None),  # 16 años → NO elegible
    (24, 23_700_002, "FERNANDA ALEJANDRA ROJAS PÉREZ",   "2015-03-18", "FEMENINO",  None, None, None),  # 11 años → ELEGIBLE

    # ── Hijos de Patricia Núñez (per_id 8, emp_id 8) ────────────────────────
    (25, 23_800_001, "ALEJANDRO EMILIO NÚÑEZ CASTRO",    "2016-07-04", "MASCULINO", None, None, None),  # 10 años → ELEGIBLE
    (26, 23_800_002, "GABRIELA CONSTANZA NÚÑEZ CASTRO",  "2014-01-22", "FEMENINO",  None, None, None),  # 12 años → ELEGIBLE

    # ── Hijo de Carlos Morales (per_id 9, emp_id 9 — INACTIVO) ─────────────
    (27, 23_900_001, "MATEO IGNACIO MORALES OLAVE",      "2018-06-30", "MASCULINO", None, None, None),  # emp inactivo
]

# Cada tupla: (emp_id, per_id, tipo_contrato, fecha_inicio, activo, fecha_baja)
EMPLEADOS = [
    (1,  1, "PLANTA",        "2010-03-01", 1, None),
    (2,  2, "CONTRATA",      "2015-06-15", 1, None),
    (3,  3, "EDUCACION",     "2008-01-10", 1, None),
    (4,  4, "PLANTA",        "2012-08-01", 1, None),
    (5,  5, "CONTRATA",      "2019-04-01", 1, None),
    (6,  6, "EDUCACION",     "2016-03-01", 1, None),
    (7,  7, "CEMENTERIO",    "2005-11-15", 1, None),
    (8,  8, "PLANTA",        "2011-07-01", 1, None),
    (9,  9, "CONTRATA",      "2018-02-01", 0, "2025-08-15"),   # DADO DE BAJA
    (10, 10, "PSICOTECNICO",  "2020-09-01", 1, None),
]

# Cada tupla: (hij_id, emp_id, per_id)
HIJOS = [
    ( 1, 1, 11),  ( 2, 1, 12),  ( 3, 1, 13),   # Pedro
    ( 4, 2, 14),  ( 5, 2, 15),                   # María Elena
    ( 6, 3, 16),  ( 7, 3, 17),  ( 8, 3, 18),    # Jorge
    ( 9, 4, 19),                                  # Carmen
    (10, 5, 20),  (11, 5, 21),                    # Roberto
    (12, 6, 22),                                  # Andrea
    (13, 7, 23),  (14, 7, 24),                    # Luis
    (15, 8, 25),  (16, 8, 26),                    # Patricia
    (17, 9, 27),                                  # Carlos (inactivo)
]

# Regalos 2025 — histórico, todos firmados
# (hij_id, año, descripcion, monto, fecha_compra, entregado, fecha_entrega, firma)
REGALOS_2025 = [
    ( 1, 2025, "MUÑECAS ARTICULADAS SET",         18_990, "2025-10-15", 1, "2025-12-20", 1),
    ( 2, 2025, "LEGO TECHNIC 42 PIEZAS",          34_990, "2025-10-15", 1, "2025-12-20", 1),
    ( 4, 2025, "TREN INTERACTIVO MADERA",         22_500, "2025-10-20", 1, "2025-12-20", 1),
    ( 6, 2025, "JUGUETE DIDÁCTICO COLORES",       15_990, "2025-10-18", 1, "2025-12-19", 1),
    ( 7, 2025, "LIBRO CUENTOS ILUSTRADO",         12_490, "2025-10-18", 1, "2025-12-19", 1),
    ( 8, 2025, "PELOTA PLAYA + PISCINA INFLABLE", 19_900, "2025-10-22", 1, "2025-12-19", 1),
    ( 9, 2025, "BICICLETA NIÑO ARO 16",           69_990, "2025-11-01", 1, "2025-12-18", 1),
    (10, 2025, "COCINA DE JUGUETE",               28_990, "2025-10-30", 1, "2025-12-19", 1),
    (11, 2025, "BLOQUES CONSTRUCCIÓN 100 PZS",    16_990, "2025-10-30", 1, "2025-12-19", 1),
    (12, 2025, "ROMPECABEZAS 500 PIEZAS",         13_490, "2025-11-05", 1, "2025-12-20", 1),
    (14, 2025, "PATINETA + CASCO SEGURIDAD",      39_990, "2025-11-02", 1, "2025-12-18", 1),
    (15, 2025, "JUEGO DE MESA FAMILIA",           24_900, "2025-11-10", 1, "2025-12-18", 1),
    (16, 2025, "TABLET NIÑOS 7 PULGADAS",         89_990, "2025-11-10", 1, "2025-12-18", 1),
    (17, 2025, "CONTROL REMOTO CAMIÓN",           31_500, "2025-10-25", 1, "2025-12-20", 1),  # emp inactivo, 2025 OK
]

# Regalos 2026 — en distintos estados para demostrar el panel
REGALOS_2026 = [
    # Estado Planificado (solo reg_año, resto NULL)
    ( 1, 2026, None,                           None,   None,           0, None,         0),  # Camila
    ( 6, 2026, None,                           None,   None,           0, None,         0),  # Martín Meza
    (12, 2026, None,                           None,   None,           0, None,         0),  # Isabella Pinto

    # Estado Comprado (descripcion + monto + fecha_compra, aún no entregado)
    ( 2, 2026, "LEGO CREATOR 3 EN 1",          42_990, "2026-02-10",   0, None,         0),  # Diego Vásquez
    ( 7, 2026, "MUÑECA INTELIGENTE SPANISH",   26_500, "2026-01-28",   0, None,         0),  # Ana Meza
    (16, 2026, "JUEGO STEAM INGENIERÍA",       38_900, "2026-02-20",   0, None,         0),  # Gabriela Núñez

    # Estado Entregado (sin firma aún)
    ( 9, 2026, "BICICLETA BMX ARO 20",         79_990, "2026-01-15",   1, "2026-02-28", 0),  # Sebastián Fuentes
    (15, 2026, "SCOOTER ELÉCTRICO NIÑO",       94_990, "2026-01-20",   1, "2026-02-28", 0),  # Alejandro Núñez

    # Estado Firmado (proceso completo)
    (10, 2026, "COCINITA + ACCESORIOS",        32_990, "2026-01-10",   1, "2026-02-15", 1),  # Emma Miranda
    (11, 2026, "PELUCHE GIGANTE 70CM",         19_990, "2026-01-10",   1, "2026-02-15", 1),  # Lucas Miranda
    ( 4, 2026, "TREN ELÉCTRICO PISTA GRANDE",  47_500, "2026-01-22",   1, "2026-02-25", 1),  # Tomás Soto

    # Sin regalo (4 hijos elegibles que el operador aún no gestionó)
    # hij_id 8  → Lucas Meza (2024, 2 años) — sin fila en regalo
    # hij_id 14 → Fernanda Rojas (2015, 11 años) — sin fila en regalo
    # (omitidos en la lista: no se insertan)
]


# ─────────────────────────────────────────────────────────────────────────────
# EJECUCIÓN
# ─────────────────────────────────────────────────────────────────────────────

def seed(conn: sqlite3.Connection) -> None:
    print("Iniciando carga de datos de demostración…")

    with conn:
        # ── Personas ─────────────────────────────────────────────────────────
        for (pid, cuerpo, nombre, fnac, sexo, salud, dir_, comuna) in PERSONAS:
            r = rut(cuerpo)
            conn.execute("""
                INSERT OR IGNORE INTO persona
                    (per_id, per_rut, per_nombre, per_fecha_nac,
                     per_sexo, per_salud, per_direccion, per_comuna)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (pid, r, nombre, fnac, sexo, salud, dir_, comuna))

        print(f"  → {len(PERSONAS)} personas insertadas")

        # ── Empleados ─────────────────────────────────────────────────────────
        for (eid, pid, contrato, finicio, activo, fbaja) in EMPLEADOS:
            conn.execute("""
                INSERT OR IGNORE INTO empleado
                    (emp_id, per_id, emp_tipo_contrato,
                     emp_fecha_inicio, emp_activo, emp_fecha_baja)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (eid, pid, contrato, finicio, activo, fbaja))

        print(f"  → {len(EMPLEADOS)} empleados insertados (1 inactivo: Carlos Morales)")

        # ── Hijos ─────────────────────────────────────────────────────────────
        for (hid, eid, pid) in HIJOS:
            conn.execute("""
                INSERT OR IGNORE INTO hijo (hij_id, emp_id, per_id)
                VALUES (?, ?, ?)
            """, (hid, eid, pid))

        print(f"  → {len(HIJOS)} hijos insertados")

        # ── Regalos 2025 (histórico) ───────────────────────────────────────────
        for (hid, año, desc, monto, fcompra, entregado, fentrega, firma) in REGALOS_2025:
            conn.execute("""
                INSERT OR IGNORE INTO regalo
                    (hij_id, reg_año, reg_descripcion, reg_monto,
                     reg_fecha_compra, reg_entregado, reg_fecha_entrega, reg_firma_recibida)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (hid, año, desc, monto, fcompra, entregado, fentrega, firma))

        print(f"  → {len(REGALOS_2025)} regalos 2025 (histórico, todos firmados)")

        # ── Regalos 2026 (año en proceso) ─────────────────────────────────────
        for (hid, año, desc, monto, fcompra, entregado, fentrega, firma) in REGALOS_2026:
            conn.execute("""
                INSERT OR IGNORE INTO regalo
                    (hij_id, reg_año, reg_descripcion, reg_monto,
                     reg_fecha_compra, reg_entregado, reg_fecha_entrega, reg_firma_recibida)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (hid, año, desc, monto, fcompra, entregado, fentrega, firma))

        print(f"  → {len(REGALOS_2026)} regalos 2026 (estados mixtos: Planificado/Comprado/Entregado/Firmado)")

    # ── Resumen ───────────────────────────────────────────────────────────────
    print()
    print("═" * 60)
    print("  RESUMEN DE DATOS CARGADOS")
    print("═" * 60)

    totales = conn.execute("""
        SELECT
            (SELECT COUNT(*) FROM empleado WHERE emp_activo = 1)   AS emp_activos,
            (SELECT COUNT(*) FROM empleado WHERE emp_activo = 0)   AS emp_inactivos,
            (SELECT COUNT(*) FROM hijo WHERE hij_activo = 1)       AS hijos_activos,
            (SELECT COUNT(*) FROM regalo WHERE reg_año = 2025)     AS regalos_2025,
            (SELECT COUNT(*) FROM regalo WHERE reg_año = 2026)     AS regalos_2026
    """).fetchone()

    print(f"  Empleados activos  : {totales['emp_activos']}")
    print(f"  Empleados inactivos: {totales['emp_inactivos']} (Carlos Morales — baja 2025-08-15)")
    print(f"  Hijos registrados  : {totales['hijos_activos']}")
    print(f"  Regalos 2025       : {totales['regalos_2025']} (histórico — todos firmados)")
    print(f"  Regalos 2026       : {totales['regalos_2026']} (en proceso)")
    print()

    estados = conn.execute("""
        SELECT
            SUM(CASE WHEN reg_firma_recibida = 1                              THEN 1 ELSE 0 END) AS firmados,
            SUM(CASE WHEN reg_entregado = 1 AND reg_firma_recibida = 0        THEN 1 ELSE 0 END) AS entregados,
            SUM(CASE WHEN reg_fecha_compra IS NOT NULL AND reg_entregado = 0  THEN 1 ELSE 0 END) AS comprados,
            SUM(CASE WHEN reg_fecha_compra IS NULL                            THEN 1 ELSE 0 END) AS planificados
        FROM regalo WHERE reg_año = 2026
    """).fetchone()

    print("  Estado regalos 2026:")
    print(f"    Planificado : {estados['planificados']}")
    print(f"    Comprado    : {estados['comprados']}")
    print(f"    Entregado   : {estados['entregados']}")
    print(f"    Firmado     : {estados['firmados']}")
    print()

    elegibles = conn.execute("""
        SELECT COUNT(*) AS n FROM v_hijos_con_edad
        WHERE (2026 - CAST(strftime('%Y', per_fecha_nac) AS INTEGER)) <= 14
    """).fetchone()
    print(f"  Hijos elegibles 2026 en vista: {elegibles['n']}")
    print("═" * 60)
    print("  Datos cargados. Ejecute la aplicación con:")
    print("    python src/bienstar/app.py")
    print("═" * 60)


if __name__ == "__main__":
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH)
    conn = configurar_conexion(conn)
    apply_schema(conn)
    seed(conn)
    conn.close()
