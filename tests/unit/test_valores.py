import pytest

from tinta.dominio.errores import ValorInvalido
from tinta.dominio.valores import Correo, Etiqueta, Slug


@pytest.mark.parametrize("titulo,esperado", [
    ("Festival de la Candelaria 2027", "festival-de-la-candelaria-2027"),
    ("¡Puno celebra su aniversario!", "puno-celebra-su-aniversario"),
    ("Educación y Cultura: ñandú", "educacion-y-cultura-nandu"),
    ("  espacios   raros  ", "espacios-raros"),
])
def test_slug_desde_titulo(titulo: str, esperado: str) -> None:
    assert Slug.desde_titulo(titulo).texto == esperado


@pytest.mark.parametrize("titulo", ["", "   ", "¡¡¡???"])
def test_slug_sin_letras_es_invalido(titulo: str) -> None:
    with pytest.raises(ValorInvalido):
        Slug.desde_titulo(titulo)


@pytest.mark.parametrize("texto", ["Mayusculas", "con espacio", "-empieza", "termina-", "a--b", ""])
def test_slug_directo_invalido(texto: str) -> None:
    with pytest.raises(ValorInvalido):
        Slug(texto)


def test_slug_largo_se_recorta_y_con_sufijo_respeta_limite() -> None:
    slug = Slug.desde_titulo("a" * 300)
    assert len(slug.texto) == 120
    assert len(slug.con_sufijo(12).texto) <= 120
    assert slug.con_sufijo(2).texto.endswith("-2")


def test_slug_es_inmutable_y_se_compara_por_valor() -> None:
    assert Slug("hola") == Slug("hola")
    with pytest.raises(AttributeError):
        Slug("hola").texto = "otro"  # type: ignore[misc]


def test_correo_se_normaliza() -> None:
    assert Correo("  Kevin@UNAP.edu.pe ").direccion == "kevin@unap.edu.pe"


@pytest.mark.parametrize("malo", ["", "sinarroba", "a@b", "a b@c.com", "@x.com", "a@@x.com"])
def test_correo_invalido(malo: str) -> None:
    with pytest.raises(ValorInvalido):
        Correo(malo)


def test_etiqueta_se_normaliza_y_valida() -> None:
    assert Etiqueta("  Fiesta   Patronal ").nombre == "fiesta patronal"
    with pytest.raises(ValorInvalido):
        Etiqueta("   ")
    with pytest.raises(ValorInvalido):
        Etiqueta("x" * 41)
