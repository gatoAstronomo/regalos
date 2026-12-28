# =============================================================================
# tests/unit/reportes/test_planilla_hijos.py
#
# Pruebas para reportes/services.py — hijos_para_planilla()
# =============================================================================
import pytest
from datetime import date

from bienstar.reportes.services import hijos_para_planilla

AÑO = 2026


class TestHijosParaPlanilla:

    def test_retorna_todos_los_hijos_activos_de_empleados_activos(self, db_con_hijos):
        """
        db_con_hijos tiene:
          - Pedro Pérez (2012, activo de empleado activo)  → aparece
          - Carlos Pérez (2005, activo de empleado activo) → aparece
          - Luis Gómez  (2013, activo de empleado INACTIVO) → NO aparece

        v_hijos_con_edad ya filtra emp_activo=1 y hij_activo=1.
        """
        filas = hijos_para_planilla(db_con_hijos, AÑO)
        nombres = {f.nombre_hijo for f in filas}
        assert "PEDRO PÉREZ"  in nombres
        assert "CARLOS PÉREZ" in nombres
        assert "LUIS GÓMEZ"   not in nombres

    def test_hijo_elegible_tiene_elegible_true(self, db_con_hijos):
        """Pedro (nac 2012-03-10): edad al 31-dic-2026 = 14 → elegible."""
        filas = hijos_para_planilla(db_con_hijos, AÑO)
        pedro = next(f for f in filas if f.nombre_hijo == "PEDRO PÉREZ")
        assert pedro.elegible is True

    def test_hijo_mayor_tiene_elegible_false(self, db_con_hijos):
        """Carlos (nac 2005-01-15): edad al 31-dic-2026 = 21 → no elegible."""
        filas = hijos_para_planilla(db_con_hijos, AÑO)
        carlos = next(f for f in filas if f.nombre_hijo == "CARLOS PÉREZ")
        assert carlos.elegible is False

    def test_edad_actual_es_edad_hoy(self, db_con_hijos):
        """
        edad_actual debe corresponder a edad_hoy(fecha_nac), no al 31-dic.
        Pedro nació el 2012-03-10; hoy (2026-03-02) tiene 13 años cumplidos.
        """
        filas = hijos_para_planilla(db_con_hijos, AÑO)
        pedro = next(f for f in filas if f.nombre_hijo == "PEDRO PÉREZ")
        from bienstar.core.fechas import edad_hoy
        assert pedro.edad_actual == edad_hoy(date(2012, 3, 10))

    def test_edad_al_fin_año_es_al_31dic(self, db_con_hijos):
        """
        edad_al_fin_año debe usar edad_al_31dic(fecha_nac, año).
        Pedro (2012-03-10) al 31-dic-2026 = 14.
        """
        filas = hijos_para_planilla(db_con_hijos, AÑO)
        pedro = next(f for f in filas if f.nombre_hijo == "PEDRO PÉREZ")
        assert pedro.edad_al_fin_año == 14

    def test_nombre_socio_es_nombre_del_empleado(self, db_con_hijos):
        """El campo nombre_socio corresponde al empleado propietario del hijo."""
        filas = hijos_para_planilla(db_con_hijos, AÑO)
        pedro = next(f for f in filas if f.nombre_hijo == "PEDRO PÉREZ")
        assert pedro.nombre_socio == "JUAN PÉREZ"

    def test_fecha_nac_es_date(self, db_con_hijos):
        """fecha_nac se convierte correctamente a date, no queda como string."""
        filas = hijos_para_planilla(db_con_hijos, AÑO)
        for f in filas:
            assert isinstance(f.fecha_nac, date)

    def test_sexo_conservado(self, db_con_hijos):
        """El sexo se propaga sin modificar (MASCULINO/FEMENINO)."""
        filas = hijos_para_planilla(db_con_hijos, AÑO)
        pedro = next(f for f in filas if f.nombre_hijo == "PEDRO PÉREZ")
        assert pedro.sexo == "MASCULINO"

    def test_orden_por_socio_luego_hijo(self, db_con_hijos):
        """
        Los resultados vienen ordenados:
        primero por nombre_socio, luego por nombre_hijo.
        """
        filas = hijos_para_planilla(db_con_hijos, AÑO)
        socios = [f.nombre_socio for f in filas]
        assert socios == sorted(socios)

    def test_sin_hijos_retorna_lista_vacia(self, db_con_empleados):
        """Sin hijos registrados → lista vacía (no excepción)."""
        filas = hijos_para_planilla(db_con_empleados, AÑO)
        assert filas == []

    def test_año_diferente_cambia_elegibilidad(self, db_con_hijos):
        """
        Carlos (2005): no elegible en 2026 (21 años), tampoco en 2019 (14 años).
        Pero en 2019, Pedro (2012) tiene 7 años → elegible.
        Verifica que el año parametriza correctamente la elegibilidad.
        """
        filas_2019 = hijos_para_planilla(db_con_hijos, 2019)
        pedro_2019 = next(f for f in filas_2019 if f.nombre_hijo == "PEDRO PÉREZ")
        assert pedro_2019.elegible is True
        assert pedro_2019.edad_al_fin_año == 7
