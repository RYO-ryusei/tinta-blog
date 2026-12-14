import pytest

from tinta.dominio.errores import NoEncontrado, PermisoDenegado, TransicionInvalida, ValorInvalido
from tinta.dominio.eventos import ComentarioRecibido


def noticia_publicada(app, autor, editor, seccion):  # type: ignore[no-untyped-def]
    n = app.noticias.crear_borrador(autor, "Titulo de prueba", "", "<p>x</p>", seccion.id)
    app.noticias.enviar_a_revision(autor, n.id)
    return app.noticias.publicar(editor, n.id)


def test_comentario_de_lector_queda_pendiente_y_no_se_ve(app, autor, editor, lector, seccion) -> None:  # type: ignore[no-untyped-def]
    n = noticia_publicada(app, autor, editor, seccion)
    c = app.comentarios.comentar(lector, n.id, "Muy buena nota")
    assert not c.aprobado
    assert app.comentarios.de_noticia(n.id) == []
    assert app.comentarios.pendientes(editor) == [c]


def test_moderar_aprobar_y_rechazar(app, autor, editor, lector, seccion) -> None:  # type: ignore[no-untyped-def]
    n = noticia_publicada(app, autor, editor, seccion)
    c1 = app.comentarios.comentar(lector, n.id, "Primero")
    c2 = app.comentarios.comentar(lector, n.id, "Spam")
    app.comentarios.aprobar(editor, c1.id)
    app.comentarios.rechazar(editor, c2.id)
    assert app.comentarios.de_noticia(n.id) == [c1]
    assert app.comentarios.pendientes(editor) == []
    with pytest.raises(NoEncontrado):
        app.comentarios.aprobar(editor, c2.id)
    with pytest.raises(TransicionInvalida):
        app.comentarios.aprobar(editor, c1.id)
    with pytest.raises(ValorInvalido):
        app.comentarios.rechazar(editor, c1.id)


def test_lector_no_modera(app, autor, editor, lector, seccion) -> None:  # type: ignore[no-untyped-def]
    n = noticia_publicada(app, autor, editor, seccion)
    c = app.comentarios.comentar(lector, n.id, "Hola")
    with pytest.raises(PermisoDenegado):
        app.comentarios.aprobar(lector, c.id)
    with pytest.raises(PermisoDenegado):
        app.comentarios.pendientes(lector)


def test_el_editor_comenta_sin_moderacion(app, autor, editor, seccion) -> None:  # type: ignore[no-untyped-def]
    n = noticia_publicada(app, autor, editor, seccion)
    c = app.comentarios.comentar(editor, n.id, "Aclaración del editor")
    assert c.aprobado and app.comentarios.de_noticia(n.id) == [c]


def test_no_se_comenta_una_noticia_no_visible(app, autor, lector, seccion) -> None:  # type: ignore[no-untyped-def]
    n = app.noticias.crear_borrador(autor, "Borrador", "", "<p>x</p>", seccion.id)
    with pytest.raises(NoEncontrado):
        app.comentarios.comentar(lector, n.id, "Hola")


@pytest.mark.parametrize("texto", ["", "   ", "x" * 1001])
def test_texto_invalido(app, autor, editor, lector, seccion, texto) -> None:  # type: ignore[no-untyped-def]
    n = noticia_publicada(app, autor, editor, seccion)
    with pytest.raises(ValorInvalido):
        app.comentarios.comentar(lector, n.id, texto)


def test_evento_comentario_recibido_indica_si_requiere_moderacion(app, autor, editor, lector, seccion) -> None:  # type: ignore[no-untyped-def]
    recibidos = []
    app.bus.suscribir(ComentarioRecibido, recibidos.append)
    n = noticia_publicada(app, autor, editor, seccion)
    app.comentarios.comentar(lector, n.id, "Hola")
    app.comentarios.comentar(editor, n.id, "Nota")
    assert [e.requiere_moderacion for e in recibidos] == [True, False]
