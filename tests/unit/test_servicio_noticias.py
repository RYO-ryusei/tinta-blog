from datetime import timedelta

import pytest

from tinta.dominio.errores import (
    NoEncontrado,
    PermisoDenegado,
    TransicionInvalida,
    ValorInvalido,
    VideoNoSoportado,
)
from tinta.dominio.eventos import NoticiaProgramada, NoticiaPublicada
from tinta.dominio.valores import EstadoNoticia


def borrador(app, autor, seccion, titulo="Puno celebra su aniversario", **kw):  # type: ignore[no-untyped-def]
    return app.noticias.crear_borrador(autor, titulo, "Resumen", "<p>Cuerpo</p>", seccion.id, **kw)


def publicada(app, autor, editor, seccion, titulo="Puno celebra su aniversario", **kw):  # type: ignore[no-untyped-def]
    n = borrador(app, autor, seccion, titulo, **kw)
    app.noticias.enviar_a_revision(autor, n.id)
    return app.noticias.publicar(editor, n.id)


# ---- creación ---------------------------------------------------------------------------
def test_autor_crea_borrador_con_slug_y_etiquetas(app, autor, seccion) -> None:  # type: ignore[no-untyped-def]
    n = borrador(app, autor, seccion, etiquetas=["Fiesta", " danza ", ""])
    assert n.id is not None and n.estado is EstadoNoticia.BORRADOR
    assert str(n.slug) == "puno-celebra-su-aniversario"
    assert [e.nombre for e in n.etiquetas] == ["fiesta", "danza"]


def test_lector_no_puede_crear(app, lector, seccion) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(PermisoDenegado):
        borrador(app, lector, seccion)


def test_seccion_inexistente_se_rechaza(app, autor) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(ValorInvalido):
        app.noticias.crear_borrador(autor, "Titulo", "", "<p>x</p>", 999)


def test_slug_repetido_recibe_sufijo(app, autor, seccion) -> None:  # type: ignore[no-untyped-def]
    a = borrador(app, autor, seccion)
    b = borrador(app, autor, seccion)
    c = borrador(app, autor, seccion)
    assert [str(x.slug) for x in (a, b, c)] == [
        "puno-celebra-su-aniversario", "puno-celebra-su-aniversario-2", "puno-celebra-su-aniversario-3"]


def test_el_cuerpo_se_sanitiza_al_guardar(app, autor, seccion) -> None:  # type: ignore[no-untyped-def]
    n = app.noticias.crear_borrador(
        autor, "Titulo", "", '<p onclick="x()">Hola</p><script>robar()</script>', seccion.id)
    assert "script" not in n.cuerpo_html and "onclick" not in n.cuerpo_html
    assert "Hola" in n.cuerpo_html


def test_video_valido_se_guarda_y_malo_se_rechaza_sin_crear_nada(app, autor, seccion) -> None:  # type: ignore[no-untyped-def]
    n = borrador(app, autor, seccion, url_video="https://youtu.be/dQw4w9WgXcQ")
    assert n.video is not None and n.video.plataforma == "youtube"
    with pytest.raises(VideoNoSoportado):
        borrador(app, autor, seccion, titulo="Otra", url_video="https://vimeo.com/1")
    assert len(app.noticias.mis_noticias(autor)) == 1


# ---- edición ------------------------------------------------------------------------------
def test_autor_edita_lo_suyo_y_no_lo_ajeno(app, autor, otro_autor, editor, seccion) -> None:  # type: ignore[no-untyped-def]
    n = borrador(app, autor, seccion)
    app.noticias.editar(autor, n.id, "Titulo nuevo", "r", "<p>nuevo</p>")
    assert n.titulo == "Titulo nuevo" and str(n.slug) == "titulo-nuevo"
    with pytest.raises(PermisoDenegado):
        app.noticias.editar(otro_autor, n.id, "Robo", "", "<p>x</p>")
    app.noticias.editar(editor, n.id, "Editado por editor", "", "<p>x</p>")  # el editor puede con cualquiera


def test_la_url_no_cambia_si_ya_salio_de_borrador(app, autor, editor, seccion) -> None:  # type: ignore[no-untyped-def]
    n = publicada(app, autor, editor, seccion)
    slug = str(n.slug)
    app.noticias.editar(editor, n.id, "Titulo totalmente distinto", "", "<p>x</p>")
    assert str(n.slug) == slug


def test_editar_noticia_inexistente(app, editor) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(NoEncontrado):
        app.noticias.editar(editor, 404, "t", "", "<p>x</p>")


# ---- flujo editorial --------------------------------------------------------------------
def test_autor_no_puede_publicar(app, autor, seccion) -> None:  # type: ignore[no-untyped-def]
    n = borrador(app, autor, seccion)
    app.noticias.enviar_a_revision(autor, n.id)
    with pytest.raises(PermisoDenegado):
        app.noticias.publicar(autor, n.id)
    assert n.estado is EstadoNoticia.EN_REVISION


def test_solo_el_autor_envia_a_revision(app, autor, otro_autor, seccion) -> None:  # type: ignore[no-untyped-def]
    n = borrador(app, autor, seccion)
    with pytest.raises(PermisoDenegado):
        app.noticias.enviar_a_revision(otro_autor, n.id)


def test_editor_no_publica_un_borrador_directo(app, autor, editor, seccion) -> None:  # type: ignore[no-untyped-def]
    n = borrador(app, autor, seccion)
    with pytest.raises(TransicionInvalida):
        app.noticias.publicar(editor, n.id)


def test_publicar_con_video_de_tiktok_como_en_el_diagrama(app, autor, editor, seccion, reloj) -> None:  # type: ignore[no-untyped-def]
    n = borrador(app, autor, seccion)
    app.noticias.enviar_a_revision(autor, n.id)
    app.noticias.publicar(editor, n.id, url_video="https://www.tiktok.com/@puno/video/7412345678901234567")
    assert n.estado is EstadoNoticia.PUBLICADA and n.fecha_publicacion == reloj.actual
    assert n.video is not None and n.video.orientacion == "vertical"


def test_video_invalido_al_publicar_no_cambia_el_estado(app, autor, editor, seccion) -> None:  # type: ignore[no-untyped-def]
    n = borrador(app, autor, seccion)
    app.noticias.enviar_a_revision(autor, n.id)
    with pytest.raises(VideoNoSoportado):
        app.noticias.publicar(editor, n.id, url_video="https://malo.com/video")
    assert n.estado is EstadoNoticia.EN_REVISION


def test_devolver_y_archivar(app, autor, editor, seccion) -> None:  # type: ignore[no-untyped-def]
    n = borrador(app, autor, seccion)
    app.noticias.enviar_a_revision(autor, n.id)
    app.noticias.devolver(editor, n.id, "Falta fuente")
    assert n.estado is EstadoNoticia.BORRADOR and n.motivo_devolucion == "Falta fuente"
    with pytest.raises(PermisoDenegado):
        app.noticias.archivar(autor, n.id)


def test_en_revision_solo_para_quien_publica(app, autor, editor, seccion) -> None:  # type: ignore[no-untyped-def]
    n = borrador(app, autor, seccion)
    app.noticias.enviar_a_revision(autor, n.id)
    assert app.noticias.en_revision(editor) == [n]
    with pytest.raises(PermisoDenegado):
        app.noticias.en_revision(autor)


# ---- eventos: solo después de confirmar -------------------------------------------------------
def test_el_evento_llega_al_bus_despues_de_confirmar(app, autor, editor, seccion) -> None:  # type: ignore[no-untyped-def]
    recibidos = []
    app.bus.suscribir(NoticiaPublicada, recibidos.append)
    n = borrador(app, autor, seccion)
    app.noticias.enviar_a_revision(autor, n.id)
    assert recibidos == []
    app.noticias.publicar(editor, n.id)
    assert len(recibidos) == 1 and recibidos[0].noticia_id == n.id


def test_si_el_caso_de_uso_falla_no_se_emite_evento_ni_se_guarda(app, autor, editor, seccion) -> None:  # type: ignore[no-untyped-def]
    recibidos = []
    app.bus.suscribir(NoticiaPublicada, recibidos.append)
    n = borrador(app, autor, seccion)
    with pytest.raises(TransicionInvalida):
        app.noticias.publicar(editor, n.id)  # borrador sin revisión
    assert recibidos == []


def test_un_suscriptor_que_falla_no_rompe_la_publicacion(app, autor, editor, seccion) -> None:  # type: ignore[no-untyped-def]
    def malo(_evento) -> None:  # type: ignore[no-untyped-def]
        raise RuntimeError("falló el RSS")

    ok = []
    app.bus.suscribir(NoticiaPublicada, malo)
    app.bus.suscribir(NoticiaPublicada, ok.append)
    n = publicada(app, autor, editor, seccion)
    assert n.estado is EstadoNoticia.PUBLICADA and len(ok) == 1


# ---- programación sin cron ----------------------------------------------------------------------
def test_noticia_programada_aparece_sola_cuando_llega_la_hora(app, autor, editor, seccion, reloj) -> None:  # type: ignore[no-untyped-def]
    eventos = []
    app.bus.suscribir(NoticiaProgramada, eventos.append)
    n = borrador(app, autor, seccion)
    app.noticias.enviar_a_revision(autor, n.id)
    fecha = reloj.actual + timedelta(hours=3)
    app.noticias.programar(editor, n.id, fecha)
    assert len(eventos) == 1
    assert app.noticias.portada() == []
    reloj.avanzar(hours=3)
    assert app.noticias.portada() == [n]


# ---- consultas públicas -------------------------------------------------------------------------------
def test_portada_paginacion_y_orden(app, autor, editor, seccion, reloj) -> None:  # type: ignore[no-untyped-def]
    for i in range(5):
        publicada(app, autor, editor, seccion, titulo=f"Noticia numero {i}")
        reloj.avanzar(minutes=1)
    pagina1 = app.noticias.portada(pagina=1, por_pagina=2)
    pagina3 = app.noticias.portada(pagina=3, por_pagina=2)
    assert [n.titulo for n in pagina1] == ["Noticia numero 4", "Noticia numero 3"]
    assert [n.titulo for n in pagina3] == ["Noticia numero 0"]


def test_borradores_y_archivadas_no_salen_en_portada(app, autor, editor, seccion) -> None:  # type: ignore[no-untyped-def]
    borrador(app, autor, seccion, titulo="Solo borrador")
    n = publicada(app, autor, editor, seccion, titulo="Archivada pronto")
    app.noticias.archivar(editor, n.id)
    assert app.noticias.portada() == []


def test_ver_publica_por_fecha_y_slug(app, autor, editor, seccion, reloj) -> None:  # type: ignore[no-untyped-def]
    n = publicada(app, autor, editor, seccion)
    f = reloj.actual
    assert app.noticias.ver_publica(f.year, f.month, str(n.slug)) is n
    with pytest.raises(NoEncontrado):
        app.noticias.ver_publica(f.year, f.month + 1 if f.month < 12 else 1, str(n.slug))


def test_ver_publica_oculta_las_no_visibles_como_si_no_existieran(app, autor, seccion, reloj) -> None:  # type: ignore[no-untyped-def]
    n = borrador(app, autor, seccion)
    f = reloj.actual
    with pytest.raises(NoEncontrado):
        app.noticias.ver_publica(f.year, f.month, str(n.slug))


def test_destacadas_y_busqueda(app, autor, editor, seccion) -> None:  # type: ignore[no-untyped-def]
    a = publicada(app, autor, editor, seccion, titulo="Carnaval de Puno")
    publicada(app, autor, editor, seccion, titulo="Mercado central")
    app.noticias.destacar(editor, a.id)
    assert app.noticias.destacadas() == [a]
    assert app.noticias.buscar("carnaval") == [a]
    assert app.noticias.buscar("x") == []          # muy corto
    assert app.noticias.buscar("   ") == []


def test_mis_noticias_solo_devuelve_las_propias(app, autor, otro_autor, seccion) -> None:  # type: ignore[no-untyped-def]
    a = borrador(app, autor, seccion, titulo="De Aura")
    borrador(app, otro_autor, seccion, titulo="De Omar")
    assert app.noticias.mis_noticias(autor) == [a]
