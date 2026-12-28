# =============================================================================
# db/schema.py — DDL del schema MVP
#
# DECISIONES DE DISEÑO DOCUMENTADAS:
#   - validar_rut SÍ está como CONSTRAINT CHECK usando la UDF es_rut_valido()
#     registrada en connection.py mediante create_function(). SQLite no permite
#     funciones custom en CHECK estático puro, pero sí llama funciones ya
#     registradas en la conexión. Toda conexión (producción y tests) pasa por
#     configurar_conexion() que registra la UDF, por lo que el CHECK funciona
#     de forma transparente. Esto cierra la brecha entre validación en app y BD.
#     (RN-MVP-01)
#   - v_hijos_con_edad NO filtra por edad. El filtro de elegibilidad se aplica
#     en la capa de servicio leyendo config.EDAD_MAX_REGALO. (RN-MVP-05)
#     Renombrada desde v_hijos_elegibles para reflejar su función real.
# =============================================================================


class Schema:
    def __init__(self, name: str, version: int):
        self.name = name
        self.version = version

    # -------------------------------------------------------------------------
    # DDL principal — ejecutar en orden, dentro de una transacción
    # -------------------------------------------------------------------------
    create_schema: str = """
-- =============================================================================
-- db/schema.py — DDL del schema MVP (v2)
--
-- CAMBIOS RESPECTO A v1:
--   - persona: agrega per_salud (sistema de salud previsional)
--   - persona: per_sexo cambia a 'M'/'F' en BD? NO — mantiene MASCULINO/FEMENINO
--     para legibilidad. Conversión ocurre en capa de servicio/importación.
--   - nueva tabla: carga_familiar (prefijo cf) — módulo asignación familiar
--   - carga_familiar.per_id referencia a persona (quien ES la carga)
--   - carga_familiar.emp_id referencia a empleado (quien TIENE la carga)
--   - hijo permanece sin cambios: modela exclusivamente el beneficio navideño
--
-- DECISIONES DOCUMENTADAS:
--   - salud va en persona (no en empleado): aplica a jubilados y futuras cargas
--   - cf_tipo_relacion como CHECK enum (MVP). Migrar a tabla catálogo en Fase 2
--     si el negocio necesita configurar tipos sin cambiar código.
--   - cf_condicion_especial para casos como "inválido", "estudiante regular",
--     "embarazada" — texto libre en MVP, estructurar en Fase 2
--   - per_salud referencia a catalogo_salud (texto, sin FK). La validación
--     ocurre en la capa de servicios para permitir que la operadora agregue
--     nuevas ISAPREs sin modificar el schema. No se usa FK para preservar
--     la testabilidad (los fixtures no necesitan poblar catalogo_salud).
-- =============================================================================

-- Catálogo de sistemas de salud previsional.
-- Fuente de verdad para la UI (combo desplegable) y validación en services.
-- Sin FK en persona.per_salud: validación solo en capa Python.
CREATE TABLE IF NOT EXISTS catalogo_salud (
    sal_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    sal_nombre VARCHAR(60) UNIQUE NOT NULL
);

-- Valores iniciales (ISAPREs vigentes al momento del desarrollo)
INSERT OR IGNORE INTO catalogo_salud (sal_nombre) VALUES
    ('FONASA'),
    ('BANMEDICA'),
    ('COLMENA GOLDEN CROSS'),
    ('CONSALUD'),
    ('CRUZ BLANCA'),
    ('NUEVA MASVIDA'),
    ('VIDA TRES'),
    ('ESENCIAL');

CREATE TABLE IF NOT EXISTS persona (
    per_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    per_rut         VARCHAR(10) UNIQUE NOT NULL,
    per_nombre      VARCHAR(100) NOT NULL,
    per_fecha_nac   DATE NOT NULL,
    per_sexo        TEXT CHECK(per_sexo IN ('MASCULINO','FEMENINO')) NOT NULL,
    per_salud       TEXT NULL,              -- NULL = sin registrar; validación en services
    per_direccion   VARCHAR(150) NULL,
    per_comuna      VARCHAR(60)  NULL,
    CONSTRAINT chk_fecha_nac_valid CHECK (
        per_fecha_nac IS DATE(per_fecha_nac, '+0 days')
    ),
    CONSTRAINT chk_rut_valido CHECK (
        es_rut_valido(per_rut) = 1              -- UDF registrada en configurar_conexion()
    )
);

-- Triggers fecha nacimiento (sin cambios)
CREATE TRIGGER IF NOT EXISTS trg_persona_fecha_nac_futura
BEFORE INSERT ON persona FOR EACH ROW
BEGIN
    SELECT RAISE(ABORT, 'La fecha de nacimiento no puede ser futura')
    WHERE NEW.per_fecha_nac > DATE('now');
END;

CREATE TRIGGER IF NOT EXISTS trg_persona_fecha_nac_futura_update
BEFORE UPDATE ON persona FOR EACH ROW
BEGIN
    SELECT RAISE(ABORT, 'La fecha de nacimiento no puede ser futura')
    WHERE NEW.per_fecha_nac > DATE('now');
END;

CREATE TABLE IF NOT EXISTS empleado (
    emp_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    per_id              INTEGER NOT NULL UNIQUE,
    emp_tipo_contrato   TEXT CHECK(emp_tipo_contrato IN (
                            'PLANTA','CONTRATA','EDUCACION',
                            'CEMENTERIO','JUBILADO','PSICOTECNICO')) NOT NULL,
    emp_fecha_inicio    DATE NOT NULL,
    emp_activo          BOOLEAN DEFAULT 1 NOT NULL,
    emp_fecha_baja      DATE NULL,
    FOREIGN KEY (per_id) REFERENCES persona(per_id) ON DELETE RESTRICT,
    CONSTRAINT chk_fecha_baja
        CHECK (emp_fecha_baja IS NULL OR emp_fecha_baja >= emp_fecha_inicio)
);

-- tabla hijo: modela exclusivamente el beneficio navideño.
-- Una persona puede ser hijo (navidad) Y carga familiar (asignación) sin conflicto.
--
-- DECISIÓN: hij_activo para soft delete de hijos (UC-04c).
--   Permite archivar un hijo ingresado por error sin eliminar el registro.
--   Solo permitido si no tiene regalos entregados/firmados.
--   v_hijos_con_edad filtra hij_activo=1 para que archived no genere elegibilidad.
CREATE TABLE IF NOT EXISTS hijo (
    hij_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    emp_id     INTEGER NOT NULL,
    per_id     INTEGER NOT NULL UNIQUE,
    hij_activo BOOLEAN DEFAULT 1 NOT NULL,  -- UC-04c: soft delete de hijo
    FOREIGN KEY (emp_id) REFERENCES empleado(emp_id) ON DELETE RESTRICT,
    FOREIGN KEY (per_id) REFERENCES persona(per_id)  ON DELETE RESTRICT
);

-- =============================================================================
-- NUEVA TABLA: carga_familiar
-- Módulo: Asignación Familiar
-- Separada completamente del módulo navidad (tabla hijo).
--
-- Tipos de relación según Ley de Asignación Familiar (Chile):
--   CONYUGE              — cónyuge
--   CONYUGE_EMBARAZADA   — cónyuge embarazada
--   TRABAJADORA_EMBARAZADA — la empleada misma (caso especial)
--   CONVIVIENTE_CIVIL    — AUC
--   HIJO                 — hijo/a, hijastro/a hasta 18 (o 24 si estudia)
--   HIJO_INVALIDO        — sin límite de edad
--   NIETO                — nieto/a, bisnieto/a huérfano/abandonado
--   MADRE_VIUDA          — madre viuda del empleado
--   ASCENDIENTE          — padre, madre, abuelo/a +65 años o inválido
--   MENOR_JUDICIAL       — menor bajo custodia judicial
--   MENOR_INSTITUCIONAL  — huérfano en institución del Estado
-- =============================================================================
CREATE TABLE IF NOT EXISTS carga_familiar (
    cf_id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    emp_id                  INTEGER NOT NULL,
    per_id                  INTEGER NOT NULL,      -- la persona que ES la carga
    cf_tipo_relacion        TEXT CHECK(cf_tipo_relacion IN (
                                'CONYUGE',
                                'CONYUGE_EMBARAZADA',
                                'TRABAJADORA_EMBARAZADA',
                                'CONVIVIENTE_CIVIL',
                                'HIJO',
                                'HIJO_INVALIDO',
                                'NIETO',
                                'MADRE_VIUDA',
                                'ASCENDIENTE',
                                'MENOR_JUDICIAL',
                                'MENOR_INSTITUCIONAL'
                            )) NOT NULL,
    cf_fecha_inicio         DATE NOT NULL,
    cf_fecha_termino        DATE NULL,             -- NULL = vigente
    cf_condicion_especial   TEXT NULL,             -- "estudiante regular", "inválido", etc.
                                                   -- texto libre en MVP
    cf_activo               BOOLEAN GENERATED ALWAYS AS (
                                cf_fecha_termino IS NULL
                                OR cf_fecha_termino >= DATE('now')
                            ) VIRTUAL,             -- calculado, nunca almacenado
    FOREIGN KEY (emp_id) REFERENCES empleado(emp_id) ON DELETE RESTRICT,
    FOREIGN KEY (per_id) REFERENCES persona(per_id)  ON DELETE RESTRICT,
    -- RN: un mismo per_id puede estar como carga de distintos empleados,
    -- pero NO dos veces activas para el mismo empleado con mismo tipo.
    -- La unicidad se valida en la capa de servicio (cf_fecha_termino NULL complica UNIQUE).
    CONSTRAINT chk_cf_fechas
        CHECK (cf_fecha_termino IS NULL OR cf_fecha_termino >= cf_fecha_inicio)
);

CREATE TABLE IF NOT EXISTS regalo (
    reg_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    hij_id              INTEGER NOT NULL,
    reg_año             INTEGER NOT NULL,
    reg_descripcion     TEXT    NULL,
    reg_monto           INTEGER NULL,
    reg_fecha_compra    DATE    NULL,
    reg_entregado       BOOLEAN DEFAULT 0 NOT NULL,
    reg_fecha_entrega   DATE    NULL,
    reg_firma_recibida  BOOLEAN DEFAULT 0 NOT NULL,
    FOREIGN KEY (hij_id) REFERENCES hijo(hij_id) ON DELETE RESTRICT,
    CONSTRAINT uk_hijo_año  UNIQUE (hij_id, reg_año),
    CONSTRAINT chk_año      CHECK (reg_año >= 2020 AND reg_año <= 2100),
    CONSTRAINT chk_monto    CHECK (reg_monto IS NULL OR reg_monto >= 0),
    CONSTRAINT chk_fechas   CHECK (
        reg_fecha_compra IS NULL OR reg_fecha_entrega IS NULL
        OR reg_fecha_compra <= reg_fecha_entrega
    )
);

CREATE TABLE IF NOT EXISTS telefono (
    tel_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    per_id      INTEGER NOT NULL,
    tel_numero  VARCHAR(20) NOT NULL,
    FOREIGN KEY (per_id) REFERENCES persona(per_id) ON DELETE CASCADE
);

-- ============================================================
-- ÍNDICES
-- ============================================================
CREATE INDEX IF NOT EXISTS idx_empleado_activo      ON empleado(emp_activo);
CREATE INDEX IF NOT EXISTS idx_hijo_emp             ON hijo(emp_id);
CREATE INDEX IF NOT EXISTS idx_regalo_año           ON regalo(reg_año);
CREATE INDEX IF NOT EXISTS idx_regalo_entregado     ON regalo(reg_entregado);
CREATE INDEX IF NOT EXISTS idx_cf_emp               ON carga_familiar(emp_id);
CREATE INDEX IF NOT EXISTS idx_cf_per               ON carga_familiar(per_id);
CREATE INDEX IF NOT EXISTS idx_cf_fecha_termino     ON carga_familiar(cf_fecha_termino);

-- ============================================================
-- VISTAS ACTUALIZADAS
-- ============================================================

CREATE VIEW IF NOT EXISTS v_empleados_activos AS
SELECT
    e.emp_id, e.per_id,
    p.per_rut, p.per_nombre, p.per_fecha_nac,
    p.per_sexo, p.per_salud,
    e.emp_tipo_contrato, e.emp_fecha_inicio
FROM empleado e
JOIN persona p ON e.per_id = p.per_id
WHERE e.emp_activo = 1;

-- Vista hijos navidad (sin cambios en lógica)
CREATE VIEW IF NOT EXISTS v_hijos_con_edad AS
SELECT
    h.hij_id, h.emp_id, h.per_id,
    p.per_rut, p.per_nombre, p.per_fecha_nac, p.per_sexo,
    ep.per_nombre AS nombre_empleado,
    ep.per_rut    AS rut_empleado
FROM hijo h
JOIN persona p  ON h.per_id  = p.per_id
JOIN empleado e ON h.emp_id  = e.emp_id
JOIN persona ep ON e.per_id  = ep.per_id
WHERE e.emp_activo = 1
  AND h.hij_activo  = 1;  -- UC-04c: hijos archivados no generan elegibilidad

-- Vista nueva: cargas familiares vigentes
CREATE VIEW IF NOT EXISTS v_cargas_vigentes AS
SELECT
    cf.cf_id,
    cf.emp_id,
    cf.per_id,
    ep.per_rut          AS rut_empleado,
    ep.per_nombre       AS nombre_empleado,
    cp.per_rut          AS rut_carga,
    cp.per_nombre       AS nombre_carga,
    cp.per_sexo         AS sexo_carga,
    cp.per_fecha_nac    AS fecha_nac_carga,
    (strftime('%Y','now') - strftime('%Y', cp.per_fecha_nac)) -
        (strftime('%m-%d','now') < strftime('%m-%d', cp.per_fecha_nac))
        AS edad_carga,
    cf.cf_tipo_relacion,
    cf.cf_fecha_inicio,
    cf.cf_fecha_termino,
    cf.cf_condicion_especial
FROM carga_familiar cf
JOIN empleado  e  ON cf.emp_id = e.emp_id
JOIN persona   ep ON e.per_id  = ep.per_id
JOIN persona   cp ON cf.per_id = cp.per_id
WHERE (cf.cf_fecha_termino IS NULL OR cf.cf_fecha_termino >= DATE('now'))
  AND e.emp_activo = 1;
"""