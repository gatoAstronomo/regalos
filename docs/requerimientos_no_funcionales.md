#### **RNF-01: Usabilidad**

- **Principio de diseño:** El sistema replica el flujo de trabajo actual en Excel, no lo reemplaza con abstracciones técnicas
- Interfaz con botones de acción claros: "Archivar Empleado", "Transferir Carga", "Exportar Plantilla"
- Formularios unificados que ocultan la complejidad del modelo relacional (ej: formulario "Empleado" escribe en `persona` y `empleado` transparentemente)
- Sin campos técnicos visibles (IDs, foreign keys, fechas de auditoría)
- Navegación intuitiva para operador no técnico
- Mensajes de error en lenguaje natural, sin jerga técnica
- Confirmaciones antes de acciones irreversibles (archivar, dar de baja)

#### **RNF-02: Exportación como Funcionalidad Central**

- Exportación a Excel (.xlsx) debe ser ciudadano de primera clase del sistema
- Un clic para exportar cualquier consulta, sin pasos intermedios
- Archivos generados deben abrirse directamente en Excel sin problemas de codificación
- Formato limpio con encabezados descriptivos
- Plantilla Banco Estado debe cumplir al 100% especificación oficial (rechazo del banco es inaceptable)
- Nombres de archivos exportados con nomenclatura clara: `asignacion_familiar_YYYYMM.xlsx`, `plantilla_bancoestado_YYYYMMDD.xlsx`

#### **RNF-03: Integridad de Datos**

- Validaciones críticas implementadas en dos capas: base de datos (constraints) y aplicación
- RUT con validación de dígito verificador en ambas capas
- Fechas validadas (fecha nacimiento < fecha actual, fecha inicio < fecha término si existe)
- Constraints de unicidad aplicados (RUT único, una carga activa por persona)
- Relaciones de integridad referencial estrictas con ON DELETE protegido
- Datos derivados (edad, promedio renta, fecha vencimiento) calculados en consulta, nunca almacenados

#### **RNF-04: Auditoría Simplificada**

- No se requiere log técnico de auditoría completo
- Sí se requiere trazabilidad de decisiones operativas:
    - Fecha de solicitud de cambio de cuenta
    - Observación de texto libre para justificar cambios
    - Motivo de baja de cargas
- Soft delete para empleados y cargas (nunca eliminación física)
- Historial consultable pero no editable

#### **RNF-05: Escalabilidad Futura**

- Modelo de `tipo_beneficio` permite agregar nuevos módulos sin reestructurar
- Catálogos extensibles (isapres, bancos) sin modificar esquema
- Tabla `liquidacion` preparada para futuros cálculos complejos
- Separación `persona`/`empleado` permite incorporar otros roles (jubilados, beneficiarios externos)
- Arquitectura preparada para múltiples tipos de beneficios más allá de asignación familiar

#### **RNF-06: Contexto Operativo**

- Sistema operado por una sola persona (encargada de bienestar)
- Aprox. 100 empleados + cargas familiares (escala pequeña)
- Frecuencia de uso: consultas diarias, pagos mensuales
- Canales de solicitud informales: correo electrónico, WhatsApp
- Flujo de trabajo actual completamente manual en Excel
- No hay conexión automática a sistemas externos (SAPIER, plataforma liquidaciones)
- Datos se trasvasijan manualmente entre sistemas
- Municipio pequeño/mediano sin equipo técnico de TI dedicado

#### **RNF-07: Tecnología y Despliegue**

- Sistema debe funcionar sin conexión a internet (datos sensibles, operación local)
- Base de datos SQLite o similar (autónoma, sin servidor)
- Backup automatizado de base de datos
- Interfaz web local o aplicación de escritorio (según decisión técnica posterior)
- Instalación simple, sin dependencias complejas
- Manual de usuario en español, lenguaje no técnico

#### **RNF-08: Rendimiento**

- Consultas instantáneas (escala <1000 registros totales)
- Exportación de plantillas <5 segundos
- Cálculos de tramos y promedios en tiempo real
- No se requiere optimización avanzada dado el volumen

#### **RNF-09: Seguridad y Privacidad**

- Datos personales sensibles (RUT, salud, cargas familiares)
- Acceso protegido por autenticación básica (un usuario)
- No compartir datos fuera del sistema sin autorización
- Cumplimiento implícito de normativa chilena de protección de datos personales