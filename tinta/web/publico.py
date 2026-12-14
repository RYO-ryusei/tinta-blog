"""Rutas públicas: portada, archivo, búsqueda y lectura de noticias."""
from __future__ import annotations

from typing import Any
from xml.sax.saxutils import escape

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .. import requiere_login
from ..dominio.errores import ErrorDominio

bp = Blueprint("publico", __name__)


@bp.get("/")
def portada() -> Any:
    servicio = g.contenedor.noticias
    pagina = request.args.get("pagina", 1, type=int)
    return render_template(
        "publico/portada.html",
        noticias=servicio.portada(pagina=pagina),
        destacadas=servicio.destacadas(),
        pagina=max(pagina, 1),
    )


@bp.get("/buscar")
def buscar() -> Any:
    texto = request.args.get("q", "")
    return render_template("publico/buscar.html", texto=texto, noticias=g.contenedor.noticias.buscar(texto))


@bp.get("/archivo/<int:anio>/<int:mes>")
def archivo(anio: int, mes: int) -> Any:
    return render_template("publico/archivo.html", anio=anio, mes=mes,
                           noticias=g.contenedor.noticias.archivo(anio, mes))


@bp.get("/acerca")
def acerca() -> Any:
    return render_template("publico/pagina.html", titulo="Acerca de",
                           contenido="Tinta es un portal de noticias locales y regionales.")


@bp.get("/contacto")
def contacto() -> Any:
    return render_template("publico/pagina.html", titulo="Contacto",
                           contenido="Puedes contactar al equipo editorial desde la administración del proyecto.")


@bp.get("/rss.xml")
def rss() -> Any:
    noticias = g.contenedor.noticias.portada(por_pagina=30)
    base = request.url_root.rstrip("/")
    items: list[str] = []
    for item in noticias:
        if item.fecha_publicacion is None:
            continue
        enlace = base + url_for("publico.noticia", anio=item.fecha_publicacion.year,
                                mes=item.fecha_publicacion.month, slug=str(item.slug))
        items.append(f"<item><title>{escape(item.titulo)}</title><link>{escape(enlace)}</link>"
                     f"<guid>{escape(enlace)}</guid><description>{escape(item.resumen)}</description>"
                     f"<pubDate>{item.fecha_publicacion.strftime('%a, %d %b %Y %H:%M:%S GMT')}</pubDate></item>")
    xml = ('<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>'
           f"<title>Tinta</title><link>{escape(base)}</link>"
           f"<description>Noticias locales y regionales</description>{''.join(items)}</channel></rss>")
    return respuesta_xml(xml, "application/rss+xml; charset=utf-8")


@bp.get("/sitemap.xml")
def sitemap() -> Any:
    noticias = g.contenedor.noticias.portada(por_pagina=1000)
    base = request.url_root.rstrip("/")
    urls = [f"<url><loc>{escape(base + url_for('publico.portada'))}</loc></url>",
            f"<url><loc>{escape(base + url_for('publico.acerca'))}</loc></url>",
            f"<url><loc>{escape(base + url_for('publico.contacto'))}</loc></url>"]
    for item in noticias:
        if item.fecha_publicacion:
            loc = base + url_for("publico.noticia", anio=item.fecha_publicacion.year,
                                mes=item.fecha_publicacion.month, slug=str(item.slug))
            urls.append(f"<url><loc>{escape(loc)}</loc><lastmod>{item.fecha_publicacion.date()}</lastmod></url>")
    xml = '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + ''.join(urls) + '</urlset>'
    return respuesta_xml(xml, "application/xml; charset=utf-8")


def respuesta_xml(contenido: str, tipo: str) -> Any:
    from flask import Response
    return Response(contenido, content_type=tipo)


@bp.get("/<int:anio>/<int:mes>/<slug>")
def noticia(anio: int, mes: int, slug: str) -> Any:
    try:
        noticia = g.contenedor.noticias.ver_publica(anio, mes, slug)
    except ErrorDominio:
        abort(404)
    return render_template("publico/noticia.html", noticia=noticia, comentarios=g.contenedor.comentarios.de_noticia(noticia.id or 0))


@bp.post("/<int:anio>/<int:mes>/<slug>/comentarios")
@requiere_login
def comentar(anio: int, mes: int, slug: str) -> Any:
    noticia = g.contenedor.noticias.ver_publica(anio, mes, slug)
    g.contenedor.comentarios.comentar(g.usuario, noticia.id or 0, request.form.get("texto", ""))
    flash("Tu comentario fue recibido y quedará pendiente de moderación.", "success")
    return redirect(url_for("publico.noticia", anio=anio, mes=mes, slug=slug))
