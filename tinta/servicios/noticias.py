"""ServicioNoticias: fachada de los casos de uso editoriales.

La ruta web solo llama a estos métodos. Aquí se juntan permisos, repositorio, videos,
sanitizado y eventos, y la entidad Noticia protege sus propias reglas.
Los eventos se entregan al bus SOLO después de confirmar la transacción.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from ..dominio.entidades import Noticia, Usuario
from ..dominio.errores import NoEncontrado, ValorInvalido
from ..dominio.valores import Accion, EstadoNoticia, Etiqueta, Slug
from ..dominio.videos import FabricaVideo
from ..puertos.sanitizador import ISanitizadorHTML
from ..puertos.unidad_trabajo import IUnidadDeTrabajo
from .bus import BusEventos
from .politicas import PoliticaPermisos
from .tipos import FabricaUnidadTrabajo, Reloj, ahora_utc


class ServicioNoticias:
    def __init__(
        self,
        uow: FabricaUnidadTrabajo,
        politica: PoliticaPermisos,
        sanitizador: ISanitizadorHTML,
        fabrica_video: FabricaVideo,
        bus: BusEventos,
        reloj: Reloj = ahora_utc,
    ) -> None:
        self._uow = uow
        self._politica = politica
        self._sanitizador = sanitizador
        self._fabrica_video = fabrica_video
        self._bus = bus
        self._reloj = reloj

    # ---- utilidades internas ---------------------------------------------------------
    @staticmethod
    def _etiquetas(nombres: Iterable[str]) -> list[Etiqueta]:
        return [Etiqueta(n) for n in nombres if n.strip()]

    @staticmethod
    def _obtener(uow: IUnidadDeTrabajo, noticia_id: int) -> Noticia:
        noticia = uow.noticias.obtener(noticia_id)
        if noticia is None:
            raise NoEncontrado("La noticia no existe")
        return noticia

    @staticmethod
    def _slug_unico(uow: IUnidadDeTrabajo, base: Slug) -> Slug:
        candidato, numero = base, 1
        while uow.noticias.existe_slug(candidato):
            numero += 1
            candidato = base.con_sufijo(numero)
        return candidato

    def _confirmar_y_avisar(self, uow: IUnidadDeTrabajo, noticia: Noticia) -> None:
        uow.confirmar()
        self._bus.publicar_eventos(noticia.limpiar_eventos())

    # ---- casos de uso del panel -------------------------------------------------------
    def crear_borrador(
        self,
        usuario: Usuario,
        titulo: str,
        resumen: str,
        cuerpo_html: str,
        seccion_id: int,
        etiquetas: Iterable[str] = (),
        url_video: str | None = None,
    ) -> Noticia:
        self._politica.verificar(usuario, Accion.CREAR_NOTICIA)
        assert usuario.id is not None
        video = self._fabrica_video.crear(url_video) if url_video else None
        with self._uow() as uow:
            if uow.secciones.obtener(seccion_id) is None:
                raise ValorInvalido("La sección elegida no existe")
            noticia = Noticia.nueva(
                titulo=titulo,
                resumen=resumen,
                cuerpo_html=self._sanitizador.limpiar(cuerpo_html),
                autor_id=usuario.id,
                seccion_id=seccion_id,
                etiquetas=self._etiquetas(etiquetas),
                slug=self._slug_unico(uow, Slug.desde_titulo(titulo)),
            )
            noticia.asignar_video(video)
            uow.noticias.agregar(noticia)
            self._confirmar_y_avisar(uow, noticia)
        return noticia

    def editar(
        self,
        usuario: Usuario,
        noticia_id: int,
        titulo: str,
        resumen: str,
        cuerpo_html: str,
        etiquetas: Iterable[str] = (),
        url_video: str | None = None,
    ) -> Noticia:
        video = self._fabrica_video.crear(url_video) if url_video else None
        with self._uow() as uow:
            noticia = self._obtener(uow, noticia_id)
            self._politica.verificar_edicion(usuario, noticia)
            noticia.editar(
                titulo, resumen, self._sanitizador.limpiar(cuerpo_html),
                self._etiquetas(etiquetas),
            )
            noticia.asignar_video(video)
            if noticia.estado is EstadoNoticia.BORRADOR:
                nuevo = Slug.desde_titulo(titulo)
                if nuevo != noticia.slug:
                    noticia.cambiar_slug(self._slug_unico(uow, nuevo))
            self._confirmar_y_avisar(uow, noticia)
        return noticia

    def enviar_a_revision(self, usuario: Usuario, noticia_id: int) -> Noticia:
        with self._uow() as uow:
            noticia = self._obtener(uow, noticia_id)
            self._politica.verificar_envio_a_revision(usuario, noticia)
            noticia.enviar_a_revision()
            self._confirmar_y_avisar(uow, noticia)
        return noticia

    def publicar(self, usuario: Usuario, noticia_id: int,
                 url_video: str | None = None) -> Noticia:
        self._politica.verificar(usuario, Accion.PUBLICAR)
        video = self._fabrica_video.crear(url_video) if url_video else None
        with self._uow() as uow:
            noticia = self._obtener(uow, noticia_id)
            if video is not None:
                noticia.asignar_video(video)
            noticia.publicar(self._reloj())
            self._confirmar_y_avisar(uow, noticia)
        return noticia

    def programar(self, usuario: Usuario, noticia_id: int, fecha: datetime) -> Noticia:
        self._politica.verificar(usuario, Accion.PROGRAMAR)
        with self._uow() as uow:
            noticia = self._obtener(uow, noticia_id)
            noticia.programar(fecha, self._reloj())
            self._confirmar_y_avisar(uow, noticia)
        return noticia

    def devolver(self, usuario: Usuario, noticia_id: int, motivo: str) -> Noticia:
        self._politica.verificar(usuario, Accion.DEVOLVER)
        with self._uow() as uow:
            noticia = self._obtener(uow, noticia_id)
            noticia.devolver(motivo)
            self._confirmar_y_avisar(uow, noticia)
        return noticia

    def archivar(self, usuario: Usuario, noticia_id: int) -> Noticia:
        self._politica.verificar(usuario, Accion.ARCHIVAR)
        with self._uow() as uow:
            noticia = self._obtener(uow, noticia_id)
            noticia.archivar()
            self._confirmar_y_avisar(uow, noticia)
        return noticia

    def destacar(self, usuario: Usuario, noticia_id: int, valor: bool = True) -> Noticia:
        self._politica.verificar(usuario, Accion.PUBLICAR)
        with self._uow() as uow:
            noticia = self._obtener(uow, noticia_id)
            noticia.destacar(valor)
            self._confirmar_y_avisar(uow, noticia)
        return noticia

    def asignar_portada(self, usuario: Usuario, noticia_id: int, nombre: str | None) -> Noticia:
        with self._uow() as uow:
            noticia = self._obtener(uow, noticia_id)
            self._politica.verificar_edicion(usuario, noticia)
            noticia.asignar_portada(nombre)
            self._confirmar_y_avisar(uow, noticia)
        return noticia

    def en_revision(self, usuario: Usuario) -> list[Noticia]:
        self._politica.verificar(usuario, Accion.PUBLICAR)
        with self._uow() as uow:
            return uow.noticias.por_estado(EstadoNoticia.EN_REVISION)

    def mis_noticias(self, usuario: Usuario) -> list[Noticia]:
        self._politica.verificar(usuario, Accion.CREAR_NOTICIA)
        assert usuario.id is not None
        with self._uow() as uow:
            return uow.noticias.de_autor(usuario.id)

    # ---- consultas públicas (sin permisos: cualquiera puede leer) -------------------------
    def portada(self, pagina: int = 1, por_pagina: int = 10,
                seccion_id: int | None = None) -> list[Noticia]:
        with self._uow() as uow:
            return uow.noticias.publicadas(self._reloj(), max(pagina, 1), por_pagina, seccion_id)

    def destacadas(self, limite: int = 3) -> list[Noticia]:
        with self._uow() as uow:
            return uow.noticias.destacadas(self._reloj(), limite)

    def archivo(self, anio: int, mes: int) -> list[Noticia]:
        with self._uow() as uow:
            return uow.noticias.archivo(self._reloj(), anio, mes)

    def ver_publica(self, anio: int, mes: int, slug: str) -> Noticia:
        """Devuelve la noticia solo si ya es visible; si no, igual que si no existiera."""
        with self._uow() as uow:
            noticia = uow.noticias.por_slug(anio, mes, slug)
            if noticia is None or not noticia.esta_visible(self._reloj()):
                raise NoEncontrado("La noticia no existe")
            return noticia

    def buscar(self, texto: str, limite: int = 20) -> list[Noticia]:
        texto = texto.strip()
        if len(texto) < 2:
            return []
        with self._uow() as uow:
            return uow.noticias.buscar(texto, self._reloj(), limite)
