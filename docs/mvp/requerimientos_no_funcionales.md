#### **RNF-MVP-01: Usabilidad**

- **Principio rector:** Replicar flujo de trabajo actual en Excel, no imponer abstracciones técnicas nuevas
- Interfaz con lenguaje natural: botones "Agregar Hijo", "Registrar Compra", "Marcar como Entregado"
- Sin campos técnicos visibles (IDs, foreign keys, timestamps internos)
- Formularios simples con campos claramente etiquetados
- Confirmaciones antes de acciones irreversibles: "¿Está segura que desea archivar a este empleado?"
- Mensajes de error en español claro: "El RUT ingresado no es válido" (no "Constraint violation on per_rut")
- Sistema debe ser operable sin capacitación técnica formal
- Manual de usuario en español, con capturas de pantalla, lenguaje no técnico

#### **RNF-MVP-02: Exportación como Funcionalidad Central**

- Exportación a Excel es funcionalidad de primera clase, no característica secundaria
- Botón "Exportar a Excel" visible en toda tabla o lista
- Un solo clic para exportar, sin diálogos complejos ni pasos intermedios
- Archivos .xlsx deben abrirse correctamente en Excel sin mensajes de advertencia
- Formato limpio: encabezados claros, columnas con ancho apropiado, sin celdas mezcladas innecesariamente
- Nombres de archivo descriptivos con fecha: `regalos_2026.xlsx`, `proximos_cumpleanos_2026_02_18.xlsx`
- Los documentos oficiales (lista de regalos, formato de firmas) deben cumplir exactamente la estructura del Excel actual del stakeholder

#### **RNF-MVP-03: Integridad de Datos**

- Validaciones críticas en dos capas: base de datos (constraints) y aplicación (UI)
- RUT: validación de dígito verificador en ambas capas
- Fechas: validación de formato y coherencia (fecha_nacimiento < fecha_actual, fecha_compra ≤ fecha_entrega si ambas existen)
- Constraints de unicidad estrictos: RUT único, un hijo por empleado por persona, un regalo por hijo por año
- Relaciones de integridad referencial con ON DELETE RESTRICT (no permitir eliminar empleado con hijos, no permitir eliminar hijo con regalos)
- Datos derivados (edad, elegibilidad) calculados en consulta, NUNCA almacenados
- Transacciones atómicas para operaciones compuestas (crear empleado = insertar en persona + insertar en empleado)

#### **RNF-MVP-04: Rendimiento**

- Sistema debe ser instantáneo para el volumen esperado (~100 empleados, ~150 hijos, ~150 regalos/año)
- Consultas de listas: < 1 segundo
- Exportación a Excel: < 3 segundos para documento completo
- Búsqueda por RUT o nombre: < 500ms
- Cálculos de edad y elegibilidad: en tiempo real, sin retraso perceptible
- No se requiere paginación (volumetría pequeña permite mostrar todo en una tabla)

#### **RNF-MVP-05: Contexto Operativo**

- **Usuario único:** Encargada de Bienestar, operadora no técnica
- **Volumetría:** ~100 empleados activos, ~150 hijos, ~150 regalos por año
- **Frecuencia de uso:** Consultas diarias, actualizaciones semanales, exportaciones mensuales
- **Canal de solicitudes:** Informal (correo, WhatsApp) - el sistema NO reemplaza estos canales, los complementa
- **Entorno:** Municipio pequeño/mediano sin equipo de TI dedicado
- **Conectividad:** Sistema debe funcionar sin internet (datos sensibles, operación local)
- **Backup:** Usuario no es técnico, backup debe ser automático o extremadamente simple

#### **RNF-MVP-06: Tecnología y Despliegue**

- Base de datos: SQLite (autónoma, sin servidor, archivo único)
- Aplicación: Web local (Flask/FastAPI) o aplicación de escritorio (Electron/Tkinter/PyQt6) según decisión técnica
- Instalación: ejecutable único o script simple, sin dependencias complejas
- Sistema operativo: Windows (típico en municipios chilenos)
- Backup automatizado: copia de archivo de BD a carpeta configurable, diario o semanal
- Versión portable preferible (no requiere instalación con privilegios de administrador)

#### **RNF-MVP-07: Seguridad y Privacidad**

- Datos personales sensibles: RUT, nombres, fechas de nacimiento de menores
- Acceso protegido con contraseña simple (un solo usuario)
- No transmitir datos fuera del equipo local sin autorización explícita
- Cumplimiento implícito de Ley 19.628 de Protección de Datos Personales (Chile)
- Archivos exportados no contienen marca de agua ni metadata que identifique al sistema
- No conectar a servicios externos de telemetría o analytics

#### **RNF-MVP-08: Mantenibilidad**

- Código documentado en español
- Separación clara entre lógica de negocio y capa de presentación
- Modelo de datos extensible para Fase 2 (asignación familiar ya está especificada)
- Catálogos preparados para extensión futura (tipo_contrato como ENUM puede cambiarse a tabla si es necesario)
- Logs de errores en archivo de texto plano para diagnóstico remoto si es necesario

#### **RNF-MVP-09: Escalabilidad Futura**

- Modelo de datos preparado para agregar módulos adicionales sin reestructuración mayor
- Tabla `persona` genérica permite agregar otros roles (jubilados, beneficiarios externos) en futuras fases
- Separación `persona`/`empleado` ya implementada para facilitar Fase 2 (asignación familiar)
- Esquema de soft delete permite auditoría histórica cuando sea necesaria en futuras fases