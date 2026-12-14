"""Mapeadores: traducen entre entidades del dominio y filas ORM (en ambos sentidos).

``*_a_dominio`` reconstruye la entidad pura; ``volcar_*`` copia el estado de la entidad a la
fila. Así el dominio nunca importa SQLAlchemy y se prueba sin base de datos.
"""

from __future__ import annotations

from ...dominio.entidades import Comentario, Noticia, Seccion, Usuario
from ...dominio.valores import Correo, EstadoCuenta, EstadoNoticia, Etiqueta, Rol, Slug
from ...dominio.videos import FabricaVideo, Video
from .modelos import ComentarioORM, NoticiaORM, SeccionORM, UsuarioORM


# ---- Usuario -----------------------------------------------------------------------------
def usuario_a_dominio(fila: UsuarioORM) -> Usuario:
    return Usuario(
        nombre=fila.nombre,
        correo=Correo(fila.correo),
        hash_clave=fila.hash_clave,
        rol=Rol(fila.rol),
        estado=EstadoCuenta(fila.estado),
        id=fila.id,
    )


def volcar_usuario(usuario: Usuario, fila: UsuarioORM) -> None:
    fila.nombre = usuario.nombre
    fila.correo = str(usuario.correo)
    fila.hash_clave = usuario.hash_clave
    fila.rol = usuario.rol.value
    fila.estado = usuario.estado.value


# ---- Seccion -----------------------------------------------------------------------------
def seccion_a_dominio(fila: SeccionORM) -> Seccion:
    return Seccion(fila.nombre, Slug(fila.slug), fila.orden, id=fila.id)


def volcar_seccion(seccion: Seccion, fila: SeccionORM) -> None:
    fila.nombre = seccion.nombre
    fila.slug = str(seccion.slug)
    fila.orden = seccion.orden


# ---- Comentario --------------------------------------------------------------------------
def comentario_a_dominio(fila: ComentarioORM) -> Comentario:
    return Comentario(
        noticia_id=fila.noticia_id,
        autor_id=fila.autor_id,
        texto=fila.texto,
        fecha=fila.fecha,
        aprobado=fila.aprobado,
        id=fila.id,
    )


def volcar_comentario(comentario: Comentario, fila: ComentarioORM) -> None:
    fila.noticia_id = comentario.noticia_id
    fila.autor_id = comentario.autor_id
    fila.texto = comentario.texto
    fila.aprobado = comentario.aprobado
    fila.fecha = comentario.fecha


# ---- Noticia -----------------------------------------------------------------------------
def noticia_a_dominio(fila: NoticiaORM, fabrica_video: FabricaVideo) -> Noticia:
    video: Video | None = None
    if fila.video_plataforma and fila.video_id and fila.video_url:
        video = fabrica_video.reconstruir(fila.video_plataforma, fila.video_id, fila.video_url)
    return Noticia(
        titulo=fila.titulo,
        slug=Slug(fila.slug),
        resumen=fila.resumen,
        cuerpo_html=fila.cuerpo_html,
        autor_id=fila.autor_id,
        seccion_id=fila.seccion_id,
        etiquetas=[Etiqueta(e.nombre) for e in fila.etiquetas],
        estado=EstadoNoticia(fila.estado),
        fecha_publicacion=fila.fecha_publicacion,
        destacada=fila.destacada,
        video=video,
        portada=fila.portada,
        motivo_devolucion=fila.motivo_devolucion,
        id=fila.id,
    )


def volcar_noticia(noticia: Noticia, fila: NoticiaORM) -> None:
    """Copia los campos simples. Las etiquetas las resuelve el repositorio (necesita la sesión)."""
    fila.titulo = noticia.titulo
    fila.slug = str(noticia.slug)
    fila.resumen = noticia.resumen
    fila.cuerpo_html = noticia.cuerpo_html
    fila.estado = noticia.estado.value
    fila.fecha_publicacion = noticia.fecha_publicacion
    fila.destacada = noticia.destacada
    fila.portada = noticia.portada
    fila.motivo_devolucion = noticia.motivo_devolucion
    fila.autor_id = noticia.autor_id
    fila.seccion_id = noticia.seccion_id
    video = noticia.video
    fila.video_plataforma = video.plataforma if video else None
    fila.video_id = video.id_externo if video else None
    fila.video_url = video.url_original if video else None
