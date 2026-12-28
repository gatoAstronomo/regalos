#### **RF-MVP-01: Gestión de Personas**

- RUT único en todo el sistema con validación de dígito verificador
- Validación implementada en base de datos (constraint CHECK) y en aplicación
- Formato de almacenamiento: sin puntos ni guión, K mayúscula (`123456789` o `12345678K`)
- Nombre completo sin restricciones de formato (se almacena con tildes y ñ normalmente)
- En caso de busqueda debe ser no sensible a mayus minus o tildes
- Fecha de nacimiento obligatoria, debe ser anterior a fecha actual
- Sexo: Masculino o Femenino (ENUM)
- Edad NO se almacena, se calcula dinámicamente en todas las consultas
- Dirección y comuna opcionales, solo para referencia de contacto personal

#### **RF-MVP-02: Gestión de Empleados**

- Cada empleado vinculado a una persona única (relación 1:1)
- Tipos de contrato disponibles: Planta, Contrata, Educación, Cementerio, Jubilado, Psicotécnico
- Fecha de ingreso obligatoria
- Empleados se archivan mediante baja lógica (soft delete)
- Campo `emp_activo` controla visibilidad: TRUE = activo, FALSE = archivado
- Fecha de baja se registra automáticamente al archivar
- Vistas y consultas por defecto muestran solo empleados activos
- Empleados archivados consultables mediante vista específica de "historial"
- Al archivar empleado, sus hijos permanecen en el sistema pero no generan elegibilidad para regalos

#### **RF-MVP-03: Gestión de Hijos**

- Hijo es entidad independiente, NO relacionada con cargas familiares (eso es Fase 2)
- Un empleado puede tener 0 a N hijos registrados
- Cada hijo esta asociado a una persona (el mismo) y tiene RUT (único en sistema), nombre, fecha nacimiento, sexo
- Un hijo solo puede estar asociado a un empleado a la vez (UNIQUE en per_id)
- Si ambos padres trabajan en el municipio, hijo se registra bajo uno de ellos
- Hijo permanece en el sistema indefinidamente (no tiene fecha de término)
- RUT del hijo con mismas validaciones que RUT de empleado

#### **RF-MVP-04: Elegibilidad para Regalos**

- Hijo es elegible si cumple AMBAS condiciones:
    1. La Edad calculada el ultimo dia del año es menor o igual a 14 años
    2. Su empleado asociado está activo (`emp_activo = TRUE`)
- Edad se calcula comparando fecha de nacimiento con 31 de diciembre del año en curso
- Si un hijo cumple 15 años en cualquier momento del año en curso, NO es elegible ese año
- Elegibilidad se calcula dinámicamente en cada consulta, no se almacena
- Sistema debe alertar sobre hijos que cumplirán 15 años en el año actual (último año de elegibilidad)

#### **RF-MVP-05: Registro y Seguimiento de Regalos**

- Un registro de regalo por hijo por año calendario (constraint UNIQUE en hij_id + reg_año)
- Estados del ciclo de vida del regalo:
    1. **Planificado:** Registro creado, sin descripción ni monto
    2. **Comprado:** Descripción y monto registrados, fecha_compra completada
    3. **Entregado:** Flag `entregado = TRUE`, fecha_entrega registrada
    4. **Firmado:** Flag `firma_recibida = TRUE`
- Descripción del regalo: campo de texto libre sin límite de caracteres
- Formato común: múltiples artículos separados por guion (ej: "BICICLETA - CASCO - RODILLERAS")
- Monto opcional al crear registro, puede completarse después
- Monto almacenado como entero (pesos chilenos sin decimales)
- Fechas opcionales: fecha_compra, fecha_entrega (pueden ser NULL)
- Sistema permite registrar estados en cualquier orden (ej: marcar entregado antes de registrar monto si es necesario)

#### **RF-MVP-06: Control de Presupuesto**

- Sistema calcula suma total de montos de regalos por año
- Filtros disponibles: año, mes de compra, rango de fechas, estado (comprado/no comprado)
- Reporte identifica registros sin monto para que operador complete información
- Exportación de reporte de gastos a Excel con totales calculados
- Visualización de gasto acumulado vs. regalos pendientes de comprar

#### **RF-MVP-07: Generación de Documentos**

**Documento 1 - Lista completa de regalos:**

- Formato .xlsx con columnas: Nombre del Socio | Nombre Hijo(a) | Fecha de Nacimiento | Edad | Sexo | Regalo Comprado | Monto
- Edad calculada al momento de generar el documento
- Regalo Comprado puede estar vacío si aún no se registró
- Monto puede estar vacío si aún no se registró
- Ordenamiento por defecto: nombre de empleado alfabético
- Filtros aplicables: año, solo entregados, solo sin monto, etc.

**Documento 2 - Formato para firmas:**

- Formato .xlsx con exactamente dos columnas: Nombre del Socio | Nombre del Beneficiario
- Sin columnas adicionales (no incluir edad, fecha, etc.)
- Filas con altura de celda aumentada (sugerencia: 30-40 puntos) para permitir firma física
- Solo incluir registros de regalos ya entregados o próximos a entregar
- Ordenamiento por defecto: nombre de empleado alfabético

**Requisitos comunes de exportación:**

- Archivos .xlsx nativos (no CSV convertido)
- Encoding UTF-8 sin problemas de caracteres especiales (tildes, ñ)
- Encabezados en mayúsculas y centrados
- Sin necesidad de procesamiento adicional después de descargar
- Nombres de archivo descriptivos: `regalos_YYYY.xlsx`, `firmas_YYYY_MM_DD.xlsx`

#### **RF-MVP-08: Consultas Dinámicas**

- Próximos cumpleaños: lista de hijos con cumpleaños en próximos N días (N configurable por usuario, default 30)
- Cálculo de "días restantes" dinámico
- Filtro por edad máxima (≤14 para elegibilidad de regalo)
- Búsqueda de persona: por RUT exacto, RUT parcial, nombre completo, o nombre parcial
- Autocompletado en campos de búsqueda para facilitar ingreso
- Todas las consultas exportables a Excel

#### **RF-MVP-09: Gestión de Teléfonos (Opcional en MVP)**

- Múltiples teléfonos por persona (empleado o hijo)
- Formato de teléfono libre (stakeholder no requiere formato específico)
- Uso personal de la encargada, no se usa en procesos oficiales
- Puede implementarse en versión posterior del MVP si hay tiempo