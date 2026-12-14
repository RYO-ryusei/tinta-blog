"""Adaptadores del registro de acciones."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from ..puertos.auditoria import AccionRegistrada, IAuditoria
from .orm.modelos import RegistroAccionORM


def _ahora() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class AuditoriaMemoria(IAuditoria):
    def __init__(self) -> None:
        self._items: list[AccionRegistrada] = []

    def registrar(self, usuario_id: int | None, accion: str, entidad: str,
                  entidad_id: int | None = None, detalle: str = "") -> None:
        self._items.append({"id": len(self._items) + 1, "usuario_id": usuario_id,
                            "accion": accion, "entidad": entidad, "entidad_id": entidad_id,
                            "detalle": detalle, "fecha": _ahora()})

    def listar(self, limite: int = 100) -> list[AccionRegistrada]:
        return list(reversed(self._items[-limite:]))


class AuditoriaSQLA(IAuditoria):
    def __init__(self, sesiones: sessionmaker[Session]) -> None:
        self._sesiones = sesiones

    def registrar(self, usuario_id: int | None, accion: str, entidad: str,
                  entidad_id: int | None = None, detalle: str = "") -> None:
        with self._sesiones() as sesion:
            sesion.add(RegistroAccionORM(usuario_id=usuario_id, accion=accion,
                                         entidad=entidad, entidad_id=entidad_id,
                                         detalle=detalle, fecha=_ahora()))
            sesion.commit()

    def listar(self, limite: int = 100) -> list[AccionRegistrada]:
        with self._sesiones() as sesion:
            filas = sesion.scalars(select(RegistroAccionORM).order_by(
                RegistroAccionORM.fecha.desc(), RegistroAccionORM.id.desc()).limit(limite)).all()
            return [{"id": f.id, "usuario_id": f.usuario_id, "accion": f.accion,
                     "entidad": f.entidad, "entidad_id": f.entidad_id,
                     "detalle": f.detalle, "fecha": f.fecha} for f in filas]
