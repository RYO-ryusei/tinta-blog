"""ServicioComentarios: comentarios con moderación previa (RF09)."""

from __future__ import annotations

from ..dominio.entidades import Comentario, Usuario
from ..dominio.errores import NoEncontrado, ValorInvalido
from ..dominio.eventos import ComentarioRecibido
from ..dominio.valores import Accion
from .bus import BusEventos
from .politicas import PoliticaPermisos
from .tipos import FabricaUnidadTrabajo, Reloj, ahora_utc


class ServicioComentarios:
    def __init__(self, uow: FabricaUnidadTrabajo, politica: PoliticaPermisos, bus: BusEventos,
                 reloj: Reloj = ahora_utc) -> None:
        self._uow = uow
        self._politica = politica
        self._bus = bus
        self._reloj = reloj

    def comentar(self, usuario: Usuario, noticia_id: int, texto: str) -> Comentario:
        self._politica.verificar(usuario, Accion.COMENTAR)
        assert usuario.id is not None
        ahora = self._reloj()
        with self._uow() as uow:
            noticia = uow.noticias.obtener(noticia_id)
            if noticia is None or not noticia.esta_visible(ahora):
                raise NoEncontrado("La noticia no existe")
            # Los moderadores no necesitan moderación previa.
            moderador = usuario.puede(Accion.MODERAR_COMENTARIOS)
            comentario = Comentario(noticia_id, usuario.id, texto, ahora, aprobado=moderador)
            uow.comentarios.agregar(comentario)
            uow.confirmar()
        self._bus.publicar_eventos(
            [ComentarioRecibido(comentario.id, noticia_id, requiere_moderacion=not moderador)]
        )
        return comentario

    def aprobar(self, usuario: Usuario, comentario_id: int) -> Comentario:
        self._politica.verificar(usuario, Accion.MODERAR_COMENTARIOS)
        with self._uow() as uow:
            comentario = uow.comentarios.obtener(comentario_id)
            if comentario is None:
                raise NoEncontrado("El comentario no existe")
            comentario.aprobar()
            uow.confirmar()
        return comentario

    def rechazar(self, usuario: Usuario, comentario_id: int) -> None:
        self._politica.verificar(usuario, Accion.MODERAR_COMENTARIOS)
        with self._uow() as uow:
            comentario = uow.comentarios.obtener(comentario_id)
            if comentario is None:
                raise NoEncontrado("El comentario no existe")
            if comentario.aprobado:
                raise ValorInvalido("Un comentario aprobado no se rechaza; bórralo desde el panel")
            uow.comentarios.eliminar(comentario)
            uow.confirmar()

    def pendientes(self, usuario: Usuario) -> list[Comentario]:
        self._politica.verificar(usuario, Accion.MODERAR_COMENTARIOS)
        with self._uow() as uow:
            return uow.comentarios.pendientes()

    def de_noticia(self, noticia_id: int) -> list[Comentario]:
        """Lo que ve el público: solo comentarios aprobados."""
        with self._uow() as uow:
            return uow.comentarios.de_noticia(noticia_id, solo_aprobados=True)
