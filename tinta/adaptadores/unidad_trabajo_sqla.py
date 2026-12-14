"""Unidad de Trabajo con SQLAlchemy: una transacción por caso de uso (todo o nada)."""

from __future__ import annotations

from types import TracebackType

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from ..dominio.errores import ConflictoDeDatos
from ..dominio.videos import FabricaVideo
from ..puertos.unidad_trabajo import IUnidadDeTrabajo
from .repositorios_sqla import (
    RepositorioComentarioSQLA,
    RepositorioNoticiaSQLA,
    RepositorioSeccionSQLA,
    RepositorioUsuarioSQLA,
)


class UnidadTrabajoSQLA(IUnidadDeTrabajo):
    """Comparte una sola sesión entre los repositorios.

    ``confirmar()`` copia el estado de las entidades a sus filas y hace commit. Si el bloque
    ``with`` termina sin confirmar, o con un error, se hace rollback.
    """

    def __init__(self, fabrica_sesiones: sessionmaker[Session],
                 fabrica_video: FabricaVideo | None = None) -> None:
        self._sesion = fabrica_sesiones()
        self.noticias = RepositorioNoticiaSQLA(self._sesion, fabrica_video or FabricaVideo())
        self.usuarios = RepositorioUsuarioSQLA(self._sesion)
        self.comentarios = RepositorioComentarioSQLA(self._sesion)
        self.secciones = RepositorioSeccionSQLA(self._sesion)
        self._repositorios = (self.noticias, self.usuarios, self.comentarios, self.secciones)

    def __enter__(self) -> UnidadTrabajoSQLA:
        return self

    def __exit__(
        self,
        tipo: type[BaseException] | None,
        error: BaseException | None,
        traza: TracebackType | None,
    ) -> None:
        try:
            self.revertir()
        finally:
            self._sesion.close()

    def confirmar(self) -> None:
        try:
            for repositorio in self._repositorios:
                repositorio.sincronizar()
            self._sesion.commit()
        except IntegrityError as error:
            self.revertir()
            raise ConflictoDeDatos("Los datos entran en conflicto con otro registro") from error

    def revertir(self) -> None:
        self._sesion.rollback()
        for repositorio in self._repositorios:
            repositorio.olvidar()
