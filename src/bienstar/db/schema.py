# =============================================================================
# db/schema.py — DDL del schema MVP
#
# DECISIONES DE DISEÑO DOCUMENTADAS:
#   - validar_rut NO está en CONSTRAINT CHECK porque SQLite no soporta
#     funciones custom en CHECK estático. La validación vive en connection.py
#     (create_function) y en la capa de servicio antes del INSERT. (RN-MVP-01)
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
-- ============================================================
-- TABLAS
-- ============================================================

-- Tabla persona (CORREGIDA)
CREATE TABLE IF NOT EXISTS persona (
    per_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    per_rut         VARCHAR(10) UNIQUE NOT NULL,
    per_nombre      VARCHAR(100) NOT NULL,
    per_fecha_nac   DATE NOT NULL,  -- Se recomienda usar TEXT para fechas en SQLite
    per_sexo        TEXT CHECK(per_sexo IN ('MASCULINO','FEMENINO')) NOT NULL,
    per_direccion   VARCHAR(150) NULL,
    per_comuna      VARCHAR(60)  NULL,
    -- RN-MVP-01: validar_rut se llama desde Python antes del INSERT.
    -- SQLite no soporta UDF en CHECK, por eso no está aquí.
    CONSTRAINT chk_fecha_nac_valid CHECK (
        per_fecha_nac IS DATE(per_fecha_nac, '+0 days')  -- Solo validación de formato
        -- La validación de fecha futura se mueve a un trigger
    )
);

-- Trigger para validar que la fecha de nacimiento no sea futura
CREATE TRIGGER trg_persona_fecha_nac_futura
BEFORE INSERT ON persona
FOR EACH ROW
BEGIN
    SELECT RAISE(ABORT, 'La fecha de nacimiento no puede ser futura')
    WHERE NEW.per_fecha_nac > DATE('now');
END;

-- Trigger similar para UPDATE (opcional pero recomendado)
CREATE TRIGGER trg_persona_fecha_nac_futura_update
BEFORE UPDATE ON persona
FOR EACH ROW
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

CREATE TABLE IF NOT EXISTS hijo (
    hij_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    emp_id  INTEGER NOT NULL,
    per_id  INTEGER NOT NULL UNIQUE,          -- RN-MVP-04: un hijo, un empleado
    FOREIGN KEY (emp_id) REFERENCES empleado(emp_id) ON DELETE RESTRICT,
    FOREIGN KEY (per_id) REFERENCES persona(per_id)  ON DELETE RESTRICT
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
    CONSTRAINT uk_hijo_año  UNIQUE (hij_id, reg_año),        -- RN-MVP-07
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

CREATE INDEX IF NOT EXISTS idx_empleado_activo  ON empleado(emp_activo);
CREATE INDEX IF NOT EXISTS idx_hijo_emp         ON hijo(emp_id);
CREATE INDEX IF NOT EXISTS idx_regalo_año       ON regalo(reg_año);
CREATE INDEX IF NOT EXISTS idx_regalo_entregado ON regalo(reg_entregado);

-- ============================================================
-- VISTAS
-- ============================================================

-- Vista: empleados activos (uso frecuente)
CREATE VIEW IF NOT EXISTS v_empleados_activos AS
SELECT
    e.emp_id,
    e.per_id,
    p.per_rut,
    p.per_nombre,
    p.per_fecha_nac,
    p.per_sexo,
    e.emp_tipo_contrato,
    e.emp_fecha_inicio
FROM empleado e
JOIN persona p ON e.per_id = p.per_id
WHERE e.emp_activo = 1;

-- Vista: hijos de empleados activos CON su edad calculada.
-- NOTA: NO filtra por edad máxima de elegibilidad.
--       Ese filtro se aplica en la capa de servicio (RN-MVP-05)
--       usando config.EDAD_MAX_REGALO para que sea configurable.
--
-- Criterio de edad: años cumplidos al día de hoy.
-- Fórmula: diferencia de años - 1 si aún no llegó el cumpleaños este año.
CREATE VIEW IF NOT EXISTS v_hijos_con_edad AS
SELECT
    h.hij_id,
    h.emp_id,
    h.per_id,
    p.per_rut,
    p.per_nombre,
    p.per_fecha_nac,
    p.per_sexo,
    (strftime('%Y','now') - strftime('%Y', p.per_fecha_nac)) -
        (strftime('%m-%d','now') < strftime('%m-%d', p.per_fecha_nac))
        AS edad_actual,
    ep.per_nombre AS nombre_empleado
FROM hijo h
JOIN persona p  ON h.per_id  = p.per_id
JOIN empleado e ON h.emp_id  = e.emp_id
JOIN persona ep ON e.per_id  = ep.per_id
WHERE e.emp_activo = 1;
"""