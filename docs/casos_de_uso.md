
#### **Módulo: Gestión de Empleados**

|ID|Caso de Uso|Descripción|Actores|
|---|---|---|---|
|UC-01|Registrar empleado|Ingresar nuevo empleado con sus datos personales y contractuales|Encargada Bienestar|
|UC-02|Dar de baja empleado|Archivar empleado desvinculado sin eliminar sus datos históricos|Encargada Bienestar|
|UC-18|Registrar liquidación mensual|Ingresar el monto de liquidación de un empleado para un período específico|Encargada Bienestar|
|UC-19|Consultar historial liquidaciones|Ver todas las liquidaciones registradas de un empleado|Encargada Bienestar|

#### **Módulo: Gestión de Cargas Familiares**

|ID|Caso de Uso|Descripción|Actores|
|---|---|---|---|
|UC-03|Agregar carga familiar|Registrar hijo o cónyuge como carga, validando requisitos según tipo|Encargada Bienestar|
|UC-04|Transferir carga entre empleados|Cambiar una carga de un empleado a otro dentro del municipio|Encargada Bienestar|
|UC-05|Dar de baja carga|Archivar carga por vencimiento, transferencia externa o cambio de estado|Encargada Bienestar|
|UC-06|Consultar cargas próximas a vencer|Listar cargas que vencerán en los próximos N días según reglas de edad o condición|Encargada Bienestar|
|UC-11|Consultar historial de cargas|Ver todas las cargas que ha tenido un empleado, activas e inactivas|Encargada Bienestar|

#### **Módulo: Asignación Familiar**

|ID|Caso de Uso|Descripción|Actores|
|---|---|---|---|
|UC-07|Consultar empleados con asignación activa|Listar empleados con cargas vigentes, su tramo y monto calculado|Encargada Bienestar|
|UC-08|Calcular monto de asignación por empleado|Determinar monto total según tramo y número de cargas activas|Sistema|
|UC-20|Calcular promedio de renta|Calcular automáticamente el promedio de las últimas 3 liquidaciones|Sistema|
|UC-09|Administrar tramos de asignación|Crear, modificar o cerrar tramos con sus rangos y montos|Encargada Bienestar|

#### **Módulo: Cuentas Bancarias y Pagos**

|ID|Caso de Uso|Descripción|Actores|
|---|---|---|---|
|UC-17|Registrar cuenta bancaria|Ingresar cuenta de destino con titular, banco y forma de pago|Encargada Bienestar|
|UC-21|Establecer cuenta preferida para beneficio|Asociar una cuenta como destino de pago para asignación familiar u otro beneficio|Encargada Bienestar|
|UC-13|Generar plantilla de pagos Banco Estado|Exportar archivo .xlsx con formato oficial para carga en plataforma del banco|Encargada Bienestar|
|UC-12|Exportar datos para SAPIER|Generar archivo con formato requerido por sistema gubernamental SAPIER|Encargada Bienestar|

#### **Módulo: Consultas y Reportes**

|ID|Caso de Uso|Descripción|Actores|
|---|---|---|---|
|UC-10|Consultar teléfonos de una persona|Ver todos los teléfonos registrados de un empleado o carga|Encargada Bienestar|
|UC-14|Consultar cumpleaños de hijos ≤14 años|Listar próximos cumpleaños para gestión de regalos|Encargada Bienestar|
|UC-16|Exportar consulta a Excel|Exportar resultado de cualquier consulta a formato .xlsx|Encargada Bienestar|

#### **Módulo: Administración del Sistema**

| ID    | Caso de Uso           | Descripción                                                            | Actores             |
| ----- | --------------------- | ---------------------------------------------------------------------- | ------------------- |
| UC-15 | Administrar catálogos | Mantener tablas de bancos, isapres, formas de pago, tipos de beneficio | Encargada Bienestar |