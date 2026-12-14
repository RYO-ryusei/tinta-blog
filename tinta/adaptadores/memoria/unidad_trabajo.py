from __future__ import annotations

from typing import Any

from ...puertos.unidad_trabajo import IUnidadDeTrabajo
from .repositorios import (
    BaseDatosMemoria,
    RepositorioComentarioMemoria,
    RepositorioNoticiaMemoria,
    RepositorioSeccionMemoria,
    RepositorioUsuarioMemoria,
)


class UnidadTrabajoMemoria(IUnidadDeTrabajo):
    """Simula una transacción: guarda una copia al entrar y la restaura si no se confirma.

    Una consulta (sin cambios) no restaura nada, así los objetos que devuelve siguen siendo
    los mismos de la "base". Si hubo cambios sin confirmar, se restaura la copia anterior.
    """

    def __init__(self, bd: BaseDatosMemoria) -> None:
        self._bd = bd
        self._copia: dict[str, Any] | None = None
        self._huella: bytes | None = None
        self.noticias = RepositorioNoticiaMemoria(bd)
        self.usuarios = RepositorioUsuarioMemoria(bd)
        self.comentarios = RepositorioComentarioMemoria(bd)
        self.secciones = RepositorioSeccionMemoria(bd)

    def __enter__(self) -> UnidadTrabajoMemoria:
        self._copia = self._bd.instantanea()
        self._huella = self._bd.huella()
        return self

    def confirmar(self) -> None:
        self._copia = None
        self._huella = None

    def revertir(self) -> None:
        if self._copia is not None and self._huella != self._bd.huella():
            self._bd.restaurar(self._copia)
        self._copia = None
        self._huella = None
