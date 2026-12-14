import pytest

pytest.importorskip("nh3")

from tinta.adaptadores.sanitizador_nh3 import SanitizadorNh3  # noqa: E402

limpiar = SanitizadorNh3().limpiar


def test_respeta_el_formato_normal_del_editor() -> None:
    html = "<h2>Título</h2><p>Hola <strong>mundo</strong> y <em>más</em></p><ul><li>uno</li></ul>"
    assert limpiar(html) == html


def test_quita_scripts_con_su_contenido() -> None:
    salida = limpiar("<p>hola</p><script>alert(1)</script>")
    assert "script" not in salida and "alert" not in salida and "<p>hola</p>" in salida


@pytest.mark.parametrize("ataque", [
    '<img src="x" onerror="alert(1)">',
    '<p onclick="alert(1)">hola</p>',
    '<a href="javascript:alert(1)">clic</a>',
    '<img src="data:text/html;base64,PHNjcmlwdD4=">',
    "<iframe src='https://evil.example'></iframe>",
    "<style>body{display:none}</style>",
    "<svg onload=alert(1)></svg>",
    "<object data='x'></object>",
    '<form action="https://evil.example"><input name="clave"></form>',
])
def test_neutraliza_ataques_comunes(ataque: str) -> None:
    salida = limpiar(ataque).lower()
    for peligro in ("onerror", "onclick", "javascript:", "data:", "<iframe", "<style",
                    "<svg", "<object", "<form", "<input", "onload"):
        assert peligro not in salida


def test_los_enlaces_externos_llevan_noopener() -> None:
    salida = limpiar('<a href="https://ejemplo.pe" target="_blank">sitio</a>')
    assert 'href="https://ejemplo.pe"' in salida
    assert "noopener" in salida and "noreferrer" in salida


def test_un_rel_malicioso_no_pasa() -> None:
    assert 'rel="opener"' not in limpiar('<a href="https://x.pe" rel="opener">x</a>')


def test_conserva_imagenes_propias_y_https() -> None:
    assert 'src="/static/uploads/abc-960.webp"' in limpiar('<img src="/static/uploads/abc-960.webp" alt="foto">')
    assert 'src="https://ejemplo.pe/f.jpg"' in limpiar('<img src="https://ejemplo.pe/f.jpg">')


def test_solo_deja_las_clases_de_quill() -> None:
    salida = limpiar('<p class="ql-align-center otra-clase">hola</p>')
    assert "ql-align-center" in salida and "otra-clase" not in salida


def test_quita_comentarios_html() -> None:
    assert "<!--" not in limpiar("<p>hola</p><!-- secreto -->")


def test_texto_vacio() -> None:
    assert limpiar("") == ""
