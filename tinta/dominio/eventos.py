"""Eventos de dominio: hechos importantes que otras partes del sistema pueden escuchar."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class EventoDominio:
    """Base de todos los eventos."""


@dataclass(frozen=True)
class NoticiaPublicada(EventoDominio):
    noticia_id: int | None
    slug: str
    fecha_publicacion: datetime


@dataclass(frozen=True)
class NoticiaProgramada(EventoDominio):
    noticia_id: int | None
    slug: str
    fecha_publicacion: datetime


@dataclass(frozen=True)
class ComentarioRecibido(EventoDominio):
    comentario_id: int | None
    noticia_id: int
    requiere_moderacion: bool
