# =============================================================================
# reportes/excel.py — Generación de planillas .xlsx con openpyxl
#
# Función principal: exportar_planilla_hijos(filas, año, ruta)
#
# Columnas exportadas (UC-14):
#   Nombre Socio | Nombre Hijo | Fecha Nacimiento | Edad Actual |
#   Edad al 31-dic [AÑO] | Sexo | Elegible [AÑO]
# =============================================================================
from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from bienstar.reportes.services import FilaHijoPlanilla

# ── Paleta de colores ─────────────────────────────────────────────────────────
_FILL_HEADER   = PatternFill("solid", fgColor="1F497D")   # azul oscuro institucional
_FILL_SI       = PatternFill("solid", fgColor="C6EFCE")   # verde suave
_FILL_NO       = PatternFill("solid", fgColor="FFC7CE")   # rojo suave
_FONT_HEADER   = Font(bold=True, color="FFFFFF", size=11)
_FONT_SI       = Font(bold=True, color="276221")
_FONT_NO       = Font(bold=True, color="9C0006")
_ALIGN_CENTER  = Alignment(horizontal="center", vertical="center")
_ALIGN_LEFT    = Alignment(horizontal="left",   vertical="center")


def exportar_planilla_hijos(
    filas: list[FilaHijoPlanilla],
    año:   int,
    ruta:  str | Path,
) -> None:
    """
    Genera un archivo .xlsx con la planilla de hijos para el año dado.

    Args:
        filas: lista de FilaHijoPlanilla (de hijos_para_planilla()).
        año:   año del proceso (se muestra en encabezados y nombre de hoja).
        ruta:  ruta completa del archivo de destino.

    El archivo se sobreescribe si ya existe.
    Lanza OSError / PermissionError si no puede escribir en la ruta.
    """
    wb = Workbook()
    ws = wb.active
    ws.title = f"Hijos {año}"
    ws.freeze_panes = "A2"   # encabezado siempre visible al hacer scroll

    # ── Encabezados ────────────────────────────────────────────────────────
    encabezados = [
        "Nombre Socio",
        "Nombre Hijo",
        "Fecha Nacimiento",
        "Edad Actual",
        f"Edad al 31-dic {año}",
        "Sexo",
        f"Elegible {año}",
    ]
    ws.append(encabezados)

    fila_header = ws[1]
    for celda in fila_header:
        celda.font      = _FONT_HEADER
        celda.fill      = _FILL_HEADER
        celda.alignment = _ALIGN_CENTER
    ws.row_dimensions[1].height = 22

    # ── Filas de datos ─────────────────────────────────────────────────────
    if not filas:
        ws.append(["Sin hijos activos registrados"])
    else:
        for f in filas:
            elegible_texto = "SÍ" if f.elegible else "NO"
            fila_num = ws.max_row + 1

            # Columna 1 — Nombre Socio
            ws.cell(row=fila_num, column=1, value=f.nombre_socio).alignment = _ALIGN_LEFT
            # Columna 2 — Nombre Hijo
            ws.cell(row=fila_num, column=2, value=f.nombre_hijo).alignment = _ALIGN_LEFT
            # Columna 3 — Fecha Nacimiento como serial Excel (no string)
            celda_fnac = ws.cell(row=fila_num, column=3, value=f.fecha_nac)
            celda_fnac.number_format = "DD/MM/YYYY"
            celda_fnac.alignment     = _ALIGN_CENTER
            # Columna 4 — Edad Actual: fórmula interna o valor precalculado
            if f.edad_actual is None:
                # Excel calcula años completos entre fecha_nac y hoy
                celda_edad = ws.cell(
                    row=fila_num,
                    column=4,
                    value=f'=DATEDIF(C{fila_num},TODAY(),"Y")',
                )
            else:
                celda_edad = ws.cell(row=fila_num, column=4, value=f.edad_actual)
            celda_edad.number_format = "0"
            celda_edad.alignment     = _ALIGN_CENTER
            # Columna 5 — Edad al 31-dic
            ws.cell(row=fila_num, column=5, value=f.edad_al_fin_año).alignment = _ALIGN_CENTER
            # Columna 6 — Sexo
            ws.cell(row=fila_num, column=6,
                    value="M" if f.sexo == "MASCULINO" else "F").alignment = _ALIGN_CENTER
            # Columna 7 — Elegible según RN-MVP-05
            celda_elegible = ws.cell(row=fila_num, column=7, value=elegible_texto)
            celda_elegible.alignment = _ALIGN_CENTER
            if f.elegible:
                celda_elegible.fill = _FILL_SI
                celda_elegible.font = _FONT_SI
            else:
                celda_elegible.fill = _FILL_NO
                celda_elegible.font = _FONT_NO

    # ── Anchos de columna ──────────────────────────────────────────────────
    _ajustar_anchos(ws)

    wb.save(ruta)


def _ajustar_anchos(ws) -> None:
    """Ajusta el ancho de cada columna al contenido más largo + margen."""
    for col_idx, col_cells in enumerate(ws.columns, start=1):
        max_len = max(
            (len(str(c.value)) if c.value is not None else 0)
            for c in col_cells
        )
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 4, 50)
