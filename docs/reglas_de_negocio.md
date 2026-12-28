# Reglas de Negocio — Sistema Bienstar

> **Leyenda de estado:**
> - ✅ **Implementado** en MVP
> - ◻ **Pendiente** (Fase 2 en adelante)

---

## Reglas implementadas en MVP ✅

> Definidas y validadas durante la implementación del MVP.
> Ver `docs/mvp/reglas_de_negocio.md` para la especificación técnica completa.

| ID        | Regla                                                                                                                                                                   | Categoría            | Validación       |
| --------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------- | ---------------- |
| RN-MVP-01 | RUT válido con dígito verificador correcto. Algoritmo implementado en BD (constraint CHECK con UDF registrada) y en aplicación. Sustituye a RN-05.                      | Integridad de Datos  | Sistema          |
| RN-MVP-02 | RUT único en todo el sistema. Un mismo RUT no puede aparecer dos veces en tabla persona.                                                                                | Integridad de Datos  | Sistema (UNIQUE) |
| RN-MVP-03 | Empleado puede tener 0 a N hijos registrados. No hay límite superior.                                                                                                   | Gestión de Hijos     | Sistema          |
| RN-MVP-04 | Un hijo (per_id) solo puede estar asociado a un empleado a la vez. Si ambos padres trabajan en el municipio, el hijo se asocia a uno de ellos.                          | Gestión de Hijos     | Sistema (UNIQUE) |
| RN-MVP-05 | Hijo es elegible para regalo si: edad ≤14 años al 31-dic del año en curso Y su empleado asociado está activo.                                                           | Elegibilidad Regalos | Sistema          |
| RN-MVP-06 | Edad se calcula dinámicamente comparando fecha_nacimiento con fecha actual. NUNCA se almacena.                                                                          | Cálculo              | Sistema          |
| RN-MVP-07 | Un registro de regalo por hijo por año calendario. No se puede crear segundo regalo para mismo hijo en mismo año.                                                       | Gestión de Regalos   | Sistema (UNIQUE) |
| RN-MVP-08 | Descripción de regalo es texto libre. Puede contener múltiples artículos separados por guion. Sin validación de formato.                                                | Gestión de Regalos   | Operador         |
| RN-MVP-09 | Monto de regalo puede registrarse en momento distinto a la creación del registro. Monto NULL es válido hasta que se complete.                                           | Gestión de Regalos   | Operador         |
| RN-MVP-10 | Entrega de regalo requiere confirmación explícita de firma recibida del empleado (flag `firma_recibida`).                                                               | Proceso de Entrega   | Operador         |
| RN-MVP-11 | Empleados archivados (emp_activo = FALSE) no generan elegibilidad de regalos. Registros existentes se conservan pero no se pueden crear nuevos.                         | Gestión de Empleados | Sistema          |
| RN-MVP-12 | Soft delete obligatorio. Empleados e hijos NUNCA se eliminan físicamente de la base de datos. Se marcan como inactivos.                                                 | Integridad de Datos  | Sistema          |

---

## Reglas pendientes — Fase 2 ◻

### Asignación Familiar

| ID    | Regla                                                                                                                                 | Categoría           | Validación |
| ----- | ------------------------------------------------------------------------------------------------------------------------------------- | ------------------- | ---------- |
| RN-01 | Tramo de asignación determinado por promedio de renta (últimas 3 liquidaciones). Tramo D ($0 por carga) no genera obligación de pago. | Asignación Familiar | Sistema    |
| RN-13 | Promedio de renta = promedio de últimas 3 liquidaciones. Si hay <3, promediar disponibles. Si no hay ninguna, usar sueldo base.       | Asignación Familiar | Sistema    |

### Cargas Familiares

| ID    | Regla                                                                                                                                     | Categoría         | Validación         |
| ----- | ----------------------------------------------------------------------------------------------------------------------------------------- | ----------------- | ------------------ |
| RN-02 | Hijo como carga válido hasta 18 años si no estudia, hasta 24 si estudia.                                                                  | Cargas Familiares | Sistema + Operador |
| RN-03 | Cónyuge como carga válido solo mientras esté desempleado según SAPIER. Requiere verificación manual periódica.                            | Cargas Familiares | Operador           |
| RN-04 | Una persona no puede ser carga activa de dos empleados activos simultáneamente.                                                           | Cargas Familiares | Sistema            |
| RN-06 | Empleados con tipo de contrato "Jubilado" no pueden tener cargas familiares.                                                              | Cargas Familiares | Sistema            |
| RN-12 | Unicidad de carga activa: una persona solo puede ser carga de un empleado activo. Cargas de empleados inactivos no bloquean reasignación. | Cargas Familiares | Sistema            |

### Cuentas Bancarias y Exportación

| ID    | Regla                                                                                                                                       | Categoría         | Validación |
| ----- | ------------------------------------------------------------------------------------------------------------------------------------------- | ----------------- | ---------- |
| RN-07 | Formas de pago 02 (Cuenta Ahorro), 22 (Chequera Electrónica) y 30 (CuentaRUT) son exclusivas de BancoEstado (código 012).                   | Cuentas Bancarias | Sistema    |
| RN-08 | Cuando forma de pago es CuentaRUT, el número de cuenta se autocompleta con el RUT del titular sin dígito verificador.                       | Cuentas Bancarias | Sistema    |
| RN-10 | La cuenta bancaria de destino de pago puede pertenecer a un tercero distinto del empleado.                                                  | Cuentas Bancarias | Operador   |
| RN-09 | Al exportar a Banco Estado: nombre sin tildes, sin ñ, mayúsculas, truncado a 60 caracteres. Número de cuenta sin letras (reemplazar por 0). | Exportación       | Sistema    |
| RN-11 | Normalización de nombre de titular al exportar: mayúsculas, á→A, é→E, í→I, ó→O, ú→U, ñ→N.                                                  | Exportación       | Sistema    |
