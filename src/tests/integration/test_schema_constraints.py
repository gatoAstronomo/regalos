# =============================================================================
# tests/integration/test_schema_constraints.py
#
# PROPÓSITO: Verificar que el SCHEMA de la BD rechaza datos inválidos
# por sí mismo, independientemente de la capa de aplicación.
#
# DIFERENCIA CON test_models.py y test_services.py:
#   test_models.py          → la APP rechaza inputs inválidos (NuevoEmpleadoInput.crear)
#   test_services.py        → el SERVICIO maneja errores que devuelve la BD (RUT duplicado)
#   test_schema_constraints → la BD rechaza inserciones inválidas aunque alguien
#                             acceda sin pasar por la app (migraciones, imports,
#                             scripts de mantenimiento, consola sqlite3)
#
# NOTA SOBRE RUT:
#   La validación de dígito verificador NO es un constraint de BD (SQLite no
#   soporta funciones custom en CHECK estático). Solo el formato y la unicidad
#   están garantizados por el schema. Ver schema.py, decisión documentada.
#
# Todos los tests usan el fixture `db` del conftest raíz:
#   BD SQLite en memoria, schema aplicado, foreign_keys ON.
# =============================================================================
import sqlite3
import pytest
from tests._catalogo_ruts import SCHEMA


# ---------------------------------------------------------------------------
# Helpers — inserción directa sin pasar por la app
# ---------------------------------------------------------------------------

def insertar_persona(db: sqlite3.Connection, **kwargs) -> int:
    """Inserta una persona válida, retorna per_id. Campos sobreescribibles."""
    defaults = {
        "per_rut":       SCHEMA[0],
        "per_nombre":    "PERSONA BASE",
        "per_fecha_nac": "1990-01-01",
        "per_sexo":      "MASCULINO",
        "per_salud":     None,
    }
    datos = {**defaults, **kwargs}
    cur = db.execute(
        """INSERT INTO persona (per_rut, per_nombre, per_fecha_nac, per_sexo, per_salud)
           VALUES (:per_rut, :per_nombre, :per_fecha_nac, :per_sexo, :per_salud)""",
        datos,
    )
    db.commit()
    return cur.lastrowid


def insertar_empleado(db: sqlite3.Connection, per_id: int, **kwargs) -> int:
    """Inserta un empleado válido sobre per_id dado. Campos sobreescribibles."""
    defaults = {
        "emp_tipo_contrato": "PLANTA",
        "emp_fecha_inicio":  "2020-01-01",
    }
    datos = {**defaults, **kwargs, "per_id": per_id}
    cur = db.execute(
        """INSERT INTO empleado (per_id, emp_tipo_contrato, emp_fecha_inicio)
           VALUES (:per_id, :emp_tipo_contrato, :emp_fecha_inicio)""",
        datos,
    )
    db.commit()
    return cur.lastrowid


def insertar_hijo(db: sqlite3.Connection, emp_id: int, **kwargs) -> int:
    """Inserta un hijo: primero crea su persona, luego la fila en hijo."""
    rut = kwargs.pop("per_rut", SCHEMA[2])
    per_id = insertar_persona(db, per_rut=rut, **kwargs)
    cur = db.execute(
        "INSERT INTO hijo (emp_id, per_id) VALUES (?, ?)", (emp_id, per_id)
    )
    db.commit()
    return cur.lastrowid


# ============================================================================
# TABLA: persona
# ============================================================================

class TestConstraintsPersona:

    def test_rut_unico(self, db):
        """per_rut tiene UNIQUE — dos personas con mismo RUT es imposible en BD."""
        insertar_persona(db, per_rut=SCHEMA[1])
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            insertar_persona(db, per_rut=SCHEMA[1])

    def test_rut_invalido_rechazado_por_bd(self, db):
        """
        chk_rut_valido CHECK — DV incorrecto rechazado directamente en la BD.
        Garantiza integridad incluso si el código accede sin pasar por servicios
        (scripts de migración, imports directos, consola sqlite3).
        El RUT '123456780' tiene cuerpo '12345678' con DV correcto '5', no '0'.
        """
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            insertar_persona(db, per_rut="123456780")

    def test_rut_not_null(self, db):
        """per_rut NOT NULL — un registro sin RUT es imposible en BD."""
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                "INSERT INTO persona (per_nombre, per_fecha_nac, per_sexo) VALUES (?,?,?)",
                ("SIN RUT", "1990-01-01", "MASCULINO"),
            )

    def test_sexo_fuera_de_dominio(self, db):
        """per_sexo CHECK — valor fuera de ('MASCULINO','FEMENINO') rechazado."""
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            insertar_persona(db, per_sexo="M")  # abreviatura no permitida

    def test_sexo_null_rechazado(self, db):
        """per_sexo NOT NULL — sin sexo es imposible en BD."""
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                "INSERT INTO persona (per_rut, per_nombre, per_fecha_nac, per_sexo)"
                " VALUES (?,?,?,NULL)",
                ("11111111K", "NOMBRE", "1990-01-01"),
            )

    def test_salud_sin_check_acepta_cualquier_texto(self, db):
        """
        per_salud ya no tiene CHECK en BD — la validación es responsabilidad
        de la capa de servicios (contra catalogo_salud).
        Un script externo puede insertar cualquier texto sin IntegrityError;
        la app lo impide antes de llegar a la BD.
        """
        per_id = insertar_persona(db, per_salud="ISAPRE INVENTADA")
        salud = db.execute(
            "SELECT per_salud FROM persona WHERE per_id=?", (per_id,)
        ).fetchone()[0]
        assert salud == "ISAPRE INVENTADA"

    def test_salud_null_permitido(self, db):
        """per_salud NULL — registrar persona sin sistema de salud es válido."""
        per_id = insertar_persona(db, per_salud=None)
        salud = db.execute(
            "SELECT per_salud FROM persona WHERE per_id=?", (per_id,)
        ).fetchone()[0]
        assert salud is None

    def test_fecha_nac_futura_rechazada_en_insert(self, db):
        """Trigger trg_persona_fecha_nac_futura — fecha futura imposible."""
        with pytest.raises(sqlite3.IntegrityError,
                           match="La fecha de nacimiento no puede ser futura"):
            insertar_persona(db, per_fecha_nac="2099-12-31")

    def test_fecha_nac_futura_rechazada_en_update(self, db):
        """Trigger trg_persona_fecha_nac_futura_update — tampoco en UPDATE."""
        per_id = insertar_persona(db)
        with pytest.raises(sqlite3.IntegrityError,
                           match="La fecha de nacimiento no puede ser futura"):
            db.execute(
                "UPDATE persona SET per_fecha_nac=? WHERE per_id=?",
                ("2099-12-31", per_id),
            )

    def test_fecha_nac_formato_invalido_rechazado(self, db):
        """
        chk_fecha_nac_valid CHECK — formato dd/MM/YYYY es rechazado.

        Nota de implementación: el trigger de fecha futura usa comparación
        lexicográfica, por lo que una fecha como "31/12/1990" es interceptada
        por él antes de llegar al CHECK (lexicográficamente "3" > "2026...").
        Se usa "01/06/1990" que no activa el trigger ("0" < "2026...") pero
        sí falla el CHECK: DATE("01/06/1990", "+0 days") → NULL → CHECK False.
        """
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            insertar_persona(db, per_fecha_nac="01/06/1990")


# ============================================================================
# TABLA: empleado
# ============================================================================

class TestConstraintsEmpleado:

    def test_persona_no_puede_tener_dos_empleados(self, db):
        """per_id UNIQUE en empleado — una persona = un empleado máximo."""
        per_id = insertar_persona(db)
        insertar_empleado(db, per_id)
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            insertar_empleado(db, per_id)

    def test_tipo_contrato_fuera_de_dominio(self, db):
        """emp_tipo_contrato CHECK — tipo no registrado rechazado."""
        per_id = insertar_persona(db)
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            insertar_empleado(db, per_id, emp_tipo_contrato="HONORARIO")

    def test_fk_persona_inexistente(self, db):
        """FK per_id → persona — empleado sin persona base es imposible."""
        with pytest.raises(sqlite3.IntegrityError):
            insertar_empleado(db, per_id=99999)

    def test_no_eliminar_persona_con_empleado(self, db):
        """ON DELETE RESTRICT — no se puede borrar persona que tiene empleado."""
        per_id = insertar_persona(db)
        insertar_empleado(db, per_id)
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("DELETE FROM persona WHERE per_id=?", (per_id,))

    def test_fecha_baja_anterior_a_inicio_rechazada(self, db):
        """chk_fecha_baja — fecha_baja no puede ser anterior a fecha_inicio."""
        per_id = insertar_persona(db)
        emp_id = insertar_empleado(db, per_id, emp_fecha_inicio="2020-06-01")
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            db.execute(
                "UPDATE empleado SET emp_fecha_baja=? WHERE emp_id=?",
                ("2019-01-01", emp_id),
            )

    def test_fecha_baja_igual_a_inicio_permitida(self, db):
        """Caso borde: baja el mismo día del inicio es válido (CHECK >=)."""
        per_id = insertar_persona(db)
        emp_id = insertar_empleado(db, per_id, emp_fecha_inicio="2020-06-01")
        db.execute(
            "UPDATE empleado SET emp_fecha_baja=?, emp_activo=0 WHERE emp_id=?",
            ("2020-06-01", emp_id),
        )
        db.commit()


# ============================================================================
# TABLA: hijo
# ============================================================================

class TestConstraintsHijo:

    @pytest.fixture
    def empleado_base(self, db):
        per_id = insertar_persona(db)
        emp_id = insertar_empleado(db, per_id)
        return emp_id

    def test_hijo_unico_por_persona(self, db, empleado_base):
        """per_id UNIQUE en hijo — una persona no puede ser hijo de dos empleados."""
        per_id_hijo = insertar_persona(db, per_rut=SCHEMA[3])
        db.execute(
            "INSERT INTO hijo (emp_id, per_id) VALUES (?,?)", (empleado_base, per_id_hijo)
        )
        db.commit()
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            db.execute(
                "INSERT INTO hijo (emp_id, per_id) VALUES (?,?)", (empleado_base, per_id_hijo)
            )

    def test_fk_empleado_inexistente(self, db):
        """FK emp_id → empleado — hijo sin empleado base es imposible."""
        per_id = insertar_persona(db, per_rut=SCHEMA[4])
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                "INSERT INTO hijo (emp_id, per_id) VALUES (?,?)", (99999, per_id)
            )

    def test_no_eliminar_empleado_con_hijo(self, db, empleado_base):
        """ON DELETE RESTRICT — no se puede borrar empleado que tiene hijos."""
        insertar_hijo(db, empleado_base, per_rut=SCHEMA[5])
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("DELETE FROM empleado WHERE emp_id=?", (empleado_base,))

    def test_hij_activo_default_es_1(self, db, empleado_base):
        """
        DEFAULT 1 en hij_activo: insertar hijo sin especificar hij_activo
        debe dejar el campo en 1. Garantiza compatibilidad con código existente
        que no conoce el campo (migraciones, scripts de carga, tests legados).
        """
        per_id = insertar_persona(db, per_rut=SCHEMA[7])
        cur = db.execute(
            "INSERT INTO hijo (emp_id, per_id) VALUES (?, ?)", (empleado_base, per_id)
        )
        db.commit()
        activo = db.execute(
            "SELECT hij_activo FROM hijo WHERE hij_id=?", (cur.lastrowid,)
        ).fetchone()[0]
        assert activo == 1, (
            "hij_activo debe ser 1 por defecto sin necesidad de especificarlo. "
            "Si falla, inserciones legadas dejarán hijos invisibles en la vista."
        )

    def test_hij_activo_not_null(self, db, empleado_base):
        """
        NOT NULL en hij_activo: un NULL explícito debe rechazarse.
        Evita estados indefinidos en la lógica de elegibilidad.
        """
        per_id = insertar_persona(db, per_rut=SCHEMA[8])
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                "INSERT INTO hijo (emp_id, per_id, hij_activo) VALUES (?, ?, NULL)",
                (empleado_base, per_id),
            )


# ============================================================================
# TABLA: regalo
# ============================================================================

class TestConstraintsRegalo:

    @pytest.fixture
    def hijo_base(self, db):
        """Retorna hij_id de un hijo válido con su empleado base."""
        per_id = insertar_persona(db)
        emp_id = insertar_empleado(db, per_id)
        hij_id = insertar_hijo(db, emp_id, per_rut=SCHEMA[6])
        return hij_id

    def test_un_regalo_por_hijo_por_año(self, db, hijo_base):
        """UNIQUE (hij_id, reg_año) — RN-MVP-07: dos regalos en mismo año imposible."""
        db.execute(
            "INSERT INTO regalo (hij_id, reg_año) VALUES (?,?)", (hijo_base, 2025)
        )
        db.commit()
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            db.execute(
                "INSERT INTO regalo (hij_id, reg_año) VALUES (?,?)", (hijo_base, 2025)
            )

    def test_mismo_hijo_distinto_año_permitido(self, db, hijo_base):
        """Un hijo puede tener regalo en cada año distinto."""
        db.execute("INSERT INTO regalo (hij_id, reg_año) VALUES (?,?)", (hijo_base, 2024))
        db.execute("INSERT INTO regalo (hij_id, reg_año) VALUES (?,?)", (hijo_base, 2025))
        db.commit()

    def test_año_fuera_de_rango_rechazado(self, db, hijo_base):
        """chk_año CHECK — año anterior a 2020 o posterior a 2100 rechazado."""
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            db.execute(
                "INSERT INTO regalo (hij_id, reg_año) VALUES (?,?)", (hijo_base, 2019)
            )

    def test_monto_negativo_rechazado(self, db, hijo_base):
        """chk_monto CHECK — monto negativo es imposible (pesos chilenos)."""
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            db.execute(
                "INSERT INTO regalo (hij_id, reg_año, reg_monto) VALUES (?,?,?)",
                (hijo_base, 2025, -1),
            )

    def test_monto_null_permitido(self, db, hijo_base):
        """reg_monto NULL — crear regalo sin monto es el flujo normal (RF-MVP-05)."""
        db.execute(
            "INSERT INTO regalo (hij_id, reg_año, reg_monto) VALUES (?,?,NULL)",
            (hijo_base, 2025),
        )
        db.commit()

    def test_fecha_entrega_anterior_a_compra_rechazada(self, db, hijo_base):
        """chk_fechas CHECK — entrega no puede preceder a la compra."""
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            db.execute(
                """INSERT INTO regalo
                   (hij_id, reg_año, reg_fecha_compra, reg_fecha_entrega)
                   VALUES (?,?,?,?)""",
                (hijo_base, 2025, "2025-12-20", "2025-12-10"),
            )

    def test_fechas_iguales_permitidas(self, db, hijo_base):
        """Caso borde: compra y entrega el mismo día es válido (CHECK <=)."""
        db.execute(
            """INSERT INTO regalo
               (hij_id, reg_año, reg_fecha_compra, reg_fecha_entrega)
               VALUES (?,?,?,?)""",
            (hijo_base, 2025, "2025-12-15", "2025-12-15"),
        )
        db.commit()

    def test_fk_hijo_inexistente(self, db):
        """FK hij_id → hijo — regalo sin hijo base es imposible."""
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(
                "INSERT INTO regalo (hij_id, reg_año) VALUES (?,?)", (99999, 2025)
            )

    def test_no_eliminar_hijo_con_regalo(self, db, hijo_base):
        """ON DELETE RESTRICT — no se puede borrar hijo que tiene regalos."""
        db.execute(
            "INSERT INTO regalo (hij_id, reg_año) VALUES (?,?)", (hijo_base, 2025)
        )
        db.commit()
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("DELETE FROM hijo WHERE hij_id=?", (hijo_base,))
