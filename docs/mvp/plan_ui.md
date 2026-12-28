# Plan de Implementación — Interfaz Gráfica PyQt6

> Documento generado a partir del panel de expertos: Ana (UX), Rodrigo (Arquitectura PyQt6), Felipe (Dominio/Negocio).
> Fecha: marzo 2026

---

## Principios Rectores (del panel)

1. **Replicar flujo de trabajo actual en Excel** — la UI debe parecer familiar, no técnica (RNF-MVP-01).
2. **openpyxl directo, sin pandas** — `QAbstractTableModel` nativo + `QSortFilterProxyModel` para sort tipo Excel.
3. **Dos capas de validación**: Capa 1 = tiempo real por campo (`editingFinished`), Capa 2 = submit completo (`.crear()`).
4. **`Err.campo`** mapea programáticamente al widget exacto sin parsear strings.
5. **Naming en español** — todos los archivos, clases y métodos UI en español.
6. **Conexión única** SQLite — se crea al inicio y se pasa como dependencia a todos los widgets.

---

## Fases

### Fase 1 — Módulo Empleados e Hijos

Cubre: UC-01, UC-02, UC-03, UC-04, UC-04b, UC-04c, UC-05

### Fase 2 — Módulo Regalos + Reportes

Cubre: UC-06 al UC-16

---

## Arquitectura de Archivos

```
src/bienstar/
├── core/
│   └── formato.py              # fecha_display, monto_display (prerrequisito de todo)
├── ui/                         # Widgets compartidos entre módulos
│   ├── __init__.py
│   ├── main_window.py          # QMainWindow con tabs de módulos
│   ├── styles.py               # QSS global del sistema
│   └── widgets/
│       ├── tabla_base.py       # ModeloTablaBase + ColumnaTabla (QAbstractTableModel)
│       ├── campo_validado.py   # CampoValidado (QLineEdit + label de error)
│       ├── search_bar.py       # BarraBusqueda (búsqueda con debounce 300ms)
│       └── toolbar_export.py   # BarraExportar (botón "Exportar a Excel")
├── empleados/
│   └── ui/
│       ├── __init__.py
│       ├── panel_empleados.py       # Vista principal QSplitter
│       ├── dialogo_nuevo_empleado.py
│       ├── dialogo_editar_empleado.py
│       ├── dialogo_nuevo_hijo.py
│       └── dialogo_editar_hijo.py
└── regalos/
    └── ui/
        ├── __init__.py
        ├── panel_regalos.py         # Fase 2
        └── dialogo_regalo.py        # Fase 2
```

---

## Contratos Arquitectónicos

### Validación en tiempo real (Capa 1)
```python
input_rut.editingFinished.connect(
    lambda: self._validar_campo("rut", NuevoEmpleadoInput.validar_rut(input_rut.text()))
)

def _validar_campo(self, campo: str, err: Err | None) -> None:
    self._campos[campo].set_error(err)
```

### Submit / guardar (Capa 2)
```python
resultado = NuevoEmpleadoInput.crear(
    rut=self._campos["rut"].texto(),
    nombre=self._campos["nombre"].texto(),
    ...
)
match resultado:
    case Ok(cmd):
        match registrar_empleado(cmd, self._conn):
            case Ok(_):  self.accept()
            case Err(e): self._campos[e.campo or ""].set_error(e)
    case Err(e):
        self._campos[e.campo].set_error(e)
        self._campos[e.campo].setFocus()
```

### Dict de widgets (todos los diálogos)
```python
self._campos: dict[str, CampoValidado] = {
    "rut":           self._input_rut,
    "nombre":        self._input_nombre,
    "fecha_nac":     self._input_fecha_nac,
    "sexo":          self._combo_sexo,
    "tipo_contrato": self._combo_contrato,
    "fecha_inicio":  self._input_fecha_inicio,
}
```

### Selección en tabla → panel derecho
```python
tabla.selectionModel().currentRowChanged.connect(self._on_empleado_seleccionado)

def _on_empleado_seleccionado(self, current, previous):
    emp = self._modelo.dato(current.row())  # EmpleadoActivoRead
    match obtener_hijos_de_empleado(emp.emp_id, self._conn):
        case Ok(hijos): self._panel_detalle.mostrar(emp, hijos)
        case Err(e):    self._panel_detalle.mostrar_error(e.mensaje)
```

---

## Módulo `core/formato.py` — Funciones de display

| Función | Entrada | Salida | Uso |
|---|---|---|---|
| `fecha_display(d)` | `date` | `"20/03/1975"` | Todas las tablas y campos |
| `fecha_desde_iso(iso)` | `"1975-03-20"` | `"20/03/1975"` | Leer desde BD |
| `fecha_a_iso(display)` | `"20/03/1975"` | `"1975-03-20"` | Guardar en BD |
| `monto_display(n)` | `int \| None` | `"$1.234.567"` o `"Sin registrar"` | Tabla regalos |
| `edad_display(d)` | `date` | `"50 años"` | Columna edad |
| `sexo_display(s)` | `"MASCULINO"` | `"M"` | Columnas compactas |
| `contrato_display(c)` | `"EDUCACION"` | `"Educación"` | Panel detalle |

---

## Widget `ModeloTablaBase` — `tabla_base.py`

```python
@dataclass
class ColumnaTabla:
    encabezado: str
    ancho: int
    extractor: Callable[[Any], str]    # recibe Read model, retorna texto display
    alineacion: Qt.AlignmentFlag = Qt.AlignmentFlag.AlignLeft

class ModeloTablaBase(QAbstractTableModel):
    # Wraps list[Any]    # headerData: usa ColumnaTabla.encabezado
    # data: usa ColumnaTabla.extractor(item)    # Paired with QSortFilterProxyModel → sort by column click
    def dato(self, fila: int) -> Any: ...           # retorna el Read model de esa fila
    def recargar(self, datos: list[Any]) -> None: ... # reemplaza datos + reset
```

---

## Widget `CampoValidado` — `campo_validado.py`

```
┌─────────────────────────────┐
│  QLineEdit                  │  ← borde rojo si error, verde si ok
│                             │
└─────────────────────────────┘
  ⚠ El RUT ingresado no es válido   ← QLabel, rojo, oculto si sin error
```

```python
class CampoValidado(QWidget):
    def texto(self) -> str: ...
    def set_texto(self, txt: str) -> None: ...
    def set_error(self, err: Err | None) -> None:
        # err=None → limpiar borde y ocultar label
        # err=Err(...) → borde rojo + mostrar err.mensaje
```

---

## Panel Principal — `panel_empleados.py`

```
┌─────────────────────────────────────────────────────────────────┐
│  [+ Nuevo Empleado]   [🔍 Buscar...]           [Exportar Excel] │  ← barra superior
├────────────────────────┬────────────────────────────────────────┤
│                        │  JUAN PÉREZ González                   │
│  Tabla empleados       │  RUT: 50.000.000-7  │ PLANTA           │
│  (QTableView)          │  Contrato desde: 01/03/2010            │
│                        │  Salud: FONASA  │ Sexo: M │ 51 años    │
│  ▶ JUAN PÉREZ          ├────────────────────────────────────────┤
│    MARÍA SOTO          │  Hijos registrados (2)                 │
│    PEDRO ALVA          │  ┌───────────────────────────────────┐ │
│    ...                 │  │ Tabla hijos (QTableView)          │ │
│                        │  └───────────────────────────────────┘ │
│                        │  [+ Agregar Hijo]  [Dar de Baja Empl.] │
└────────────────────────┴────────────────────────────────────────┘
```

**Flujo de interacción:**
1. Tabla izquierda carga con `listar_empleados_activos(conn)`
2. Click en fila → panel derecho muestra detalle + llama `obtener_hijos_de_empleado(emp_id, conn)`
3. "Nuevo Empleado" → `DialogoNuevoEmpleado` → en `accepted()`: recarga tabla
4. "Agregar Hijo" → `DialogoNuevoHijo(emp_id)` → en `accepted()`: recarga tabla hijos
5. Doble click en fila → `DialogoEditarEmpleado` pre-cargado con datos actuales

---

## Diálogo Nuevo Empleado — `dialogo_nuevo_empleado.py`

```
┌──────────────────────────────────────┐
│  Registrar Nuevo Empleado            │
├──────────────────────────────────────┤
│  RUT *          [____________]       │
│                                      │
│  Nombre completo *  [____________]   │
│                                      │
│  Fecha nacimiento * [DD/MM/AAAA]     │
│                                      │
│  Sexo *        [Masculino ▼]         │
│                                      │
│  Tipo contrato * [Planta     ▼]      │
│                                      │
│  Fecha ingreso * [DD/MM/AAAA]        │
│                                      │
│  Previsión salud [____________]      │
├──────────────────────────────────────┤
│                [Cancelar] [Guardar]  │
└──────────────────────────────────────┘
```

---

## Diálogo Nuevo Hijo — `dialogo_nuevo_hijo.py`

```
┌──────────────────────────────────────┐
│  Agregar Hijo — JUAN PÉREZ G.        │
├──────────────────────────────────────┤
│  RUT del hijo *     [____________]   │
│                                      │
│  Nombre completo *  [____________]   │
│                                      │
│  Fecha nacimiento * [DD/MM/AAAA]     │
│                                      │
│  Sexo *        [Masculino ▼]         │
├──────────────────────────────────────┤
│                [Cancelar] [Guardar]  │
└──────────────────────────────────────┘
```

---

## `main_window.py` — Estructura

```
QMainWindow
└── QWidget (central)
    └── QVBoxLayout
        ├── QLabel (título + usuario)
        └── QTabWidget
            ├── Tab "Empleados e Hijos"  → PanelEmpleados
            ├── Tab "Regalos"            → PanelRegalos (Fase 2)
            ├── Tab "Reportes"           → PanelReportes (Fase 2)
            └── Tab "Consultas"          → PanelConsultas (Fase 2)
```

---

## Exportación a Excel — Decisiones del Panel

| Decisión | Opción elegida | Razón |
|---|---|---|
| Librería | **openpyxl directo** | ya en requirements, control total del formato |
| Interfaz de datos | **list[ColumnaTabla] + list[Read model]** | elimina conversión DataFrame innecesaria |
| pandas | **Eliminar de requirements.txt** | +30MB innecesarios en instalable |
| Diálogo guardar | **QFileDialog** único | RNF-MVP-02: "un solo clic" |
| Nombre de archivo | Pre-populado con fecha | `regalos_2026.xlsx`, `proximos_cumpleanos_2026_03_01.xlsx` |

```
core/
└── exportacion.py
    ├── ColumnaExcel (remplaza ColumnaTabla para Excel, incluye formato_numero)
    └── ExportadorGenerico            # UC-16: toda tabla exportable

regalos/
└── exportacion.py
    ├── exportar_lista_regalos()      # UC-14: RF-MVP-07 doc 1
    └── exportar_formato_firmas()     # UC-15: RF-MVP-07 doc 2
```

---

## Palette de Colores y QSS

| Variable | Valor | Uso |
|---|---|---|
| `--azul-municipal` | `#1F4E79` | Headers de tablas, títulos |
| `--azul-hover` | `#2E75B6` | Hover en botones primarios |
| `--verde-ok` | `#70AD47` | Borde campo válido |
| `--rojo-error` | `#C00000` | Borde campo inválido + label error |
| `--amarillo-alerta` | `#FFEB9C` | Hijos en último año de elegibilidad |
| `--gris-fila-par` | `#F5F5F5` | Zebra striping en tablas |
| `--fondo` | `#FFFFFF` | Fondo general |

---

## Reglas de Nomenclatura (español)

| Elemento | Convención | Ejemplo |
|---|---|---|
| Archivos UI | `snake_case` español | `panel_empleados.py` |
| Clases Widget | `PascalCase` español | `PanelEmpleados`, `DialogoNuevoEmpleado` |
| Métodos privados | `_snake_case` español | `_on_empleado_seleccionado` |
| Señales custom | `snake_case` verbo | `empleado_registrado` |
| Variables locales | español descriptivo | `empleado_seleccionado`, `hijos_activos` |

---

## Consideraciones de Producción (Windows)

- `data/` carpeta en `%APPDATA%\bienstar\` (ya resuelto en `config.py`)
- PyInstaller spec ya existe en `packaging/`
- Exportación usa `QFileDialog.getSaveFileName` con directorio inicial `Documents`
- Fechas siempre en formato chileno DD/MM/AAAA en UI; ISO internamente (storage/services)
