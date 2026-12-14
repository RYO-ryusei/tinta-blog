from tinta.adaptadores.hasher_werkzeug import HasherWerkzeug


def test_hasher_real_no_guarda_texto_plano_y_verifica() -> None:
    h = HasherWerkzeug()
    guardado = h.hashear("clave-larga-123")
    assert "clave-larga-123" not in guardado
    assert h.verificar(guardado, "clave-larga-123")
    assert not h.verificar(guardado, "otra-clave")
    assert h.hashear("clave-larga-123") != guardado    # sal distinta cada vez
