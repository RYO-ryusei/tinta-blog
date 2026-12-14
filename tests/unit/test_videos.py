import pytest

from tinta.dominio.errores import VideoNoSoportado
from tinta.dominio.videos import (
    FabricaVideo,
    ProveedorVideo,
    Video,
    VideoFacebook,
    VideoTikTok,
    VideoYouTube,
)

fabrica = FabricaVideo()


@pytest.mark.parametrize("url", [
    "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    "https://youtu.be/dQw4w9WgXcQ",
    "https://youtu.be/dQw4w9WgXcQ?t=42",
    "https://www.youtube.com/shorts/dQw4w9WgXcQ",
    "https://m.youtube.com/watch?v=dQw4w9WgXcQ&feature=share",
    "https://www.youtube.com/embed/dQw4w9WgXcQ",
])
def test_youtube_reconoce_formas_comunes(url: str) -> None:
    video = fabrica.crear(url)
    assert video.plataforma == "youtube"
    assert video.id_externo == "dQw4w9WgXcQ"
    assert video.url_reproductor == "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"
    assert video.orientacion == "horizontal"


def test_tiktok_es_vertical_y_usa_su_reproductor() -> None:
    video = fabrica.crear("https://www.tiktok.com/@puno.noticias/video/7412345678901234567")
    assert video.plataforma == "tiktok"
    assert video.id_externo == "7412345678901234567"
    assert video.url_reproductor == "https://www.tiktok.com/player/v1/7412345678901234567"
    assert video.orientacion == "vertical"


@pytest.mark.parametrize("url", [
    "https://www.facebook.com/Tinta/videos/123456789012345",
    "https://www.facebook.com/watch/?v=123456789012345",
    "https://www.facebook.com/reel/123456789012345",
])
def test_facebook_reconoce_formas_comunes(url: str) -> None:
    video = fabrica.crear(url)
    assert video.plataforma == "facebook"
    assert video.id_externo == "123456789012345"
    assert video.url_reproductor.startswith("https://www.facebook.com/plugins/video.php?href=")
    assert "show_text=false" in video.url_reproductor


@pytest.mark.parametrize("url", [
    "",
    "no es un enlace",
    "https://vimeo.com/123456789",
    "https://www.youtube.com/",                       # sin id
    "https://www.youtube.com/watch?v=corto",          # id inválido
    "https://vm.tiktok.com/ZMabc123/",                # enlace corto: no se puede resolver sin red
    "javascript:alert(1)",
    "ftp://youtube.com/watch?v=dQw4w9WgXcQ",
    # Trucos de dominio: el host debe coincidir exactamente
    "https://youtube.com.malo.com/watch?v=dQw4w9WgXcQ",
    "https://malo.com/youtube.com/watch?v=dQw4w9WgXcQ",
    "https://notyoutube.com/watch?v=dQw4w9WgXcQ",
    "https://www.youtube.com@malo.com/watch?v=dQw4w9WgXcQ",
])
def test_enlaces_no_soportados_o_peligrosos(url: str) -> None:
    with pytest.raises(VideoNoSoportado):
        fabrica.crear(url)


def test_video_es_inmutable() -> None:
    video = fabrica.crear("https://youtu.be/dQw4w9WgXcQ")
    with pytest.raises(AttributeError):
        video.id_externo = "otro"  # type: ignore[misc]


def test_cada_proveedor_rechaza_enlaces_de_otro() -> None:
    with pytest.raises(VideoNoSoportado):
        VideoYouTube().incrustar("https://www.tiktok.com/@a/video/7412345678901234567")
    with pytest.raises(VideoNoSoportado):
        VideoTikTok().incrustar("https://youtu.be/dQw4w9WgXcQ")
    with pytest.raises(VideoNoSoportado):
        VideoFacebook().incrustar("https://youtu.be/dQw4w9WgXcQ")


def test_abierto_cerrado_se_agrega_un_proveedor_sin_tocar_la_fabrica() -> None:
    class VideoVimeo(ProveedorVideo):
        plataforma = "vimeo"
        dominios = frozenset({"vimeo.com"})

        def _extraer_id(self, url: str) -> str:
            id_ = url.rstrip("/").split("/")[-1]
            if not id_.isdigit():
                raise VideoNoSoportado("sin id")
            return id_

        def _url_reproductor(self, id_externo: str) -> str:
            return f"https://player.vimeo.com/video/{id_externo}"

        def _orientacion(self) -> str:
            return "horizontal"

    propia = FabricaVideo()
    propia.registrar(VideoVimeo())
    video: Video = propia.crear("https://vimeo.com/123456789")
    assert video.plataforma == "vimeo"
    assert video.url_reproductor == "https://player.vimeo.com/video/123456789"


def test_fabrica_sin_proveedores_no_se_puede_crear() -> None:
    with pytest.raises(ValueError):
        FabricaVideo([])


# ---- fase 2: reconstruir desde lo guardado --------------------------------------------
def test_reconstruir_da_el_mismo_video_que_crear() -> None:
    original = fabrica.crear("https://www.tiktok.com/@puno.noticias/video/7412345678901234567")
    copia = fabrica.reconstruir(original.plataforma, original.id_externo, original.url_original)
    assert copia == original


def test_reconstruir_con_plataforma_desconocida_falla() -> None:
    with pytest.raises(VideoNoSoportado):
        fabrica.reconstruir("vimeo", "123", "https://vimeo.com/123")


def test_enlace_demasiado_largo_se_rechaza() -> None:
    largo = "https://www.youtube.com/watch?v=dQw4w9WgXcQ&x=" + "a" * 500
    with pytest.raises(VideoNoSoportado):
        fabrica.crear(largo)
