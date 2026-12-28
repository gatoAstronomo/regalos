#### **Módulo: Gestión de Empleados e Hijos**

| ID    | Caso de Uso                        | Actor     | Descripción Detallada                                                                                                                      |
| ----- | ---------------------------------- | --------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| UC-01 | Registrar empleado                 | Encargada | Ingresar nuevo empleado: RUT, nombre, fecha nacimiento, sexo, tipo contrato, fecha ingreso. Validar RUT único y dígito verificador.        |
| UC-02 | Registrar hijo de empleado         | Encargada | Asociar hijo a empleado: RUT del hijo, nombre, fecha nacimiento, sexo. Validar que el hijo no esté ya registrado bajo otro empleado.       |
| UC-03 | Consultar hijos de empleado        | Encargada | Ver lista de todos los hijos de un empleado específico con su edad actual calculada.                                                       |
| UC-04 | Modificar datos de empleado o hijo | Encargada | Actualizar nombre, fecha nacimiento u otros datos. RUT no modificable una vez creado.                                                      |
| UC-05 | Dar de baja empleado               | Encargada | Archivar empleado (soft delete) sin eliminar datos. Empleados archivados no aparecen en listados activos pero su historial es consultable. |
|       |                                    |           |                                                                                                                                            |

#### **Módulo: Gestión de Regalos**

|ID|Caso de Uso|Actor|Descripción Detallada|
|---|---|---|---|
|UC-06|Listar hijos elegibles para regalo del año|Encargada|Mostrar todos los hijos con edad ≤14 años al año en curso de empleados activos. Indicar si ya tienen regalo planificado.|
|UC-07|Planificar regalo para hijo|Encargada|Crear registro de regalo para un hijo elegible en año específico. Opcionalmente ingresar descripción inicial del regalo planeado.|
|UC-08|Registrar compra de regalo|Encargada|Actualizar registro con descripción definitiva del regalo comprado (texto libre, puede incluir múltiples artículos separados por guion), monto gastado, y fecha de compra.|
|UC-09|Registrar entrega de regalo|Encargada|Marcar regalo como entregado, registrar fecha de entrega y confirmar si se recibió firma del empleado en comprobante.|
|UC-10|Consultar estado de regalos por año|Encargada|Ver tabla completa de regalos filtrable por año: empleado (socio), hijo (beneficiario), edad, estado (planificado/comprado/entregado/firmado), descripción, monto.|
|UC-11|Modificar o eliminar registro de regalo|Encargada|Editar datos de regalo existente o eliminarlo si fue creado por error.|

#### **Módulo: Reportes y Control de Gasto**

|ID|Caso de Uso|Actor|Descripción Detallada|
|---|---|---|---|
|UC-12|Calcular gasto total en regalos|Sistema/Encargada|Mostrar suma total de montos por año, por mes de compra, o rango de fechas. Identificar registros sin monto para completar.|
|UC-13|Generar reporte de gastos|Encargada|Reporte detallado: lista de regalos comprados con monto, subtotales por período, total general. Exportable a Excel.|

#### **Módulo: Generación de Documentos**

|ID|Caso de Uso|Actor|Descripción Detallada|
|---|---|---|---|
|UC-14|Exportar lista completa de regalos a Excel|Encargada|Generar .xlsx con columnas: Nombre Socio, Nombre Hijo(a), Fecha Nacimiento, Edad, Sexo, Regalo Comprado, Monto. Filtrable por año.|
|UC-15|Generar formato para recolección de firmas|Encargada|Generar .xlsx con solo dos columnas: Nombre del Socio, Nombre del Beneficiario. Filas con altura aumentada para espacio de firma física. Filtrable por año.|
|UC-16|Exportar cualquier consulta a Excel|Encargada|Funcionalidad transversal: cualquier tabla o resultado de consulta exportable a .xlsx con un clic.|

#### **Módulo: Consultas Especiales**

| ID    | Caso de Uso                     | Actor     | Descripción Detallada                                                                                                                          |
| ----- | ------------------------------- | --------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| UC-17 | Consultar próximos cumpleaños   | Encargada | Listar hijos con cumpleaños en los próximos N días (configurable), filtrable por edad ≤14. Mostrar días restantes. Ordenado por fecha próxima. |
| UC-18 | Consultar teléfonos de persona  | Encargada | Ver todos los teléfonos registrados de un empleado o hijo.                                                                                     |
| UC-19 | Buscar persona por RUT o nombre | Encargada | Búsqueda rápida de empleado o hijo por RUT parcial o nombre parcial.                                                                           |
