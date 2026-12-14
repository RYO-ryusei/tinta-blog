"""Unidad de Trabajo: una transacción por caso de uso. Se guarda todo o nada."""

from __future__ import annotations

from abc import ABC, abstractmethod
from types import TracebackType

from .repositorios import (
    IRepositorioComentario,
    IRepositorioNoticia,
    IRepositorioSeccion,
    IRepositorioUsuario,
)


class IUnidadDeTrabajo(ABC):
    noticias: IRepositorioNoticia
    usuarios: IRepositorioUsuario
    comentarios: IRepositorioComentario
    secciones: IRepositorioSeccion

    def __enter__(self) -> IUnidadDeTrabajo:
        return self

    def __exit__(
        self,
        tipo: type[BaseException] | None,
        error: BaseException | None,
        traza: TracebackType | None,
    ) -> None:
        """Si el bloque termina sin confirmar (o con error), se revierte."""
        self.revertir()

    @abstractmethod
    def confirmar(self) -> None: ...

    @abstractmethod
    def revertir(self) -> None: ...
