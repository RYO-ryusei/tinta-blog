from datetime import datetime, timedelta

import pytest

from tinta.dominio.entidades import TRANSICIONES, Noticia
from tinta.dominio.errores import TransicionInvalida, ValorInvalido
from tinta.dominio.eventos import NoticiaProgramada, NoticiaPublicada
from tinta.dominio.valores import EstadoNoticia, Etiqueta, Slug

AHORA = datetime(2026, 12, 14, 10, 0)


def nueva(**kw: object) -> Noticia:
    datos: dict[str, object] = dict(titulo="Puno celebra", resumen="Resumen", cuerpo_html="<p>Texto</p>",
                                    autor_id=1, seccion_id=1)
    datos.update(kw)
    return Noticia.nueva(**datos)  # type: ignore[arg-type]


def en_revision() -> Noticia:
    n = nueva()
    n.enviar_a_revision()
    return n


def test_nace_como_borrador_con_slug_automatico() -> None:
    n = nueva(titulo="Festival de la Candelaria")
    assert n.estado is EstadoNoticia.BORRADOR
    assert str(n.slug) == "festival-de-la-candelaria"
    assert not n.esta_visible(AHORA)


def test_el_estado_no_se_asigna_directamente() -> None:
    with pytest.raises(AttributeError):
        nueva().estado = EstadoNoticia.PUBLICADA  # type: ignore[misc]


def test_flujo_completo_borrador_revision_publicada_archivada() -> None:
    n = nueva()
    n.enviar_a_revision()
    assert n.estado is EstadoNoticia.EN_REVISION
    n.publicar(AHORA)
    assert n.estado is EstadoNoticia.PUBLICADA and n.fecha_publicacion == AHORA
    assert n.esta_visible(AHORA)
    n.archivar()
    assert n.estado is EstadoNoticia.ARCHIVADA
    assert not n.esta_visible(AHORA)


def test_no_se_puede_publicar_un_borrador_sin_pasar_por_revision() -> None:
    with pytest.raises(TransicionInvalida):
        nueva().publicar(AHORA)


@pytest.mark.parametrize("origen", list(EstadoNoticia))
@pytest.mark.parametrize("destino", list(EstadoNoticia))
def test_tabla_de_transiciones_completa(origen: EstadoNoticia, destino: EstadoNoticia) -> None:
    """Cada par origen->destino es permitido solo si está en la tabla."""
    n = nueva()
    n._estado = origen  # se fuerza el estado de partida solo para esta prueba
    permitido = destino in TRANSICIONES[origen]
    if permitido:
        n._cambiar_estado(destino)
        assert n.estado is destino
    else:
        with pytest.raises(TransicionInvalida):
            n._cambiar_estado(destino)


def test_publicar_registra_evento_y_limpiar_los_entrega_una_vez() -> None:
    n = en_revision()
    n.id = 7
    n.publicar(AHORA)
    assert isinstance(n.eventos[0], NoticiaPublicada)
    entregados = n.limpiar_eventos()
    assert entregados == [NoticiaPublicada(7, str(n.slug), AHORA)]
    assert n.limpiar_eventos() == []


def test_programar_exige_fecha_futura_y_no_necesita_cron() -> None:
    n = en_revision()
    with pytest.raises(ValorInvalido):
        n.programar(AHORA - timedelta(minutes=1), AHORA)
    fecha = AHORA + timedelta(hours=2)
    n.programar(fecha, AHORA)
    assert n.estado is EstadoNoticia.PROGRAMADA
    assert isinstance(n.eventos[0], NoticiaProgramada)
    assert not n.esta_visible(AHORA)                       # todavía no
    assert not n.esta_visible(fecha - timedelta(seconds=1))
    assert n.esta_visible(fecha)                            # llegó la hora: visible solo


def test_devolver_vuelve_a_borrador_con_motivo() -> None:
    n = en_revision()
    n.devolver("Falta la fuente")
    assert n.estado is EstadoNoticia.BORRADOR
    assert n.motivo_devolucion == "Falta la fuente"
    n.enviar_a_revision()
    assert n.motivo_devolucion is None


def test_devolver_exige_motivo() -> None:
    with pytest.raises(ValorInvalido):
        en_revision().devolver("   ")


def test_programada_puede_cancelarse_devolviendola_a_borrador() -> None:
    n = en_revision()
    n.programar(AHORA + timedelta(days=1), AHORA)
    n.devolver("Se pospone")
    assert n.estado is EstadoNoticia.BORRADOR and n.fecha_publicacion is None


def test_no_se_envia_a_revision_sin_contenido() -> None:
    with pytest.raises(ValorInvalido):
        nueva(cuerpo_html="   ").enviar_a_revision()


@pytest.mark.parametrize("campo,valor", [("titulo", ""), ("titulo", "x" * 201), ("resumen", "x" * 401)])
def test_validaciones_de_texto(campo: str, valor: str) -> None:
    with pytest.raises(ValorInvalido):
        nueva(**{campo: valor})


def test_archivada_no_se_edita() -> None:
    n = en_revision()
    n.publicar(AHORA)
    n.archivar()
    with pytest.raises(TransicionInvalida):
        n.editar("Otro", "", "<p>x</p>")


def test_la_url_solo_cambia_en_borrador() -> None:
    n = en_revision()
    with pytest.raises(TransicionInvalida):
        n.cambiar_slug(Slug("otra-url"))
    n.devolver("Ajustar")
    n.cambiar_slug(Slug("otra-url"))
    assert str(n.slug) == "otra-url"


def test_etiquetas_sin_repetir() -> None:
    n = nueva(etiquetas=[Etiqueta("Fiesta"), Etiqueta("fiesta"), Etiqueta("Danza")])
    assert [e.nombre for e in n.etiquetas] == ["fiesta", "danza"]
