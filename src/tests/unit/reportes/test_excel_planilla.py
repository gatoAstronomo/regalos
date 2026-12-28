# =============================================================================
# tests/unit/reportes/test_excel_planilla.py
#
# Pruebas para reportes/excel.py — exportar_planilla_hijos()
# =============================================================================
from datetime import date

from openpyxl import load_workbook

from bienstar.reportes.excel import exportar_planilla_hijos
from bienstar.reportes.services import FilaHijoPlanilla


def _filas_demo():
    return [
        FilaHijoPlanilla(
            nombre_socio="JUAN PÉREZ",
            nombre_hijo="PEDRO PÉREZ",
            fecha_nac=date(2012, 3, 10),
            edad_actual=14,
            edad_al_fin_año=14,
            sexo="MASCULINO",
            elegible=True,
        ),
        FilaHijoPlanilla(
            nombre_socio="JUAN PÉREZ",
            nombre_hijo="CARLOS PÉREZ",
            fecha_nac=date(2005, 1, 15),
            edad_actual=21,
            edad_al_fin_año=21,
            sexo="MASCULINO",
            elegible=False,
        ),
    ]


class TestExportarPlanillaHijos:

    def test_genera_hoja_con_encabezados_y_columna_elegible(self, tmp_path):
        ruta = tmp_path / "planilla.xlsx"
        exportar_planilla_hijos(_filas_demo(), 2026, ruta)

        wb = load_workbook(ruta)
        assert "Hijos 2026" in wb.sheetnames
        ws = wb["Hijos 2026"]

        encabezados = [c.value for c in ws[1]]
        assert encabezados == [
            "Nombre Socio",
            "Nombre Hijo",
            "Fecha Nacimiento",
            "Edad Actual",
            "Edad al 31-dic 2026",
            "Sexo",
            "Elegible 2026",
        ]

    def test_marca_elegible_si_y_no(self, tmp_path):
        ruta = tmp_path / "planilla.xlsx"
        exportar_planilla_hijos(_filas_demo(), 2026, ruta)

        ws = load_workbook(ruta)["Hijos 2026"]
        assert ws.cell(row=2, column=2).value == "PEDRO PÉREZ"
        assert ws.cell(row=2, column=7).value == "SÍ"
        assert ws.cell(row=3, column=2).value == "CARLOS PÉREZ"
        assert ws.cell(row=3, column=7).value == "NO"

    def test_edad_actual_none_usa_formula_datedif(self, tmp_path):
        fila = FilaHijoPlanilla(
            nombre_socio="JUAN PÉREZ",
            nombre_hijo="PEDRO PÉREZ",
            fecha_nac=date(2012, 3, 10),
            edad_actual=None,
            edad_al_fin_año=14,
            sexo="MASCULINO",
            elegible=True,
        )
        ruta = tmp_path / "planilla_formula.xlsx"
        exportar_planilla_hijos([fila], 2026, ruta)

        ws = load_workbook(ruta)["Hijos 2026"]
        assert ws.cell(row=2, column=4).value == '=DATEDIF(C2,TODAY(),"Y")'

    def test_sin_filas_escribe_mensaje_informativo(self, tmp_path):
        ruta = tmp_path / "planilla_vacia.xlsx"
        exportar_planilla_hijos([], 2026, ruta)

        ws = load_workbook(ruta)["Hijos 2026"]
        assert ws.cell(row=2, column=1).value == "Sin hijos activos registrados"
