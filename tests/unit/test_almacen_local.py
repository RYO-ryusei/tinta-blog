import io
from pathlib import Path

import pytest
from PIL import Image

from tinta.adaptadores.almacen_local import AlmacenLocal
from tinta.dominio.errores import ValorInvalido


def _imagen(modo: str = "RGB", tam: tuple[int, int] = (1200, 800), formato: str = "PNG") -> io.BytesIO:
    buffer = io.BytesIO()
    Image.new(modo, tam, "red" if modo != "L" else 128).save(buffer, formato)
    buffer.seek(0)
    return buffer


def _nombres(almacen: AlmacenLocal, base: str) -> list[str]:
    return [r.name.split("-", 1)[1] for r in almacen.archivos_de(base)]


def test_guarda_variantes_en_webp_y_jpeg(tmp_path: Path) -> None:
    almacen = AlmacenLocal(tmp_path)
    base = almacen.guardar(_imagen(tam=(3000, 2000)), "png")
    assert len(base) == 32
    assert _nombres(almacen, base) == [
        "1600.jpg", "1600.webp", "480.jpg", "480.webp", "960.jpg", "960.webp"]
    with Image.open(tmp_path / f"{base}-960.webp") as v:
        assert v.size == (960, 640) and v.format == "WEBP"


def test_no_agranda_las_imagenes_pequenas(tmp_path: Path) -> None:
    almacen = AlmacenLocal(tmp_path)
    base = almacen.guardar(_imagen(tam=(300, 200)), "png")
    assert _nombres(almacen, base) == ["300.jpg", "300.webp"]


def test_acepta_tipo_mime_y_extension_con_punto(tmp_path: Path) -> None:
    almacen = AlmacenLocal(tmp_path)
    assert almacen.guardar(_imagen(formato="JPEG"), "image/jpeg")
    assert almacen.guardar(_imagen(formato="WEBP"), ".webp")
    assert almacen.guardar(_imagen(formato="JPEG"), "JPG")


@pytest.mark.parametrize("modo", ["RGBA", "P", "L", "LA", "CMYK"])
def test_maneja_distintos_modos_de_color(tmp_path: Path, modo: str) -> None:
    formato = "JPEG" if modo == "CMYK" else "PNG"
    almacen = AlmacenLocal(tmp_path)
    base = almacen.guardar(_imagen(modo, (700, 400), formato), "jpg" if modo == "CMYK" else "png")
    assert len(almacen.archivos_de(base)) == 4


def test_rechaza_svg_aunque_diga_ser_png(tmp_path: Path) -> None:
    almacen = AlmacenLocal(tmp_path)
    svg = b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>"
    with pytest.raises(ValorInvalido):
        almacen.guardar(io.BytesIO(svg), "svg")
    with pytest.raises(ValorInvalido):
        almacen.guardar(io.BytesIO(svg), "png")
    assert list(tmp_path.iterdir()) == []


def test_rechaza_formatos_no_permitidos_y_archivos_falsos(tmp_path: Path) -> None:
    almacen = AlmacenLocal(tmp_path)
    with pytest.raises(ValorInvalido):
        almacen.guardar(_imagen(formato="GIF"), "png")
    with pytest.raises(ValorInvalido):
        almacen.guardar(io.BytesIO(b"no soy una imagen"), "png")
    with pytest.raises(ValorInvalido):
        almacen.guardar(_imagen(formato="JPEG"), "png")      # el contenido no coincide
    assert list(tmp_path.iterdir()) == []


def test_rechaza_archivos_de_mas_de_5_mb(tmp_path: Path) -> None:
    almacen = AlmacenLocal(tmp_path)
    with pytest.raises(ValorInvalido, match="MB"):
        almacen.guardar(io.BytesIO(b"0" * (5 * 1024 * 1024 + 1)), "png")


def test_rechaza_imagenes_con_demasiados_pixeles(tmp_path: Path) -> None:
    almacen = AlmacenLocal(tmp_path, max_pixeles=10_000)
    with pytest.raises(ValorInvalido, match="píxeles"):
        almacen.guardar(_imagen(tam=(200, 200)), "png")


def test_no_conserva_los_metadatos_exif(tmp_path: Path) -> None:
    imagen = Image.new("RGB", (100, 100))
    exif = imagen.getexif()
    exif[0x010F] = "Camara secreta"
    buffer = io.BytesIO()
    imagen.save(buffer, "JPEG", exif=exif)
    buffer.seek(0)
    almacen = AlmacenLocal(tmp_path)
    base = almacen.guardar(buffer, "jpg")
    for ruta in almacen.archivos_de(base):
        with Image.open(ruta) as guardada:
            assert dict(guardada.getexif()) == {}


def test_los_nombres_son_aleatorios(tmp_path: Path) -> None:
    almacen = AlmacenLocal(tmp_path)
    assert almacen.guardar(_imagen(), "png") != almacen.guardar(_imagen(), "png")


def test_eliminar_borra_todas_las_variantes(tmp_path: Path) -> None:
    almacen = AlmacenLocal(tmp_path)
    base = almacen.guardar(_imagen(), "png")
    otra = almacen.guardar(_imagen(), "png")
    almacen.eliminar(base)
    assert almacen.archivos_de(base) == [] and almacen.archivos_de(otra) != []


@pytest.mark.parametrize("nombre", ["../../etc/passwd", "*", "", "abc", "a" * 32 + "/../x"])
def test_eliminar_no_puede_salirse_de_la_carpeta(tmp_path: Path, nombre: str) -> None:
    almacen = AlmacenLocal(tmp_path)
    base = almacen.guardar(_imagen(), "png")
    almacen.eliminar(nombre)
    assert almacen.archivos_de(base) != []
