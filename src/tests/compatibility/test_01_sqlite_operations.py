# =============================================================================
# TEST 01 — Operaciones SQLite
# Prueba: CRUD completo, JOINs, filtros, reglas de negocio, integridad referencial
# =============================================================================
import pytest
import sqlite3
from datetime import date, datetime


class TestSQLiteBasico:
    """Operaciones fundamentales SELECT, INSERT, UPDATE, DELETE."""

    def test_select_todos_empleados(self, db_memory):
        cursor = db_memory.execute("SELECT COUNT(*) from empleados")
        count = cursor.fetchone()[0]
        assert count == 5, f"Esperaba 5 empleados, encontré {count}"

    def test_select_empleados_activos(self, db_memory):
        cursor = db_memory.execute(
            "SELECT COUNT(*) from empleados WHERE activo = 1"
        )
        count = cursor.fetchone()[0]
        assert count == 4, "Deben haber 4 empleados activos"

    def test_insert_empleado_nuevo(self, db_memory):
        db_memory.execute("""
            INSERT INTO empleados
                (rut, nombre, apellido_p, departamento, activo, fecha_ingreso)
            VALUES ('44444444-4', 'Roberto', 'Fuentes', 'Tecnología', 1, '2024-01-15')
        """)
        db_memory.commit()
        cursor = db_memory.execute("SELECT COUNT(*) from empleados")
        assert cursor.fetchone()[0] == 6

    def test_insert_rut_duplicado_falla(self, db_memory):
        """El campo rut tiene constraint UNIQUE."""
        with pytest.raises(sqlite3.IntegrityError):
            db_memory.execute("""
                INSERT INTO empleados
                    (rut, nombre, apellido_p, departamento, activo, fecha_ingreso)
                VALUES ('12345678-9', 'Otro', 'Apellido', 'Dept', 1, '2024-01-01')
            """)

    def test_update_empleado(self, db_memory):
        db_memory.execute(
            "UPDATE empleados SET cargo = 'Jefa de Finanzas' WHERE rut = '12345678-9'"
        )
        cursor = db_memory.execute(
            "SELECT cargo from empleados WHERE rut = '12345678-9'"
        )
        row = cursor.fetchone()
        assert row["cargo"] == "Jefa de Finanzas"

    def test_delete_hijo(self, db_memory):
        db_memory.execute("DELETE FROM hijos WHERE id = 2")
        cursor = db_memory.execute("SELECT COUNT(*) FROM hijos")
        assert cursor.fetchone()[0] == 6

    def test_foreign_key_cascade(self, db_memory):
        """
        Al eliminar un empleado, sus hijos deben eliminarse (ON DELETE CASCADE).
        NOTA: SQLite requiere PRAGMA foreign_keys = ON para activar cascadas.
        """
        db_memory.execute("PRAGMA foreign_keys = ON")
        db_memory.execute("DELETE from empleados WHERE rut = '12345678-9'")
        cursor = db_memory.execute(
            "SELECT COUNT(*) FROM hijos WHERE empleado_id = 1"
        )
        assert cursor.fetchone()[0] == 0, "Los hijos del empleado eliminado deben borrarse"


class TestSQLiteConsultasComplejas:
    """JOINs, agregaciones y vistas relevantes para el sistema."""

    def test_join_empleados_hijos(self, db_memory):
        """Lista de hijos con nombre del empleado padre."""
        cursor = db_memory.execute("""
            SELECT
                e.nombre || ' ' || e.apellido_p AS empleado,
                h.nombre                          AS hijo,
                h.fecha_nacimiento
            FROM hijos h
            JOIN empleados e ON e.id = h.empleado_id
            ORDER BY e.apellido_p, h.nombre
        """)
        rows = cursor.fetchall()
        assert len(rows) == 7
        # Verificar que el join es correcto
        nombres_empleados = {row["empleado"] for row in rows}
        assert "María González" in nombres_empleados

    def test_hijos_elegibles_menores_14(self, db_memory):
        """
        Regla de negocio crítica: solo hijos menores de 14 años reciben regalo.
        Calcula edad en base a la fecha actual.
        """
        cursor = db_memory.execute("""
            SELECT
                h.nombre,
                h.fecha_nacimiento,
                CAST(
                    (julianday('now') - julianday(h.fecha_nacimiento)) / 365.25
                AS INTEGER) AS edad_anios
            FROM hijos h
            WHERE
                CAST(
                    (julianday('now') - julianday(h.fecha_nacimiento)) / 365.25
                AS INTEGER) < 14
            ORDER BY edad_anios
        """)
        elegibles = cursor.fetchall()
        nombres_elegibles = [r["nombre"] for r in elegibles]

        # Lucas (2008 → ~16 años) y Andrés (2005 → ~19 años) NO deben aparecer
        assert "Lucas"  not in nombres_elegibles
        assert "Andrés" not in nombres_elegibles
        # Sofía, Matías, Isabella, Emilia, Diego sí deben aparecer
        assert "Sofía"  in nombres_elegibles
        assert "Emilia" in nombres_elegibles

    def test_resumen_regalos_por_empleado(self, db_memory):
        """Agregación: total gastado y pendiente por empleado."""
        cursor = db_memory.execute("""
            SELECT
                e.nombre || ' ' || e.apellido_p AS empleado,
                COUNT(r.id)                       AS total_regalos,
                SUM(CASE WHEN r.entregado = 1 THEN r.valor ELSE 0 END) AS valor_entregado,
                SUM(CASE WHEN r.entregado = 0 THEN r.valor ELSE 0 END) AS valor_pendiente
            from empleados e
            JOIN hijos     h ON h.empleado_id = e.id
            JOIN regalos   r ON r.hijo_id = h.id
            WHERE r.periodo_id = 1
            GROUP BY e.id
            ORDER BY e.apellido_p
        """)
        rows = cursor.fetchall()
        assert len(rows) >= 1

        # María González debe tener 2 regalos: 1 entregado (25000) y 1 pendiente (25000)
        maria = next((r for r in rows if "González" in r["empleado"]), None)
        assert maria is not None
        assert maria["total_regalos"] == 2
        assert maria["valor_entregado"] == 25000.00

    def test_gasto_total_periodo(self, db_memory):
        """Suma total del período para control presupuestario."""
        cursor = db_memory.execute("""
            SELECT
                p.anio,
                p.presupuesto,
                SUM(r.valor)                                    AS total_planificado,
                SUM(CASE WHEN r.entregado = 1 THEN r.valor END) AS total_ejecutado,
                p.presupuesto - SUM(r.valor)                    AS saldo_disponible
            FROM periodos p
            LEFT JOIN regalos r ON r.periodo_id = p.id
            WHERE p.id = 1
            GROUP BY p.id
        """)
        row = cursor.fetchone()
        assert row is not None
        assert row["total_planificado"] == 130000.00  # suma de los 5 regalos
        assert row["total_ejecutado"]   == 83000.00   # los 3 entregados

    def test_lista_pendientes_entrega(self, db_memory):
        """Vista de pendientes: hijos con regalo asignado pero no entregado."""
        cursor = db_memory.execute("""
            SELECT
                e.nombre || ' ' || e.apellido_p AS empleado,
                e.departamento,
                h.nombre                          AS hijo,
                r.descripcion,
                r.valor
            FROM regalos r
            JOIN hijos    h ON h.id = r.hijo_id
            JOIN empleados e ON e.id = h.empleado_id
            WHERE r.entregado = 0
              AND r.periodo_id = 1
            ORDER BY e.apellido_p
        """)
        pendientes = cursor.fetchall()
        assert len(pendientes) == 2  # Matías González y Emilia Rodríguez

    def test_registro_entrega(self, db_memory):
        """Marcar un regalo como entregado actualiza correctamente los campos."""
        db_memory.execute("""
            UPDATE regalos
            SET entregado = 1,
                fecha_entrega = '2024-12-20',
                receptor = 'María González'
            WHERE hijo_id = 2 AND periodo_id = 1
        """)
        cursor = db_memory.execute("""
            SELECT entregado, fecha_entrega, receptor
            FROM regalos WHERE hijo_id = 2 AND periodo_id = 1
        """)
        row = cursor.fetchone()
        assert row["entregado"]     == 1
        assert row["fecha_entrega"] == "2024-12-20"
        assert row["receptor"]      == "María González"

    def test_unique_regalo_por_hijo_por_periodo(self, db_memory):
        """Un hijo no puede tener dos regalos en el mismo período."""
        with pytest.raises(sqlite3.IntegrityError):
            db_memory.execute("""
                INSERT INTO regalos (hijo_id, periodo_id, descripcion, valor, entregado)
                VALUES (1, 1, 'Segundo regalo', 10000, 0)
            """)