"""Política de permisos: toda acción pasa por aquí, aunque la ruta ya tenga decorador."""

from __future__ import annotations

from ..dominio.entidades import Noticia, Usuario
from ..dominio.errores import PermisoDenegado
from ..dominio.valores import Accion


class PoliticaPermisos:
    def verificar(self, usuario: Usuario | None, accion: Accion) -> None:
        if usuario is None or not usuario.puede(accion):
            raise PermisoDenegado(f"No tienes permiso para: {accion.value}")

    def es_autor(self, usuario: Usuario, noticia: Noticia) -> bool:
        return usuario.id is not None and noticia.autor_id == usuario.id

    def verificar_edicion(self, usuario: Usuario | None, noticia: Noticia) -> None:
        if usuario is None:
            raise PermisoDenegado("Debes iniciar sesión")
        if usuario.puede(Accion.EDITAR_CUALQUIERA):
            return
        if usuario.puede(Accion.EDITAR_PROPIA) and self.es_autor(usuario, noticia):
            return
        raise PermisoDenegado("Solo puedes editar tus propias noticias")

    def verificar_envio_a_revision(self, usuario: Usuario | None, noticia: Noticia) -> None:
        """Solo el autor de la noticia la envía a revisión."""
        self.verificar(usuario, Accion.ENVIAR_A_REVISION)
        assert usuario is not None
        if not self.es_autor(usuario, noticia):
            raise PermisoDenegado("Solo el autor puede enviar su noticia a revisión")
