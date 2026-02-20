# =============================================================================
# TEST 06 — Generación de archivos .xlsx con openpyxl
# Prueba: estilos, filtros automáticos, totales, formatos numéricos,
#         múltiples hojas, colores condicionales
# =============================================================================
import pytest
import pandas as pd
import sqlite3
import openpyxl
from openpyxl import Workbook, load_workbook
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side, numbers
)
from openpyxl.styles.numbers import FORMAT_NUMBER_COMMA_SEPARATED1
from openpyxl.utils import get_column_letter
from pathlib import Path


# =============================================================================
# Helper: Generador de Excel del sistema
# Esta clase representa la funcionalidad real de exportación.
# =============================================================================
class ExcelExporter:
    """
    Genera archivos .xlsx formateados para el sistema de regalos.
    Centraliza estilos y formatos para consistencia.
    """

    # Paleta de colores del sistema
    COLOR_HEADER    = "1F4E79"   # Azul oscuro municipal
    COLOR_ENTREGADO = "C6EFCE"   # Verde claro
    COLOR_PENDIENTE = "FFEB9C"   # Amarillo claro
    COLOR_TOTAL     = "BDD7EE"   # Azul claro para fila totales
    COLOR_INACTIVO  = "F2F2F2"   # Gris para empleados inactivos

    def _estilo_header(self) -> dict:
        return {
            "font":      Font(bold=True, color="FFFFFF", size=11),
            "fill":      PatternFill("solid", fgColor=self.COLOR_HEADER),
            "alignment": Alignment(horizontal="center", vertical="center", wrap_text=True),
            "border":    self._border_delgado(),
        }

    def _border_delgado(self):
        lado = Side(style="thin", color="BFBFBF")
        return Border(left=lado, right=lado, top=lado, bottom=lado)

    def exportar_lista_regalos(
        self,
        df: pd.DataFrame,
        filepath: str,
        periodo: str = "2024",
        presupuesto: float = 500000.0
    ) -> str:
        """
        Genera el reporte principal de regalos con:
        - Encabezado con título y período
        - Tabla con filtros automáticos
        - Fila de totales
        - Colores por estado
        - Segunda hoja con resumen por departamento
        """
        wb = Workbook()

        # --- HOJA 1: Lista de regalos ---
        ws = wb.active
        ws.title = "Lista de Regalos"
        self._build_hoja_regalos(ws, df, periodo, presupuesto)

        # --- HOJA 2: Resumen por departamento ---
        ws2 = wb.create_sheet("Resumen Departamentos")
        self._build_hoja_resumen(ws2, df)

        wb.save(filepath)
        return filepath

    def _build_hoja_regalos(self, ws, df, periodo, presupuesto):
        # Título
        ws.merge_cells("A1:H1")
        ws["A1"] = f"MUNICIPALIDAD — REGISTRO DE REGALOS NAVIDAD {periodo}"
        ws["A1"].font      = Font(bold=True, size=14, color=self.COLOR_HEADER)
        ws["A1"].alignment = Alignment(horizontal="center")

        # Subtítulo presupuesto
        ws.merge_cells("A2:H2")
        ws["A2"] = f"Presupuesto Total: ${presupuesto:,.0f}"
        ws["A2"].font      = Font(italic=True, size=10)
        ws["A2"].alignment = Alignment(horizontal="right")

        # Fila vacía
        ws.append([])

        # Headers (fila 4)
        headers = [
            "Empleado", "Departamento", "Hijo/a",
            "Fecha Nac.", "Edad", "Descripción Regalo",
            "Valor ($)", "Estado"
        ]
        header_row = 4
        ws.append(headers)
        for col_idx, _ in enumerate(headers, start=1):
            cell = ws.cell(row=header_row, column=col_idx)
            estilo = self._estilo_header()
            cell.font      = estilo["font"]
            cell.fill      = estilo["fill"]
            cell.alignment = estilo["alignment"]
            cell.border    = estilo["border"]

        # Ajustar altura del header
        ws.row_dimensions[header_row].height = 30

        # Datos
        data_start = header_row + 1
        for _, row in df.iterrows():
            estado  = "Entregado" if row.get("entregado", 0) == 1 else "Pendiente"
            valores = [
                row.get("empleado", ""),
                row.get("departamento", ""),
                row.get("hijo", ""),
                row.get("fecha_nacimiento", ""),
                row.get("edad", ""),
                row.get("descripcion", ""),
                row.get("valor", 0),
                estado,
            ]
            ws.append(valores)

        # Formatear datos
        for row_idx in range(data_start, ws.max_row + 1):
            estado_cell = ws.cell(row=row_idx, column=8)
            color = self.COLOR_ENTREGADO if estado_cell.value == "Entregado" \
                    else self.COLOR_PENDIENTE
            fill = PatternFill("solid", fgColor=color)

            for col_idx in range(1, 9):
                cell = ws.cell(row=row_idx, column=col_idx)
                cell.border    = self._border_delgado()
                cell.alignment = Alignment(vertical="center")
                if col_idx in (7,):  # Columna valor
                    cell.number_format = '#,##0'
                cell.fill = fill

        # Fila de TOTALES
        total_row = ws.max_row + 1
        ws.cell(row=total_row, column=1, value="TOTAL").font = Font(bold=True)
        ws.merge_cells(f"A{total_row}:F{total_row}")
        total_cell = ws.cell(row=total_row, column=7)
        total_cell.value         = f"=SUM(G{data_start}:G{ws.max_row})"
        total_cell.font          = Font(bold=True)
        total_cell.number_format = '#,##0'
        total_cell.fill          = PatternFill("solid", fgColor=self.COLOR_TOTAL)

        pct_cell = ws.cell(row=total_row, column=8)
        pct_cell.value = (
            f"=COUNTIF(H{data_start}:H{ws.max_row},\"Entregado\")&\"/\"&"
            f"COUNTA(H{data_start}:H{ws.max_row})&\" entregados\""
        )
        pct_cell.font = Font(bold=True, italic=True)
        pct_cell.fill = PatternFill("solid", fgColor=self.COLOR_TOTAL)

        # Filtros automáticos
        ws.auto_filter.ref = f"A{header_row}:H{ws.max_row}"

        # Ancho de columnas
        anchos = [28, 18, 20, 14, 8, 25, 14, 14]
        for i, ancho in enumerate(anchos, start=1):
            ws.column_dimensions[get_column_letter(i)].width = ancho

        # Inmovilizar cabecera
        ws.freeze_panes = f"A{data_start}"

    def _build_hoja_resumen(self, ws, df):
        ws["A1"] = "RESUMEN POR DEPARTAMENTO"
        ws["A1"].font = Font(bold=True, size=12, color=self.COLOR_HEADER)

        ws.append([])
        headers = ["Departamento", "Total Hijos", "Entregados", "Pendientes",
                   "Valor Total", "Valor Ejecutado", "% Ejecución"]
        ws.append(headers)

        for col_idx, _ in enumerate(headers, start=1):
            cell = ws.cell(row=3, column=col_idx)
            estilo = self._estilo_header()
            cell.font      = estilo["font"]
            cell.fill      = estilo["fill"]
            cell.alignment = estilo["alignment"]

        if not df.empty and "departamento" in df.columns:
            resumen = df.groupby("departamento").agg(
                total     = ("hijo",      "count"),
                entregados = ("entregado", "sum"),
                valor_total = ("valor",   "sum"),
            ).reset_index()
            resumen["pendientes"]    = resumen["total"]     - resumen["entregados"]
            resumen["valor_ejec"]    = df[df["entregado"]==1].groupby("departamento")["valor"].sum().reindex(resumen["departamento"]).values
            resumen["pct_ejecucion"] = (resumen["entregados"] / resumen["total"] * 100).round(1)

            for _, row in resumen.iterrows():
                ws.append([
                    row["departamento"],
                    row["total"],
                    int(row["entregados"]),
                    int(row["pendientes"]),
                    row["valor_total"],
                    row.get("valor_ejec", 0) or 0,
                    f"{row['pct_ejecucion']}%",
                ])

        for col in ["E", "F"]:
            for row_idx in range(4, ws.max_row + 1):
                ws[f"{col}{row_idx}"].number_format = '#,##0'

        col_anchos = [20, 14, 14, 14, 16, 18, 14]
        for i, ancho in enumerate(col_anchos, start=1):
            ws.column_dimensions[get_column_letter(i)].width = ancho


# =============================================================================
# Fixture: DataFrame de prueba para Excel
# =============================================================================
@pytest.fixture
def df_para_excel(db_file):
    with sqlite3.connect(db_file) as conn:
        df = pd.read_sql_query("""
            SELECT
                e.nombre || ' ' || e.apellido_p  AS empleado,
                e.departamento,
                h.nombre                          AS hijo,
                h.fecha_nacimiento,
                r.descripcion,
                r.valor,
                r.entregado,
                r.fecha_entrega
            FROM regalos r
            JOIN hijos     h ON h.id = r.hijo_id
            JOIN empleados e ON e.id = h.empleado_id
            WHERE r.periodo_id = 1
        """, conn)

    hoy = pd.Timestamp.now()
    df["fecha_nac_dt"] = pd.to_datetime(df["fecha_nacimiento"])
    df["edad"] = ((hoy - df["fecha_nac_dt"]).dt.days / 365.25).astype(int)
    return df


# =============================================================================
# Tests
# =============================================================================
class TestOpenpyxlExport:

    def test_exportar_crea_archivo(self, df_para_excel, excel_dir):
        """El export debe crear un archivo .xlsx real."""
        path = str(excel_dir / "test_regalos.xlsx")
        exporter = ExcelExporter()
        exporter.exportar_lista_regalos(df_para_excel, path)

        assert Path(path).exists()
        assert Path(path).stat().st_size > 0

    def test_archivo_es_xlsx_valido(self, df_para_excel, excel_dir):
        """El archivo debe poder abrirse con openpyxl sin errores."""
        path = str(excel_dir / "test_valid.xlsx")
        exporter = ExcelExporter()
        exporter.exportar_lista_regalos(df_para_excel, path)

        wb = load_workbook(path)
        assert wb is not None
        wb.close()

    def test_tiene_dos_hojas(self, df_para_excel, excel_dir):
        """El workbook debe tener exactamente 2 hojas."""
        path = str(excel_dir / "test_sheets.xlsx")
        exporter = ExcelExporter()
        exporter.exportar_lista_regalos(df_para_excel, path)

        wb = load_workbook(path)
        assert len(wb.sheetnames) == 2
        assert "Lista de Regalos" in wb.sheetnames
        assert "Resumen Departamentos" in wb.sheetnames
        wb.close()

    def test_header_tiene_estilos(self, df_para_excel, excel_dir):
        """El encabezado de la tabla debe tener fondo azul y texto blanco."""
        path = str(excel_dir / "test_styles.xlsx")
        exporter = ExcelExporter()
        exporter.exportar_lista_regalos(df_para_excel, path)

        wb = load_workbook(path)
        ws = wb["Lista de Regalos"]

        # Fila 4 = headers
        cell_a4 = ws["A4"]
        assert cell_a4.font.bold is True
        # openpyxl puede usar prefijo FF o 00 dependiendo de la versión
        assert cell_a4.font.color.rgb.upper().endswith("FFFFFF"), \
            f"Color de fuente esperado blanco (FFFFFF), obtenido: {cell_a4.font.color.rgb}"
        assert cell_a4.fill.fgColor.rgb.upper().endswith("1F4E79"), \
            f"Color esperado terminado en 1F4E79, obtenido: {cell_a4.fill.fgColor.rgb}"
        wb.close()

    def test_filtros_automaticos_activos(self, df_para_excel, excel_dir):
        """El auto_filter debe estar configurado."""
        path = str(excel_dir / "test_autofilter.xlsx")
        exporter = ExcelExporter()
        exporter.exportar_lista_regalos(df_para_excel, path)

        wb = load_workbook(path)
        ws = wb["Lista de Regalos"]
        assert ws.auto_filter.ref is not None
        assert ws.auto_filter.ref != ""
        wb.close()

    def test_cabecera_inmovilizada(self, df_para_excel, excel_dir):
        """freeze_panes debe estar configurado para inmovilizar la cabecera."""
        path = str(excel_dir / "test_freeze.xlsx")
        exporter = ExcelExporter()
        exporter.exportar_lista_regalos(df_para_excel, path)

        wb = load_workbook(path)
        ws = wb["Lista de Regalos"]
        assert ws.freeze_panes is not None
        assert ws.freeze_panes.startswith("A")
        wb.close()

    def test_colores_por_estado(self, df_para_excel, excel_dir):
        """Filas entregadas y pendientes deben tener colores diferentes."""
        path = str(excel_dir / "test_colors.xlsx")
        exporter = ExcelExporter()
        exporter.exportar_lista_regalos(df_para_excel, path)

        wb = load_workbook(path)
        ws = wb["Lista de Regalos"]

        colores = set()
        for row in ws.iter_rows(min_row=5, max_col=8):
            estado_cell = row[7]  # columna H = Estado
            if estado_cell.value in ("Entregado", "Pendiente"):
                fill = estado_cell.fill
                if fill and fill.fgColor:
                    colores.add(fill.fgColor.rgb)

        assert len(colores) >= 2, \
            f"Se esperaban ≥2 colores, encontrados: {colores}"
        wb.close()

    def test_fila_totales_tiene_formula(self, df_para_excel, excel_dir):
        """La fila de totales debe contener una fórmula SUM en la columna valor."""
        path = str(excel_dir / "test_totals.xlsx")
        exporter = ExcelExporter()
        exporter.exportar_lista_regalos(df_para_excel, path)

        wb = load_workbook(path)  # data_only=False para ver fórmulas
        ws = wb["Lista de Regalos"]

        # Buscar celda con fórmula SUM en columna G
        suma_encontrada = False
        for row in ws.iter_rows(min_col=7, max_col=7):
            for cell in row:
                if cell.value and isinstance(cell.value, str) and cell.value.startswith("=SUM"):
                    suma_encontrada = True
                    break

        assert suma_encontrada, "No se encontró fórmula SUM en la columna de valores"
        wb.close()

    def test_ancho_columnas_configurado(self, df_para_excel, excel_dir):
        """Las columnas deben tener ancho personalizado (no el default 8)."""
        path = str(excel_dir / "test_widths.xlsx")
        exporter = ExcelExporter()
        exporter.exportar_lista_regalos(df_para_excel, path)

        wb = load_workbook(path)
        ws = wb["Lista de Regalos"]

        # La columna A (empleado) debe ser más ancha que el default
        width_a = ws.column_dimensions["A"].width
        assert width_a > 10, f"Columna A demasiado estrecha: {width_a}"
        wb.close()

    def test_exportar_dataframe_vacio(self, excel_dir):
        """Exportar un DataFrame vacío no debe lanzar excepción."""
        df_vacio = pd.DataFrame(
            columns=["empleado", "departamento", "hijo",
                     "fecha_nacimiento", "edad", "descripcion", "valor", "entregado"]
        )
        path = str(excel_dir / "test_empty.xlsx")
        exporter = ExcelExporter()
        exporter.exportar_lista_regalos(df_vacio, path)
        assert Path(path).exists()