#### **RF-01: Gestión de Personas** ✅

> Implementado en MVP (RF-MVP-01). Se incorporan las precisiones adicionales definidas durante la implementación.

- El sistema debe almacenar RUT único con validación de dígito verificador
- Validación implementada en base de datos (constraint CHECK con UDF) y en aplicación
- El RUT se almacena sin puntos ni guión, K mayúscula. Formato interno: `123456785` o `12345678K`
- Nombre completo sin restricciones de formato (tildes y ñ se almacenan normalmente)
- **Búsqueda no sensible a mayúsculas, minúsculas ni tildes** (incorporado en MVP)
- Fecha de nacimiento obligatoria, debe ser anterior a fecha actual
- Sexo: Masculino o Femenino
- Sistema de salud seleccionado desde catálogo extensible (no ENUM fijo)
- Dirección y comuna son opcionales, solo para referencia de contacto
- La edad NO se almacena, se calcula dinámicamente en consultas

#### **RF-02: Gestión de Empleados** ✅

> Implementado en MVP (RF-MVP-02). Se incorporan las precisiones adicionales definidas durante la implementación.

- Cada empleado debe vincularse a una persona única (relación 1:1)
- Tipos de contrato: Planta, Contrata, Educación, Cementerio, Jubilado, Psicotécnico
- Fecha de ingreso obligatoria
- Sueldo base de referencia para empleados sin historial de liquidaciones
- Empleados se archivan mediante baja lógica (soft delete), nunca eliminación física
- Campo `emp_activo` controla visibilidad: TRUE = activo, FALSE = archivado
- Fecha de baja se registra automáticamente al archivar
- Vistas por defecto muestran solo empleados activos
- Historial de empleados inactivos consultable mediante vista específica
- **Al archivar empleado, sus hijos/cargas permanecen en el sistema pero no generan elegibilidad** (incorporado en MVP)

#### **RF-03: Gestión de Liquidaciones** ◻ *(Pendiente — Fase 2)*

> Prerrequisito del módulo de Asignación Familiar. Permite registrar sueldos para calcular el tramo.

<!-- Título original: "con el objetivo de validar monto que recibe por carga" -->

- Sistema permite registrar liquidación mensual por empleado
- Cada liquidación tiene período (mes/año) y monto
- Se almacena fecha de ingreso de la liquidación al sistema
- Sistema calcula automáticamente promedio de últimas 3 liquidaciones
- Si hay menos de 3 liquidaciones, promedia las disponibles
- Si no hay liquidaciones, usa sueldo base del contrato
- Historial completo de liquidaciones consultable por empleado

#### **RF-04: Gestión de Cargas Familiares** ◻ *(Pendiente — Fase 2)*

> El MVP implementó `hijo` como entidad simplificada independiente de cargas familiares.
> Esta sección especifica el modelo completo (hijos con condición de estudio + cónyuge).

**Hijo como carga:**

- Almacenar: RUT, nombre, sexo, fecha nacimiento
- Registrar fecha inicio como carga y fecha término (NULL si vigente)
- Registrar condición de estudio (estudiante o no)
- Límite de edad: 18 años si no estudia, 24 si estudia
- Sistema calcula automáticamente fecha de vencimiento por edad
- Sistema alerta cuando una carga está próxima a vencer

**Cónyuge como carga:**

- Almacenar: RUT, nombre, sexo, fecha nacimiento
- Registrar fecha inicio como carga y fecha término
- Válido solo mientras esté desempleado según consulta a SAPIER
- Registrar fecha de última verificación en SAPIER
- Sistema alerta cuando requiere reverificación de condición

**Reglas generales:**

- Una persona solo puede ser carga activa de un empleado activo a la vez
- Cargas de empleados inactivos no bloquean reasignación a otro empleado
- Al dar de baja una carga, registrar motivo: edad, transferencia, cambio de empleo, baja de empleado, eliminación manual
- Permitir transferir carga entre empleados del municipio sin eliminar historial
- Si carga se transfiere a empleado externo, se da de baja con motivo "eliminación manual"

#### **RF-05: Cálculo de Asignación Familiar** ◻ *(Pendiente — Fase 2)*

> Requiere RF-03 (liquidaciones) y RF-04 (cargas familiares completas) como prerrequisitos.

- Tramos son configurables por el operador
- Cada tramo tiene: código (A/B/C/D), rango de sueldo (min-max), monto por carga
- Tramos tienen vigencia (fecha desde - fecha hasta) para mantener historial
- Sistema permite consultar tramos históricos
- Monto de asignación = (monto del tramo) × (número de cargas activas)
- Tramo se determina usando promedio de renta (últimas 3 liquidaciones)
- Tramo D (sueldos > umbral) tiene monto $0, no genera obligación de pago
- Sistema calcula automáticamente el tramo de cada empleado según su promedio de renta
- Empleados con tipo de contrato "Jubilado" NO pueden tener cargas registradas

#### **RF-06: Gestión de Cuentas Bancarias** ◻ *(Pendiente — Fase 2)*

- Cuenta bancaria independiente de persona (puede ser de un tercero)
- Cada cuenta tiene: banco, forma de pago, número, titular (nombre y RUT), email opcional
- Número de cuenta se almacena solo con dígitos, sin guiones ni puntos, máximo 17 caracteres
- Nombre de titular con formato normal, transformación a mayúsculas/sin tildes solo al exportar
- Bancos y formas de pago vienen de catálogos oficiales con códigos fijos
- Formas de pago 02, 22 y 30 son exclusivas de BancoEstado (código 012)
- Si forma de pago es 30 (CuentaRUT), número de cuenta es el RUT del titular sin dígito verificador
- Un empleado puede tener múltiples cuentas registradas
- Para cada tipo de beneficio (asignación familiar, otros), el empleado designa una cuenta preferida
- Al cambiar cuenta preferida, registrar fecha de solicitud y observación opcional (origen de la solicitud)

#### **RF-07: Exportación de Datos** ⚡ *(Parcialmente implementado)*

> - ✅ Exportación genérica a Excel (UC-C03): implementada y transversal a todos los módulos.
> - ✅ Exportación de planilla de regalos (lista + formato de firmas): implementada en MVP UC-R09, UC-R10.
> - ◻ Plantilla Banco Estado (UC-CB03): pendiente Fase 2.
> - ◻ Exportación SAPIER (UC-CB04): pendiente, formato aún sin especificar por stakeholder.

**Plantilla Banco Estado (UC-13):**

- Formato .xlsx compatible con plantilla oficial del banco
- Columnas: RUT, NOMBRES Y APELLIDOS, BANCO, FORMA DE PAGO, Nº DE CUENTA, MONTO DEL PAGO
- Transformaciones automáticas:
    - RUT: sin puntos, con guión, K mayúscula, máximo 10 caracteres
    - Nombre: mayúsculas, sin tildes (á→A, é→E, etc.), ñ→N, máximo 60 caracteres
    - Número de cuenta: reemplazar letras por 0, sin puntos/comas/guiones, máximo 17 caracteres
    - Monto: sin decimales, sin puntos, sin signos de moneda, máximo 13 caracteres
- Solo incluir empleados activos con cargas vigentes y tramo A, B o C (excluir tramo D)
- Usar datos del titular de la cuenta preferida, no necesariamente del empleado

**Exportación SAPIER (UC-12):**

- Formato según especificación SAPIER (pendiente detalle del stakeholder)
- Incluir datos de cargas familiares validadas

**Exportación genérica a Excel (UC-16):**

- Cualquier consulta del sistema exportable a .xlsx
- Formato limpio, con encabezados, sin necesidad de procesamiento adicional
- Codificación UTF-8 sin problemas de caracteres especiales

#### **RF-08: Consultas Especiales** ⚡ *(Parcialmente implementado)*

> - ✅ Próximos cumpleaños hijos ≤14: implementado (UC-C01 / MVP UC-17).
> - ✅ Búsqueda persona por RUT o nombre: implementado (UC-E06 / MVP UC-19).
> - ⚡ Consultar teléfonos de persona: implementado opcionalmente en MVP (UC-C02 / MVP UC-18).
> - ◻ Cargas próximas a vencer: pendiente Fase 2 (UC-CF04).
> - ◻ Historial completo de cargas: pendiente Fase 2 (UC-CF05).
> - ◻ Empleados activos con asignación y monto calculado: pendiente Fase 2 (UC-AF04).

- Listar próximos cumpleaños de hijos ≤14 años con fecha y días restantes
- Listar cargas próximas a vencer en los próximos N días (configurable)
- Consultar todos los teléfonos de una persona (múltiples por persona permitidos)
- Historial completo de cargas de un empleado (activas e inactivas)
- Empleados activos con asignación familiar y su monto calculado
- Empleados archivados con sus datos completos

#### **RF-09: Administración de Catálogos** ◻ *(Pendiente — Fase 2)*

- Sistemas de salud: extensible, permite agregar nuevas isapres sin modificar esquema
- Bancos: catálogo con códigos oficiales de 3 dígitos
- Formas de pago: catálogo con códigos de 2 dígitos y restricción de banco
- Tipos de beneficio: extensible para futuros módulos (ej: beneficios de jubilados)
- Todos los catálogos sin tildes en nombres (problemas con Excel)