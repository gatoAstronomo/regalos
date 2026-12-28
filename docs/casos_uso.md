# Casos de Uso — Sistema Bienstar (Alcance Completo)

> **Leyenda de estado:**
> - ✅ **Implementado** en MVP (módulos Empleados e Hijos, Regalos)
> - ⚡ **Parcialmente implementado** en MVP
> - ◻ **Pendiente** (Fase 2 en adelante)

---

## Módulo: Gestión de Empleados e Hijos ✅

> Módulo completo implementado en el MVP. Ver `docs/mvp/casos_uso.md` para
> la especificación detallada de cada UC y sus criterios de aceptación.

| ID     | Caso de Uso                        | Actor     | Estado | Notas |
| ------ | ---------------------------------- | --------- | ------ | ----- |
| UC-E01 | Registrar empleado                 | Encargada | ✅     | MVP UC-01 |
| UC-E02 | Modificar datos de empleado o hijo | Encargada | ✅     | MVP UC-04 |
| UC-E03 | Dar de baja empleado               | Encargada | ✅     | MVP UC-05 |
| UC-E04 | Registrar hijo de empleado         | Encargada | ✅     | MVP UC-02 |
| UC-E05 | Consultar hijos de empleado        | Encargada | ✅     | MVP UC-03 |
| UC-E06 | Buscar persona por RUT o nombre    | Encargada | ✅     | MVP UC-19 |

---

## Módulo: Gestión de Regalos ✅

> Módulo completo implementado en el MVP. Ver `docs/mvp/casos_uso.md` para
> la especificación detallada, incluyendo el ciclo de vida del regalo
> (Planificado → Comprado → Entregado → Firmado).

| ID     | Caso de Uso                            | Actor     | Estado | Notas |
| ------ | -------------------------------------- | --------- | ------ | ----- |
| UC-R01 | Listar hijos elegibles para regalo     | Encargada | ✅     | MVP UC-06 |
| UC-R02 | Planificar regalo para hijo            | Encargada | ✅     | MVP UC-07 |
| UC-R03 | Registrar compra de regalo             | Encargada | ✅     | MVP UC-08 |
| UC-R04 | Registrar entrega de regalo            | Encargada | ✅     | MVP UC-09 |
| UC-R05 | Consultar estado de regalos por año    | Encargada | ✅     | MVP UC-10 |
| UC-R06 | Modificar o eliminar registro de regalo| Encargada | ✅     | MVP UC-11 |
| UC-R07 | Calcular gasto total en regalos        | Sistema   | ✅     | MVP UC-12 |
| UC-R08 | Generar reporte de gastos              | Encargada | ✅     | MVP UC-13 |
| UC-R09 | Exportar lista completa de regalos     | Encargada | ✅     | MVP UC-14 |
| UC-R10 | Generar formato para recolección de firmas | Encargada | ✅  | MVP UC-15 |

---

## Módulo: Consultas y Reportes ⚡

| ID     | Caso de Uso                         | Actor     | Estado | Notas |
| ------ | ----------------------------------- | --------- | ------ | ----- |
| UC-C01 | Consultar próximos cumpleaños ≤14   | Encargada | ✅     | MVP UC-17 |
| UC-C02 | Consultar teléfonos de una persona  | Encargada | ⚡     | MVP UC-18 (implementado opcional) |
| UC-C03 | Exportar cualquier consulta a Excel | Encargada | ✅     | MVP UC-16; transversal a todos los módulos |

---

## Módulo: Gestión de Liquidaciones ◻

> Prerrequisito del módulo de Asignación Familiar.
> Permite registrar los sueldos mensuales que se usan para calcular el tramo.

| ID     | Caso de Uso                         | Actor     | Estado | Notas |
| ------ | ----------------------------------- | --------- | ------ | ----- |
| UC-L01 | Registrar liquidación mensual       | Encargada | ◻      | RF-03 |
| UC-L02 | Consultar historial de liquidaciones| Encargada | ◻      | RF-03 |
| UC-L03 | Calcular promedio de renta          | Sistema   | ◻      | RN-01, RN-13; auto al consultar tramo |

---

## Módulo: Gestión de Cargas Familiares ◻

> Amplía la entidad "hijo" del MVP hacia el modelo completo de cargas
> (hijos con condición de estudio, cónyuge desempleado según SAPIER).

| ID     | Caso de Uso                              | Actor     | Estado | Notas |
| ------ | ---------------------------------------- | --------- | ------ | ----- |
| UC-CF01 | Agregar carga familiar (hijo o cónyuge) | Encargada | ◻      | RF-04; RN-02, RN-03, RN-04, RN-06 |
| UC-CF02 | Transferir carga entre empleados         | Encargada | ◻      | RF-04; RN-12 |
| UC-CF03 | Dar de baja carga familiar               | Encargada | ◻      | RF-04; registrar motivo |
| UC-CF04 | Consultar cargas próximas a vencer       | Encargada | ◻      | RF-08; alerta edad o condición SAPIER |
| UC-CF05 | Consultar historial de cargas de empleado| Encargada | ◻      | RF-08 |

---

## Módulo: Asignación Familiar ◻

> Calcula cuánto debe pagarse a cada empleado por concepto de asignación
> familiar según su tramo (A/B/C/D), determinado por promedio de renta.

| ID     | Caso de Uso                                  | Actor     | Estado | Notas |
| ------ | -------------------------------------------- | --------- | ------ | ----- |
| UC-AF01 | Administrar tramos de asignación            | Encargada | ◻      | RF-05; tramos con vigencia histórica |
| UC-AF02 | Calcular tramo actual de empleado           | Sistema   | ◻      | RF-05; requiere UC-L03 |
| UC-AF03 | Calcular monto de asignación por empleado   | Sistema   | ◻      | RF-05; tramo × cargas activas |
| UC-AF04 | Consultar empleados con asignación activa   | Encargada | ◻      | RF-05; lista con tramo y monto calculado |

---

## Módulo: Cuentas Bancarias y Pagos ◻

| ID     | Caso de Uso                                  | Actor     | Estado | Notas |
| ------ | -------------------------------------------- | --------- | ------ | ----- |
| UC-CB01 | Registrar cuenta bancaria                   | Encargada | ◻      | RF-06; RN-07, RN-08, RN-10 |
| UC-CB02 | Establecer cuenta preferida para beneficio  | Encargada | ◻      | RF-06; registrar fecha y observación |
| UC-CB03 | Generar plantilla de pagos Banco Estado      | Encargada | ◻      | RF-07; RN-09, RN-11; excluir tramo D |
| UC-CB04 | Exportar datos para SAPIER                   | Encargada | ◻      | RF-07; formato pendiente de stakeholder |

---

## Módulo: Administración del Sistema ◻

| ID     | Caso de Uso                | Actor     | Estado | Notas |
| ------ | -------------------------- | --------- | ------ | ----- |
| UC-AS01 | Administrar catálogos     | Encargada | ◻      | RF-09; bancos, isapres, formas de pago |
