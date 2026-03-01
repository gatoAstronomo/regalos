# =============================================================================
# regalos/models.py — Read models para el módulo de regalos navideños
#
# Trazabilidad:
#   RF-MVP-05: ciclo de vida del regalo (Planificado → Comprado → Entregado)
#   RN-MVP-09: monto puede ser NULL hasta que se complete la compra
#   RN-MVP-10: firma_recibida se registra explícitamente (comprobante legal)
#   RN-MVP-06: edad NO se almacena en ningún modelo
# =============================================================================
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class RegaloRead:
    """
    Proyección de la tabla regalo.
    Representa el estado actual de un regalo en su ciclo de vida.

    Usado en: tabla de planificación, reportes de entrega, exportación Excel.

    Ciclo de vida (RF-MVP-05):
        Planificado: entregado=False, monto=None, fecha_compra=None
        Comprado:    entregado=False, monto>=0,   fecha_compra=<fecha>
        Entregado:   entregado=True,  fecha_entrega=<fecha>
        Firmado:     entregado=True,  firma_recibida=True
    """
    hij_id:         int
    año:            int
    descripcion:    str | None
    monto:          int | None   # RN-MVP-09: NULL hasta completar compra
    fecha_compra:   date | None
    entregado:      bool
    fecha_entrega:  date | None
    firma_recibida: bool         # RN-MVP-10: comprobante legal de la entrega

    @property
    def estado(self) -> str:
        """
        Etiqueta de estado para UI y reportes (RF-MVP-05).
        Mapea el estado interno a texto natural sin valores técnicos.
        """
        if self.firma_recibida:
            return "Firmado"
        if self.entregado:
            return "Entregado"
        if self.fecha_compra is not None:
            return "Comprado"
        return "Planificado"

    @classmethod
    def desde_row(cls, row: sqlite3.Row) -> RegaloRead:
        return cls(
            hij_id        = row["hij_id"],
            año           = row["reg_año"],
            descripcion   = row["reg_descripcion"],
            monto         = row["reg_monto"],
            fecha_compra  = (
                date.fromisoformat(row["reg_fecha_compra"])
                if row["reg_fecha_compra"] else None
            ),
            entregado     = bool(row["reg_entregado"]),
            fecha_entrega = (
                date.fromisoformat(row["reg_fecha_entrega"])
                if row["reg_fecha_entrega"] else None
            ),
            firma_recibida = bool(row["reg_firma_recibida"]),
        )
