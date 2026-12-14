"""Panel mínimo de gestión editorial para la Fase 3."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from .. import requiere_login, requiere_rol
from ..dominio.entidades import Seccion
from ..dominio.errores import ErrorDominio
from ..dominio.valores import EstadoCuenta, EstadoNoticia, Rol

bp = Blueprint("panel", __name__, url_prefix="/panel")
ROLES_EDITORIALES = (Rol.ADMINISTRADOR, Rol.EDITOR, Rol.AUTOR)
ROLES_MODERADORES = (Rol.ADMINISTRADOR, Rol.EDITOR)


def _fecha_local(valor: str) -> datetime:
    return datetime.fromisoformat(valor).replace(tzinfo=timezone.utc).replace(tzinfo=None)


@bp.get("/")
@requiere_login
def inicio() -> Any:
    return render_template("panel/inicio.html", noticias=g.contenedor.noticias.mis_noticias(g.usuario))


@bp.route("/noticias/nueva", methods=["GET", "POST"])
@requiere_rol(*ROLES_EDITORIALES)
def nueva_noticia() -> Any:
    with g.contenedor.uow() as uow:
        secciones = uow.secciones.todas()
    if request.method == "POST":
        try:
            noticia = g.contenedor.noticias.crear_borrador(
                g.usuario,
                request.form.get("titulo", ""),
                request.form.get("resumen", ""),
                request.form.get("cuerpo_html", ""),
                request.form.get("seccion_id", type=int) or 0,
                [t for t in request.form.get("etiquetas", "").split(",")],
                request.form.get("url_video") or None,
            )
        except ErrorDominio as error:
            flash(str(error), "error")
        else:
            flash("Borrador creado.", "success")
            g.contenedor.auditoria.registrar(g.usuario.id, "crear_borrador", "noticia", noticia.id)
            return redirect(url_for("panel.detalle_noticia", noticia_id=noticia.id))
    return render_template("panel/nueva_noticia.html", secciones=secciones)


@bp.get("/noticias/<int:noticia_id>")
@requiere_login
def detalle_noticia(noticia_id: int) -> Any:
    with g.contenedor.uow() as uow:
        entidad = uow.noticias.obtener(noticia_id)
    if entidad is None:
        return redirect(url_for("panel.inicio"))
    return render_template("panel/detalle.html", noticia=entidad)


@bp.post("/noticias/<int:noticia_id>/portada")
@requiere_login
def subir_portada(noticia_id: int) -> Any:
    archivo = request.files.get("imagen")
    if archivo is None or not archivo.filename:
        flash("Selecciona una imagen.", "error")
        return redirect(url_for("panel.detalle_noticia", noticia_id=noticia_id))
    try:
        nombre = g.contenedor.almacen.guardar(archivo.stream, archivo.content_type or "")
        g.contenedor.noticias.asignar_portada(g.usuario, noticia_id, nombre)
        g.contenedor.auditoria.registrar(g.usuario.id, "subir_portada", "noticia", noticia_id)
        flash("Portada guardada.", "success")
    except ErrorDominio as error:
        flash(str(error), "error")
    return redirect(url_for("panel.detalle_noticia", noticia_id=noticia_id))


@bp.post("/noticias/<int:noticia_id>/revision")
@requiere_login
def enviar_revision(noticia_id: int) -> Any:
    try:
        g.contenedor.noticias.enviar_a_revision(g.usuario, noticia_id)
        g.contenedor.auditoria.registrar(g.usuario.id, "enviar_a_revision", "noticia", noticia_id)
        flash("Noticia enviada a revisión.", "success")
    except ErrorDominio as error:
        flash(str(error), "error")
    return redirect(url_for("panel.detalle_noticia", noticia_id=noticia_id))


@bp.post("/noticias/<int:noticia_id>/publicar")
@requiere_rol(*ROLES_MODERADORES)
def publicar(noticia_id: int) -> Any:
    try:
        g.contenedor.noticias.publicar(g.usuario, noticia_id)
        g.contenedor.auditoria.registrar(g.usuario.id, "publicar", "noticia", noticia_id)
        flash("Noticia publicada.", "success")
    except ErrorDominio as error:
        flash(str(error), "error")
    return redirect(url_for("panel.detalle_noticia", noticia_id=noticia_id))


@bp.post("/noticias/<int:noticia_id>/programar")
@requiere_rol(*ROLES_MODERADORES)
def programar(noticia_id: int) -> Any:
    try:
        g.contenedor.noticias.programar(g.usuario, noticia_id, _fecha_local(request.form.get("fecha", "")))
        g.contenedor.auditoria.registrar(g.usuario.id, "programar", "noticia", noticia_id)
        flash("Noticia programada.", "success")
    except (ErrorDominio, ValueError) as error:
        flash(str(error), "error")
    return redirect(url_for("panel.detalle_noticia", noticia_id=noticia_id))


@bp.get("/moderacion")
@requiere_rol(*ROLES_MODERADORES)
def moderacion() -> Any:
    return render_template("panel/moderacion.html", comentarios=g.contenedor.comentarios.pendientes(g.usuario))


@bp.get("/auditoria")
@requiere_rol(Rol.ADMINISTRADOR)
def auditoria() -> Any:
    return render_template("panel/auditoria.html", acciones=g.contenedor.auditoria.listar())


@bp.post("/comentarios/<int:comentario_id>/aprobar")
@requiere_rol(*ROLES_MODERADORES)
def aprobar_comentario(comentario_id: int) -> Any:
    g.contenedor.comentarios.aprobar(g.usuario, comentario_id)
    return redirect(url_for("panel.moderacion"))


@bp.post("/comentarios/<int:comentario_id>/rechazar")
@requiere_rol(*ROLES_MODERADORES)
def rechazar_comentario(comentario_id: int) -> Any:
    g.contenedor.comentarios.rechazar(g.usuario, comentario_id)
    return redirect(url_for("panel.moderacion"))


@bp.get("/usuarios")
@requiere_rol(Rol.ADMINISTRADOR)
def usuarios() -> Any:
    return render_template("panel/usuarios.html", usuarios=g.contenedor.usuarios.listar(g.usuario),
                           roles=tuple(Rol), estados=tuple(EstadoCuenta))


@bp.post("/usuarios/nuevo")
@requiere_rol(Rol.ADMINISTRADOR)
def nuevo_usuario() -> Any:
    try:
        rol = Rol(request.form.get("rol", Rol.AUTOR.value))
        g.contenedor.usuarios.crear_usuario(
            g.usuario, request.form.get("nombre", ""), request.form.get("correo", ""),
            request.form.get("clave", ""), rol,
        )
        flash("Usuario creado.", "success")
    except (ErrorDominio, ValueError) as error:
        flash(str(error), "error")
    return redirect(url_for("panel.usuarios"))


@bp.post("/usuarios/<int:usuario_id>/accion/<accion>")
@requiere_rol(Rol.ADMINISTRADOR)
def accion_usuario(usuario_id: int, accion: str) -> Any:
    operaciones = {
        "aprobar": g.contenedor.usuarios.aprobar_cuenta,
        "rechazar": g.contenedor.usuarios.rechazar_cuenta,
        "suspender": g.contenedor.usuarios.suspender_cuenta,
    }
    try:
        if accion not in operaciones:
            raise ValueError("Acción de cuenta no válida")
        operaciones[accion](g.usuario, usuario_id)
        flash("Estado de cuenta actualizado.", "success")
    except (ErrorDominio, ValueError) as error:
        flash(str(error), "error")
    return redirect(url_for("panel.usuarios"))


@bp.post("/usuarios/<int:usuario_id>/rol")
@requiere_rol(Rol.ADMINISTRADOR)
def cambiar_rol(usuario_id: int) -> Any:
    try:
        g.contenedor.usuarios.cambiar_rol(g.usuario, usuario_id, Rol(request.form.get("rol", "")))
        flash("Rol actualizado.", "success")
    except (ErrorDominio, ValueError) as error:
        flash(str(error), "error")
    return redirect(url_for("panel.usuarios"))


@bp.get("/secciones")
@requiere_rol(Rol.ADMINISTRADOR)
def secciones() -> Any:
    with g.contenedor.uow() as uow:
        lista = uow.secciones.todas()
    return render_template("panel/secciones.html", secciones=lista)


@bp.post("/secciones/nueva")
@requiere_rol(Rol.ADMINISTRADOR)
def nueva_seccion() -> Any:
    try:
        with g.contenedor.uow() as uow:
            seccion = Seccion(request.form.get("nombre", ""),
                              orden=request.form.get("orden", 0, type=int))
            if uow.secciones.por_slug(str(seccion.slug)) is not None:
                raise ValueError("Ya existe una sección con ese nombre")
            uow.secciones.agregar(seccion)
            uow.confirmar()
        flash("Sección creada.", "success")
    except (ErrorDominio, ValueError) as error:
        flash(str(error), "error")
    return redirect(url_for("panel.secciones"))
