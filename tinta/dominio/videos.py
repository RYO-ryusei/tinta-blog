"""Videos incrustados. Se guardan como plataforma + identificador, nunca como HTML.

ProveedorVideo.incrustar() es un Template Method: los pasos son siempre los mismos
(reconocer, extraer el id, armar el reproductor) y cada subclase define sus detalles.
FabricaVideo elige el proveedor sin un ``if`` por plataforma (Factory Method + Strategy).
Para agregar Vimeo o Instagram basta una subclase nueva (abierto/cerrado).
"""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import dataclass
from urllib.parse import ParseResult, parse_qs, quote, urlparse

from .errores import VideoNoSoportado

#: Largo máximo del enlace original (es lo que cabe en la columna de la base de datos).
LARGO_MAX_URL = 500


@dataclass(frozen=True)
class Video:
    plataforma: str
    id_externo: str
    url_original: str
    url_reproductor: str
    orientacion: str  # "horizontal" o "vertical"


def _analizar(url: str) -> ParseResult | None:
    try:
        analizada = urlparse(url.strip())
    except ValueError:
        return None
    if analizada.scheme not in ("http", "https") or not analizada.hostname:
        return None
    return analizada


class ProveedorVideo(ABC):
    """Clase abstracta: define el algoritmo y deja los detalles a cada plataforma."""

    plataforma: str = ""
    dominios: frozenset[str] = frozenset()

    def incrustar(self, url: str) -> Video:
        """Template Method: reconocer -> extraer id -> armar reproductor."""
        if len(url.strip()) > LARGO_MAX_URL:
            raise VideoNoSoportado(f"El enlace no puede pasar de {LARGO_MAX_URL} caracteres")
        if not self._reconoce(url):
            raise VideoNoSoportado(f"El enlace no es de {self.plataforma}")
        return self.reconstruir(self._extraer_id(url), url.strip())

    def reconstruir(self, id_externo: str, url_original: str) -> Video:
        """Arma el Video desde lo guardado (plataforma ya elegida, id y enlace original).

        Lo usa el repositorio al leer de la base de datos: así el reproductor se arma al
        mostrar la página y un cambio de formato se corrige en una sola clase.
        """
        return Video(
            plataforma=self.plataforma,
            id_externo=id_externo,
            url_original=url_original,
            url_reproductor=self._url_reproductor(id_externo),
            orientacion=self._orientacion(),
        )

    def puede_incrustar(self, url: str) -> bool:
        return self._reconoce(url)

    def _reconoce(self, url: str) -> bool:
        analizada = _analizar(url)
        if analizada is None or analizada.hostname is None:
            return False
        if analizada.hostname.lower() not in self.dominios:  # host exacto, no "contiene"
            return False
        try:
            self._extraer_id(url)
        except VideoNoSoportado:
            return False
        return True

    @abstractmethod
    def _extraer_id(self, url: str) -> str: ...

    @abstractmethod
    def _url_reproductor(self, id_externo: str) -> str: ...

    @abstractmethod
    def _orientacion(self) -> str: ...


class VideoYouTube(ProveedorVideo):
    plataforma = "youtube"
    dominios = frozenset({"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"})
    _ID = re.compile(r"^[A-Za-z0-9_-]{11}$")

    def _extraer_id(self, url: str) -> str:
        analizada = _analizar(url)
        if analizada is None:
            raise VideoNoSoportado("Enlace de YouTube inválido")
        candidato = ""
        if analizada.hostname == "youtu.be":
            candidato = analizada.path.lstrip("/").split("/")[0]
        else:
            partes = [p for p in analizada.path.split("/") if p]
            if analizada.path == "/watch":
                candidato = parse_qs(analizada.query).get("v", [""])[0]
            elif len(partes) == 2 and partes[0] in ("shorts", "embed", "live"):
                candidato = partes[1]
        if not self._ID.match(candidato):
            raise VideoNoSoportado("No se encontró el identificador del video de YouTube")
        return candidato

    def _url_reproductor(self, id_externo: str) -> str:
        return f"https://www.youtube-nocookie.com/embed/{id_externo}"

    def _orientacion(self) -> str:
        return "horizontal"


class VideoTikTok(ProveedorVideo):
    plataforma = "tiktok"
    dominios = frozenset({"tiktok.com", "www.tiktok.com", "m.tiktok.com"})
    _RUTA = re.compile(r"^/@[\w.\-]+/video/(\d{6,25})/?$")

    def _extraer_id(self, url: str) -> str:
        analizada = _analizar(url)
        coincidencia = self._RUTA.match(analizada.path) if analizada else None
        if coincidencia is None:
            raise VideoNoSoportado(
                "Usa el enlace completo del video (tiktok.com/@usuario/video/...)"
            )
        return coincidencia.group(1)

    def _url_reproductor(self, id_externo: str) -> str:
        return f"https://www.tiktok.com/player/v1/{id_externo}"

    def _orientacion(self) -> str:
        return "vertical"


class VideoFacebook(ProveedorVideo):
    plataforma = "facebook"
    dominios = frozenset({"facebook.com", "www.facebook.com", "m.facebook.com"})
    _VIDEOS = re.compile(r"^/[\w.\-]+/videos/(\d{6,25})/?$")
    _REEL = re.compile(r"^/reel/(\d{6,25})/?$")

    def _extraer_id(self, url: str) -> str:
        analizada = _analizar(url)
        if analizada is None:
            raise VideoNoSoportado("Enlace de Facebook inválido")
        if analizada.path.rstrip("/") == "/watch":
            candidato = parse_qs(analizada.query).get("v", [""])[0]
            if re.fullmatch(r"\d{6,25}", candidato):
                return candidato
        for patron in (self._VIDEOS, self._REEL):
            coincidencia = patron.match(analizada.path)
            if coincidencia:
                return coincidencia.group(1)
        raise VideoNoSoportado("No se encontró el identificador del video de Facebook")

    def _url_reproductor(self, id_externo: str) -> str:
        origen = quote(f"https://www.facebook.com/watch/?v={id_externo}", safe="")
        return f"https://www.facebook.com/plugins/video.php?href={origen}&show_text=false"

    def _orientacion(self) -> str:
        return "horizontal"


class FabricaVideo:
    """Devuelve el Video del primer proveedor que reconoce el enlace."""

    def __init__(self, proveedores: Iterable[ProveedorVideo] | None = None) -> None:
        self._proveedores = list(
            proveedores
            if proveedores is not None
            else [VideoYouTube(), VideoTikTok(), VideoFacebook()]
        )
        if not self._proveedores:
            raise ValueError("La fábrica necesita al menos un proveedor")

    def registrar(self, proveedor: ProveedorVideo) -> None:
        self._proveedores.append(proveedor)

    def reconstruir(self, plataforma: str, id_externo: str, url_original: str) -> Video:
        """Vuelve a armar un Video guardado, sin volver a analizar el enlace."""
        for proveedor in self._proveedores:
            if proveedor.plataforma == plataforma:
                return proveedor.reconstruir(id_externo, url_original)
        raise VideoNoSoportado(f"Plataforma de video desconocida: {plataforma}")

    def crear(self, url: str) -> Video:
        for proveedor in self._proveedores:
            if proveedor.puede_incrustar(url):
                return proveedor.incrustar(url)
        raise VideoNoSoportado(
            "Solo se aceptan enlaces de video de YouTube, TikTok o Facebook"
        )
