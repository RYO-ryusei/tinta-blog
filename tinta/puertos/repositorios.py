"""Interfaces de repositorio (principio de inversión de dependencias).

Los servicios usan estas clases abstractas; los adaptadores (SQLAlchemy o memoria)
las implementan. Asi el negocio no sabe qué base de datos hay detrás.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime

from ..dominio.entidades import Comentario, Noticia, Seccion, Usuario
from ..dominio.valores import EstadoCuenta, EstadoNoticia, Slug


class IRepositorioNoticia(ABC):
    @abstractmethod
    def agregar(self, noticia: Noticia) -> None:
        """Guarda una noticia nueva y le asigna su id."""

    @abstractmethod
    def obtener(self, id: int) -> Noticia | None: ...

    @abstractmethod
    def por_slug(self, anio: int, mes: int, slug: str) -> Noticia | None:
        """Busca por año y mes de publicación y slug (URL /2026/12/slug)."""

    @abstractmethod
    def existe_slug(self, slug: Slug) -> bool: ...

    @abstractmethod
    def publicadas(self, ahora: datetime, pagina: int = 1, por_pagina: int = 10,
                   seccion_id: int | None = None) -> list[Noticia]:
        """Noticias visibles (publicadas o programadas ya vencidas), las más nuevas primero."""

    @abstractmethod
    def contar_publicadas(self, ahora: datetime, seccion_id: int | None = None) -> int: ...

    @abstractmethod
    def destacadas(self, ahora: datetime, limite: int = 3) -> list[Noticia]: ...

    @abstractmethod
    def archivo(self, ahora: datetime, anio: int, mes: int) -> list[Noticia]: ...

    @abstractmethod
    def buscar(self, texto: str, ahora: datetime, limite: int = 20) -> list[Noticia]: ...

    @abstractmethod
    def por_estado(self, estado: EstadoNoticia) -> list[Noticia]: ...

    @abstractmethod
    def de_autor(self, autor_id: int) -> list[Noticia]: ...


class IRepositorioUsuario(ABC):
    @abstractmethod
    def agregar(self, usuario: Usuario) -> None: ...

    @abstractmethod
    def obtener(self, id: int) -> Usuario | None: ...

    @abstractmethod
    def por_correo(self, correo: str) -> Usuario | None: ...

    @abstractmethod
    def listar(self, estado: EstadoCuenta | None = None) -> list[Usuario]: ...


class IRepositorioComentario(ABC):
    @abstractmethod
    def agregar(self, comentario: Comentario) -> None: ...

    @abstractmethod
    def obtener(self, id: int) -> Comentario | None: ...

    @abstractmethod
    def de_noticia(self, noticia_id: int, solo_aprobados: bool = True) -> list[Comentario]: ...

    @abstractmethod
    def pendientes(self) -> list[Comentario]: ...

    @abstractmethod
    def eliminar(self, comentario: Comentario) -> None: ...


class IRepositorioSeccion(ABC):
    @abstractmethod
    def agregar(self, seccion: Seccion) -> None: ...

    @abstractmethod
    def obtener(self, id: int) -> Seccion | None: ...

    @abstractmethod
    def por_slug(self, slug: str) -> Seccion | None: ...

    @abstractmethod
    def todas(self) -> list[Seccion]: ...
