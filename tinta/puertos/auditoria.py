"""Contrato mínimo para registrar acciones administrativas."""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import TypedDict


class AccionRegistrada(TypedDict):
    id: int
    usuario_id: int | None
    accion: str
    entidad: str
    entidad_id: int | None
    detalle: str
    fecha: datetime


class IAuditoria(ABC):
    @abstractmethod
    def registrar(self, usuario_id: int | None, accion: str, entidad: str,
                  entidad_id: int | None = None, detalle: str = "") -> None: ...

    @abstractmethod
    def listar(self, limite: int = 100) -> list[AccionRegistrada]: ...
