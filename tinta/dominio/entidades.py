"""Entidades del dominio. Protegen sus propias reglas: el estado solo cambia por métodos."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import datetime

from .errores import TransicionInvalida, ValorInvalido
from .eventos import EventoDominio, NoticiaProgramada, NoticiaPublicada
from .valores import (
    PERMISOS_POR_ROL,
    Accion,
    Correo,
    EstadoCuenta,
    EstadoNoticia,
    Etiqueta,
    Rol,
    Slug,
)
from .videos import Video

LARGO_MIN_CLAVE = 10


class Usuario:
    def __init__(
        self,
        nombre: str,
        correo: Correo,
        hash_clave: str,
        rol: Rol = Rol.LECTOR,
        estado: EstadoCuenta = EstadoCuenta.PENDIENTE,
        id: int | None = None,
    ) -> None:
        nombre = " ".join(nombre.split())
        if not 2 <= len(nombre) <= 80:
            raise ValorInvalido("El nombre debe tener entre 2 y 80 caracteres")
        self.id = id
        self.nombre = nombre
        self.correo = correo
        self._hash_clave = hash_clave
        self._rol = rol
        self._estado = estado

    @classmethod
    def nuevo(
        cls,
        nombre: str,
        correo: str,
        clave: str,
        hasher: Callable[[str], str],
        rol: Rol = Rol.LECTOR,
        estado: EstadoCuenta = EstadoCuenta.PENDIENTE,
    ) -> Usuario:
        cls._validar_clave(clave)
        return cls(nombre, Correo(correo), hasher(clave), rol, estado)

    @staticmethod
    def _validar_clave(clave: str) -> None:
        if len(clave) < LARGO_MIN_CLAVE:
            raise ValorInvalido(f"La clave debe tener al menos {LARGO_MIN_CLAVE} caracteres")

    @property
    def hash_clave(self) -> str:
        return self._hash_clave

    @property
    def rol(self) -> Rol:
        return self._rol

    @property
    def estado(self) -> EstadoCuenta:
        return self._estado

    @property
    def activo(self) -> bool:
        return self._estado is EstadoCuenta.APROBADA

    def cambiar_clave(self, nueva: str, hasher: Callable[[str], str]) -> None:
        self._validar_clave(nueva)
        self._hash_clave = hasher(nueva)

    def puede(self, accion: Accion) -> bool:
        """Una cuenta no aprobada no puede hacer nada."""
        return self.activo and accion in PERMISOS_POR_ROL[self._rol]

    def aprobar(self) -> None:
        if self._estado not in (EstadoCuenta.PENDIENTE, EstadoCuenta.SUSPENDIDA):
            raise TransicionInvalida(f"No se puede aprobar una cuenta {self._estado.value}")
        self._estado = EstadoCuenta.APROBADA

    def rechazar(self) -> None:
        if self._estado is not EstadoCuenta.PENDIENTE:
            raise TransicionInvalida("Solo se puede rechazar una cuenta pendiente")
        self._estado = EstadoCuenta.RECHAZADA

    def suspender(self) -> None:
        if self._estado is not EstadoCuenta.APROBADA:
            raise TransicionInvalida("Solo se puede suspender una cuenta aprobada")
        self._estado = EstadoCuenta.SUSPENDIDA

    def asignar_rol(self, rol: Rol) -> None:
        self._rol = rol


class Seccion:
    def __init__(self, nombre: str, slug: Slug | None = None, orden: int = 0,
                 id: int | None = None) -> None:
        nombre = " ".join(nombre.split())
        if not 2 <= len(nombre) <= 60:
            raise ValorInvalido("El nombre de la sección debe tener entre 2 y 60 caracteres")
        self.id = id
        self.nombre = nombre
        self.slug = slug or Slug.desde_titulo(nombre)
        self.orden = orden


class Comentario:
    LARGO_MAX = 1000

    def __init__(self, noticia_id: int, autor_id: int, texto: str, fecha: datetime,
                 aprobado: bool = False, id: int | None = None) -> None:
        texto = texto.strip()
        if not texto:
            raise ValorInvalido("El comentario no puede estar vacío")
        if len(texto) > self.LARGO_MAX:
            raise ValorInvalido(f"El comentario no puede pasar de {self.LARGO_MAX} caracteres")
        self.id = id
        self.noticia_id = noticia_id
        self.autor_id = autor_id
        self.texto = texto
        self.fecha = fecha
        self._aprobado = aprobado

    @property
    def aprobado(self) -> bool:
        return self._aprobado

    def aprobar(self) -> None:
        if self._aprobado:
            raise TransicionInvalida("El comentario ya está aprobado")
        self._aprobado = True


#: Transiciones permitidas del ciclo de vida de una noticia.
TRANSICIONES: dict[EstadoNoticia, frozenset[EstadoNoticia]] = {
    EstadoNoticia.BORRADOR: frozenset({EstadoNoticia.EN_REVISION}),
    EstadoNoticia.EN_REVISION: frozenset(
        {EstadoNoticia.PUBLICADA, EstadoNoticia.PROGRAMADA, EstadoNoticia.BORRADOR}
    ),
    EstadoNoticia.PROGRAMADA: frozenset({EstadoNoticia.BORRADOR}),
    EstadoNoticia.PUBLICADA: frozenset({EstadoNoticia.ARCHIVADA}),
    EstadoNoticia.ARCHIVADA: frozenset(),
}


class Noticia:
    """Centro del dominio. Cambia de estado solo por sus métodos, nunca asignando el campo."""

    TITULO_MAX = 200
    RESUMEN_MAX = 400

    def __init__(
        self,
        titulo: str,
        slug: Slug,
        resumen: str,
        cuerpo_html: str,
        autor_id: int,
        seccion_id: int,
        etiquetas: Iterable[Etiqueta] = (),
        estado: EstadoNoticia = EstadoNoticia.BORRADOR,
        fecha_publicacion: datetime | None = None,
        destacada: bool = False,
        video: Video | None = None,
        portada: str | None = None,
        motivo_devolucion: str | None = None,
        id: int | None = None,
    ) -> None:
        self.id = id
        self.autor_id = autor_id
        self.seccion_id = seccion_id
        self.portada = portada
        self._estado = estado
        self._fecha_publicacion = fecha_publicacion
        self._destacada = destacada
        self._video = video
        self._motivo_devolucion = motivo_devolucion
        self._slug = slug
        self._eventos: list[EventoDominio] = []
        self._titulo = ""
        self._resumen = ""
        self._cuerpo_html = ""
        self._etiquetas: tuple[Etiqueta, ...] = tuple(dict.fromkeys(etiquetas))
        self._asignar_texto(titulo, resumen, cuerpo_html)

    # ---- creación ----------------------------------------------------------------
    @classmethod
    def nueva(
        cls,
        titulo: str,
        resumen: str,
        cuerpo_html: str,
        autor_id: int,
        seccion_id: int,
        etiquetas: Iterable[Etiqueta] = (),
        slug: Slug | None = None,
    ) -> Noticia:
        return cls(
            titulo=titulo,
            slug=slug or Slug.desde_titulo(titulo),
            resumen=resumen,
            cuerpo_html=cuerpo_html,
            autor_id=autor_id,
            seccion_id=seccion_id,
            etiquetas=etiquetas,
        )

    # ---- lectura (solo propiedades) ------------------------------------------------
    @property
    def titulo(self) -> str:
        return self._titulo

    @property
    def slug(self) -> Slug:
        return self._slug

    @property
    def resumen(self) -> str:
        return self._resumen

    @property
    def cuerpo_html(self) -> str:
        return self._cuerpo_html

    @property
    def etiquetas(self) -> tuple[Etiqueta, ...]:
        return self._etiquetas

    @property
    def estado(self) -> EstadoNoticia:
        return self._estado

    @property
    def fecha_publicacion(self) -> datetime | None:
        return self._fecha_publicacion

    @property
    def destacada(self) -> bool:
        return self._destacada

    @property
    def video(self) -> Video | None:
        return self._video

    @property
    def motivo_devolucion(self) -> str | None:
        return self._motivo_devolucion

    @property
    def eventos(self) -> tuple[EventoDominio, ...]:
        return tuple(self._eventos)

    def limpiar_eventos(self) -> list[EventoDominio]:
        """Entrega los eventos pendientes y los borra (los usa el servicio tras confirmar)."""
        pendientes, self._eventos = self._eventos, []
        return pendientes

    # ---- reglas --------------------------------------------------------------------
    def _asignar_texto(self, titulo: str, resumen: str, cuerpo_html: str) -> None:
        titulo = " ".join(titulo.split())
        resumen = " ".join(resumen.split())
        if not titulo:
            raise ValorInvalido("El título no puede estar vacío")
        if len(titulo) > self.TITULO_MAX:
            raise ValorInvalido(f"El título no puede pasar de {self.TITULO_MAX} caracteres")
        if len(resumen) > self.RESUMEN_MAX:
            raise ValorInvalido(f"El resumen no puede pasar de {self.RESUMEN_MAX} caracteres")
        self._titulo = titulo
        self._resumen = resumen
        self._cuerpo_html = cuerpo_html

    def _cambiar_estado(self, nuevo: EstadoNoticia) -> None:
        if nuevo not in TRANSICIONES[self._estado]:
            raise TransicionInvalida(
                f"No se puede pasar de {self._estado.value} a {nuevo.value}"
            )
        self._estado = nuevo

    def editar(self, titulo: str, resumen: str, cuerpo_html: str,
               etiquetas: Iterable[Etiqueta] | None = None) -> None:
        if self._estado is EstadoNoticia.ARCHIVADA:
            raise TransicionInvalida("Una noticia archivada no se puede editar")
        self._asignar_texto(titulo, resumen, cuerpo_html)
        if etiquetas is not None:
            self._etiquetas = tuple(dict.fromkeys(etiquetas))

    def cambiar_slug(self, nuevo: Slug) -> None:
        """La URL no cambia después de salir de borrador, para no romper enlaces."""
        if self._estado is not EstadoNoticia.BORRADOR:
            raise TransicionInvalida("La URL solo se puede cambiar mientras es borrador")
        self._slug = nuevo

    def asignar_video(self, video: Video | None) -> None:
        if self._estado is EstadoNoticia.ARCHIVADA:
            raise TransicionInvalida("Una noticia archivada no se puede editar")
        self._video = video

    def asignar_portada(self, nombre: str | None) -> None:
        if self._estado is EstadoNoticia.ARCHIVADA:
            raise TransicionInvalida("Una noticia archivada no se puede editar")
        self.portada = nombre

    def destacar(self, valor: bool) -> None:
        self._destacada = valor

    def enviar_a_revision(self) -> None:
        if not self._cuerpo_html.strip():
            raise ValorInvalido("La noticia necesita contenido antes de enviarse a revisión")
        self._cambiar_estado(EstadoNoticia.EN_REVISION)
        self._motivo_devolucion = None

    def programar(self, fecha: datetime, ahora: datetime) -> None:
        if fecha <= ahora:
            raise ValorInvalido("La fecha programada debe ser futura")
        self._cambiar_estado(EstadoNoticia.PROGRAMADA)
        self._fecha_publicacion = fecha
        self._eventos.append(NoticiaProgramada(self.id, str(self._slug), fecha))

    def publicar(self, ahora: datetime) -> None:
        self._cambiar_estado(EstadoNoticia.PUBLICADA)
        self._fecha_publicacion = ahora
        self._eventos.append(NoticiaPublicada(self.id, str(self._slug), ahora))

    def devolver(self, motivo: str) -> None:
        motivo = motivo.strip()
        if not motivo:
            raise ValorInvalido("Indica el motivo de la devolución")
        self._cambiar_estado(EstadoNoticia.BORRADOR)
        self._motivo_devolucion = motivo
        self._fecha_publicacion = None

    def archivar(self) -> None:
        self._cambiar_estado(EstadoNoticia.ARCHIVADA)

    def esta_visible(self, ahora: datetime) -> bool:
        """Visible al público: publicada, o programada cuya fecha ya pasó (sin cron)."""
        if self._estado not in (EstadoNoticia.PUBLICADA, EstadoNoticia.PROGRAMADA):
            return False
        return self._fecha_publicacion is not None and self._fecha_publicacion <= ahora
