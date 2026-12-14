"""Almacén de imágenes en disco local con Pillow (Adapter del puerto IAlmacenImagenes).

Seguridad: la imagen se abre y se vuelve a guardar con Pillow, así que lo que queda en disco
lo escribimos nosotros y no el visitante. Solo JPG, PNG y WebP (nunca SVG), máximo 5 MB,
nombre aleatorio y sin metadatos EXIF (se pierde la ubicación GPS de las fotos).
"""

from __future__ import annotations

import re
import secrets
from io import BytesIO
from pathlib import Path
from typing import BinaryIO

from PIL import Image, ImageOps, UnidentifiedImageError

from ..dominio.errores import ValorInvalido
from ..puertos.almacen import IAlmacenImagenes

_FORMATOS = {"JPEG": "jpeg", "PNG": "png", "WEBP": "webp"}
_ALIAS_TIPO = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "webp": "webp"}
_NOMBRE_VALIDO = re.compile(r"^[0-9a-f]{32}$")


class AlmacenLocal(IAlmacenImagenes):
    """Guarda cada imagen en 3 anchos (480, 960 y 1600 px) y 2 formatos (WebP y JPEG).

    ``guardar`` devuelve el *nombre base* (32 letras hexadecimales). Los archivos son
    ``{base}-{ancho}.webp`` y ``{base}-{ancho}.jpg``. Nunca se agranda una imagen pequeña.
    """

    def __init__(
        self,
        directorio: Path,
        max_bytes: int = 5 * 1024 * 1024,
        max_pixeles: int = 40_000_000,
        anchos: tuple[int, ...] = (480, 960, 1600),
    ) -> None:
        self._directorio = Path(directorio)
        self._max_bytes = max_bytes
        self._max_pixeles = max_pixeles
        self._anchos = tuple(sorted(anchos))
        self._directorio.mkdir(parents=True, exist_ok=True)

    # ---- puerto ---------------------------------------------------------------------------
    def guardar(self, archivo: BinaryIO, tipo: str) -> str:
        declarado = self._normalizar_tipo(tipo)
        datos = archivo.read(self._max_bytes + 1)
        if len(datos) > self._max_bytes:
            raise ValorInvalido(f"La imagen no puede pesar más de {self._max_bytes // 1_048_576} MB")
        imagen = self._abrir(datos, declarado)

        base = secrets.token_hex(16)
        escritos: list[Path] = []
        try:
            for ancho in self._anchos_a_generar(imagen.width):
                variante = self._redimensionar(imagen, ancho)
                escritos.append(self._escribir(variante, base, ancho, "webp"))
                escritos.append(self._escribir(variante, base, ancho, "jpg"))
        except (OSError, ValueError) as error:
            for ruta in escritos:       # no dejar archivos a medias
                ruta.unlink(missing_ok=True)
            raise ValorInvalido("No se pudo procesar la imagen") from error
        return base

    def eliminar(self, nombre: str) -> None:
        for ruta in self.archivos_de(nombre):
            ruta.unlink(missing_ok=True)

    # ---- apoyo ----------------------------------------------------------------------------
    def archivos_de(self, nombre: str) -> list[Path]:
        """Archivos de una imagen. El nombre se valida para que no pueda escapar de la carpeta."""
        if not _NOMBRE_VALIDO.match(nombre):
            return []
        return sorted(self._directorio.glob(f"{nombre}-*"))

    @staticmethod
    def _normalizar_tipo(tipo: str) -> str:
        limpio = tipo.strip().lower().removeprefix("image/").lstrip(".")
        if limpio not in _ALIAS_TIPO:
            raise ValorInvalido("Solo se aceptan imágenes JPG, PNG o WebP")
        return _ALIAS_TIPO[limpio]

    def _abrir(self, datos: bytes, declarado: str) -> Image.Image:
        try:
            imagen = Image.open(BytesIO(datos))
            formato = _FORMATOS.get(imagen.format or "")
            if formato is None:
                raise ValorInvalido("Solo se aceptan imágenes JPG, PNG o WebP")
            if formato != declarado:
                raise ValorInvalido("El contenido del archivo no coincide con su tipo")
            if imagen.width * imagen.height > self._max_pixeles:
                raise ValorInvalido("La imagen tiene demasiados píxeles")
            imagen.load()
        except ValorInvalido:
            raise
        except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as e:
            raise ValorInvalido("El archivo no es una imagen válida") from e
        return ImageOps.exif_transpose(imagen)   # respeta la orientación de la cámara

    def _anchos_a_generar(self, ancho_original: int) -> list[int]:
        menores = [a for a in self._anchos if a < ancho_original]
        return menores + [min(ancho_original, self._anchos[-1])]

    @staticmethod
    def _redimensionar(imagen: Image.Image, ancho: int) -> Image.Image:
        if ancho >= imagen.width:
            return imagen.copy()
        alto = max(1, round(imagen.height * ancho / imagen.width))
        return imagen.resize((ancho, alto), Image.Resampling.LANCZOS)

    def _escribir(self, imagen: Image.Image, base: str, ancho: int, extension: str) -> Path:
        ruta = self._directorio / f"{base}-{ancho}.{extension}"
        if extension == "webp":
            con_alfa = imagen if imagen.mode in ("RGB", "RGBA") else imagen.convert("RGBA")
            con_alfa.save(ruta, "WEBP", quality=80, method=4)
        else:
            fondo = Image.new("RGB", imagen.size, (255, 255, 255))   # JPEG no tiene transparencia
            convertida = imagen.convert("RGBA")
            fondo.paste(convertida, mask=convertida.getchannel("A"))
            fondo.save(ruta, "JPEG", quality=82, optimize=True, progressive=True)
        return ruta
