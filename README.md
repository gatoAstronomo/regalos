# Bienstar — Sistema de Bienestar Municipal

[![CI/CD](https://github.com/gatoAstronomo/regalos/actions/workflows/build.yaml/badge.svg?branch=main)](https://github.com/gatoAstronomo/regalos/actions/workflows/build.yaml)
![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![PyQt6](https://img.shields.io/badge/PyQt6-6.10-41CD52?logo=qt&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-3-003B57?logo=sqlite&logoColor=white)
![pytest](https://img.shields.io/badge/pytest-525%20tests-0A9EDC?logo=pytest&logoColor=white)

Aplicación de escritorio multiplataforma para la gestión del bienestar municipal
(empleados, hijos/cargas y regalos de fin de año), desarrollada con **PyQt6** y
**SQLite** como reemplazo de un flujo operativo basado en planillas Excel.

El proyecto aplica una **arquitectura en capas**, el patrón **Result (Ok/Err
tipado)** para manejo de errores de dominio, **TDD con pytest** y modela las
reglas críticas como **restricciones SQL** (`CHECK`, `UNIQUE`, triggers y vistas),
con una matriz de pruebas **Linux/Windows** en GitHub Actions y un **TestRunner**
empaquetado con PyInstaller para validar la compatibilidad del stack.

> Las capturas y los datos de demostración usan nombres y RUT **sintéticos**
> generados por `seed_demo.py`. El repositorio no incluye datos personales reales.

## Capturas por casos de uso

> Capturas generadas con los datos sintéticos de `seed_demo.py`.

### Vistas principales implementadas

| Empleados e Hijos | Regalos |
|---|---|
| ![Empleados e Hijos — UC-01, UC-03, UC-04, UC-05, UC-19](docs/img/01_empleados.png) | ![Regalos — UC-06, UC-07, UC-08, UC-09, UC-10, UC-14](docs/img/02_regalos.png) |
| **UC-01, UC-03, UC-04, UC-05, UC-19** — listado, búsqueda y gestión de empleados e hijos | **UC-06, UC-07, UC-08, UC-09, UC-10** — ciclo anual de regalos y acceso a exportación (UC-14) |

### Capturas detalladas por caso de uso

| Caso de uso | Captura |
|---|---|
| **UC-01 · Registrar empleado** | <img src="docs/img/uc-01-registrar-empleado.png" alt="UC-01 — Registrar empleado" width="560"> |
| **UC-02 · Registrar hijo de empleado** | <img src="docs/img/uc-02-registrar-hijo.png" alt="UC-02 — Registrar hijo de empleado" width="560"> |
| **UC-03 · Consultar hijos de empleado** | <img src="docs/img/uc-03-consultar-hijos.png" alt="UC-03 — Consultar hijos de empleado" width="560"> |
| **UC-04 · Modificar datos de empleado o hijo** | <img src="docs/img/uc-04-editar-empleado-hijo.png" alt="UC-04 — Modificar datos de empleado o hijo" width="560"> |
| **UC-05 · Dar de baja empleado** | <img src="docs/img/uc-05-baja-empleado.png" alt="UC-05 — Dar de baja empleado" width="560"> |
| **UC-06 · Listar hijos elegibles para regalo** | <img src="docs/img/uc-06-hijos-elegibles.png" alt="UC-06 — Listar hijos elegibles para regalo" width="560"> |
| **UC-07 · Planificar regalo para hijo** | <img src="docs/img/uc-07-planificar-regalo.png" alt="UC-07 — Planificar regalo para hijo" width="560"> |
| **UC-08 · Registrar compra de regalo** | <img src="docs/img/uc-08-registrar-compra.png" alt="UC-08 — Registrar compra de regalo" width="560"> |
| **UC-09 · Registrar entrega de regalo** | <img src="docs/img/uc-09-registrar-entrega.png" alt="UC-09 — Registrar entrega de regalo" width="560"> |
| **UC-14 · Exportar planilla a Excel** | <img src="docs/img/uc-14-exportar-excel.png" alt="UC-14 — Exportar planilla a Excel" width="560"> |
| **UC-19 · Buscar persona por RUT o nombre** | <img src="docs/img/uc-19-buscar-persona.png" alt="UC-19 — Buscar persona por RUT o nombre" width="560"> |

## Funcionalidades

### Módulo Empleados e Hijos
- Registro y edición de empleados con validación de **RUT** (módulo 11) en dos
  capas: tiempo real en la UI y validación completa en el modelo/servicio.
- Búsqueda por RUT o nombre **insensible a mayúsculas, minúsculas y tildes**.
- Gestión de hijos: alta, edición, archivado lógico (*soft delete*) y
  reactivación.
- Catálogo extensible de sistemas de salud (`catalogo_salud`) sin necesidad de
  modificar el schema para agregar nuevas ISAPREs.
- Baja lógica de empleados e hijos, conservando el historial y las vistas de
  solo activos.

### Módulo Regalos
- Ciclo anual de regalos por hijo/año calendario con estados
  **Sin regalo → Planificado → Comprado → Entregado → Firmado**.
- Cálculo de elegibilidad: hijo activo de empleado activo y edad al **31 de
  diciembre** del año de proceso ≤ 14 años (RN-MVP-05).
- Registro de compra, entrega y firma con validaciones de fechas y montos.
- Resumen de montos y exportación de la planilla de hijos a **Excel**
  (`openpyxl`) con formato, columna **Elegible** y fórmula `DATEDIF` como
  respaldo para la edad actual.

### Módulo Reportes
- `reportes/services.py`: proyección `FilaHijoPlanilla` con edades calculadas
  en dos contextos explícitos (`edad_hoy` vs `edad_al_31dic`).
- `reportes/excel.py`: generación de `.xlsx` con encabezados estilizados,
  fechas nativas de Excel, fila informativa si no hay hijos y colores
  condicionales para la columna Elegible.

### Núcleo (`core`)
- **Result tipado**: `Ok[T]` / `Err` con `ErrorCodigo`, mensaje para la
  operadora y `campo` para que la UI resalte el widget exacto sin parsear texto.
- Validación y limpieza de RUT, además de su registro como función SQLite (UDF)
  para los `CHECK` del schema.
- Utilidades de fechas con semántica explícita de edad y formateo para UI.

## Arquitectura

```mermaid
flowchart TD
    UI["UI PyQt6<br/>bienstar/ui · empleados/ui · regalos/ui"]
    SVC["Servicios y modelos<br/>empleados · regalos · reportes"]
    CORE["core<br/>Result · RUT · fechas · formato"]
    DB["db<br/>connection · schema · migrations"]
    SQL[(SQLite)]

    UI --> SVC
    UI --> CORE
    SVC --> CORE
    SVC --> DB
    DB --> SQL
```

| Capa / paquete | Responsabilidad |
|---|---|
| `src/bienstar/core/` | Result, validación de RUT, fechas/edad, formato de presentación |
| `src/bienstar/db/` | Conexión SQLite con UDF/PRAGMA, schema DDL, migraciones |
| `src/bienstar/empleados/` | Modelos, servicios y UI de empleados e hijos |
| `src/bienstar/regalos/` | Modelos, servicios y UI del ciclo de regalos |
| `src/bienstar/reportes/` | Consultas de planilla y exportación `.xlsx` |
| `src/bienstar/ui/` | Ventana principal, estilos QSS y widgets reutilizables |
| `packaging/` | Specs de PyInstaller para la app y el TestRunner |
| `src/tests/` | Tests unitarios, de integración y de compatibilidad |

### Modelo de datos y reglas en SQL

El schema (`src/bienstar/db/schema.py`) define las reglas de negocio como
restricciones de base de datos, no solo como validaciones de UI:

- `persona`: `UNIQUE(per_rut)`, `CHECK` de RUT mediante UDF `es_rut_valido`,
  `CHECK` de sexo y fechas, y triggers de fecha de nacimiento futura en
  `INSERT`/`UPDATE`.
- `empleado`: `UNIQUE(per_id)`, `CHECK` de tipo de contrato y coherencia
  `emp_fecha_baja >= emp_fecha_inicio`; baja lógica con `emp_activo`.
- `hijo`: `UNIQUE(per_id)` (un hijo asociado a un solo empleado), claves
  foráneas `RESTRICT` y baja lógica con `hij_activo`.
- `carga_familiar`: tabla separada para el flujo de asignación familiar, con
  `CHECK` de tipo de relación y coherencia de fechas.
- `regalo`: `UNIQUE(hij_id, reg_año)`, `CHECK` de año, monto no negativo y
  fechas de compra/entrega coherentes.
- Vistas `v_empleados_activos`, `v_hijos_con_edad` y `v_cargas_vigentes` para
  encapsular filtros de actividad y proyecciones de lectura.

## Pruebas y TDD

```bash
# Suite completa (usa pytest.ini → testpaths = src/tests)
QT_QPA_PLATFORM=offscreen pytest
```

- **525 tests pasando** en 25 archivos (`unit`, `integration` y
  `compatibility`).
- Base de datos SQLite **en memoria** por test; fixtures componibles
  (`db_con_empleados`, `db_con_hijos`, `db_con_cargas`, etc.) y filas
  sintéticas para read models.
- Tests de integridad del schema: `CHECK`, `UNIQUE`, triggers, claves foráneas
  y operaciones de dominio.
- Tests de reglas críticas de regalos, elegibilidad, ciclo de estados y casos
  borde (año distinto, hijo archivado, empleado inactivo, fechas inválidas).
- El catálogo de RUT de prueba (`src/tests/_catalogo_ruts.py`) usa rangos
  sintéticos fuera del espacio de RUT reales.

### TestRunner multiplataforma

- `src/tests/compatibility/` valida SQLite, pandas, PyQt6, openpyxl, rutas
  multiplataforma y ausencia de imports exclusivos de Linux en el código de la
  app (análisis AST en `test_07_crossplatform.py`).
- `packaging/test_runner/` empaqueta un **TestRunner** PyQt6 standalone con
  PyInstaller que ejecuta esa suite y muestra los resultados en una GUI.
- Specs:
  - `packaging/bienstar/bienstar.spec` → app principal (`bienstar.exe` en Windows).
  - `packaging/test_runner/test_runner.spec` → `SistemaRegalos_TestRunner.exe`.

## CI/CD

`.github/workflows/build.yaml` ejecuta:

1. **Matriz de tests** `ubuntu-latest` + `windows-latest` con Python 3.14,
   dependencias Qt6 en Linux y `pytest` en modo headless (`QT_QPA_PLATFORM=offscreen`).
2. **Build Windows** con PyInstaller (app principal + TestRunner), verificación
   de ejecutables y artefactos `.zip` (en tags `v*.*.*` o ejecución manual).
3. **Release** de GitHub con ambos `.zip` adjuntos al crear un tag de versión.

## Instalación y ejecución local

Requisitos: Python 3.14.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 1) Cargar datos sintéticos de demostración (opcional)
python seed_demo.py

# 2) Ejecutar la aplicación
python src/bienstar/app.py
```

En desarrollo la base de datos se crea en `data/bienstar.db` (ignorada por git).
En modo empaquetado (`sys.frozen`) la ruta se resuelve por plataforma:
`%APPDATA%/bienstar` en Windows o `$XDG_DATA_HOME/bienstar` en Linux/macOS.

## Estructura del proyecto

```text
.
├── .github/workflows/build.yaml
├── docs/                        # RF/RNF, casos de uso, reglas de negocio, plan UI
├── packaging/
│   ├── bienstar/bienstar.spec
│   └── test_runner/
├── seed_demo.py                 # datos sintéticos de demostración
├── src/
│   ├── bienstar/
│   │   ├── app.py
│   │   ├── config.py
│   │   ├── core/
│   │   ├── db/
│   │   ├── empleados/
│   │   ├── regalos/
│   │   ├── reportes/
│   │   └── ui/
│   └── tests/
│       ├── unit/
│       ├── integration/
│       └── compatibility/
├── pytest.ini
└── requirements.txt
```

## Documentación funcional

- [Requerimientos funcionales](docs/requerimientos_funcionales.md)
- [Requerimientos no funcionales](docs/requerimientos_no_funcionales.md)
- [Reglas de negocio](docs/reglas_de_negocio.md)
- [Casos de uso](docs/casos_uso.md)
- [Especificación MVP](docs/mvp/casos_uso.md)
- [Plan de UI PyQt6](docs/mvp/plan_ui.md)

## Privacidad y datos

Este repositorio es una pieza de portafolio técnico. No contiene bases de datos
reales ni planillas con información personal de la municipalidad:

- `data/*.db`, `*.xlsx`, `*.xls`, `*.jar` y `.coverage` están ignorados por git.
- `seed_demo.py` genera únicamente datos ficticios para probar la aplicación.
- Las capturas de este README fueron generadas con esos datos sintéticos.

## Alcance y siguientes pasos

El MVP implementado cubre empleados, hijos, regalos y reportes de planilla.
Los documentos de `docs/` dejan modelados los flujos futuros de liquidaciones,
cargas familiares y cuentas bancarias para una Fase 2.
