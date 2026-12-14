"""Configuración por herencia (Factory Method + herencia, semana S11).

``ConfigBase`` define lo común y cada entorno la especializa. Los secretos NUNCA están en el
código: vienen de variables de entorno (en Plesk, de la pantalla de la aplicación Python).
"""

from __future__ import annotations

import os
import secrets
from collections.abc import Mapping
from pathlib import Path

RAIZ_PROYECTO = Path(__file__).resolve().parent.parent


class ConfigInvalida(RuntimeError):
    """Falta una variable obligatoria o tiene un valor inseguro."""


class ConfigBase:
    entorno = "base"
    DEBUG = False
    TESTING = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False
    RATELIMIT_ENABLED = True
    RATELIMIT_MAX_INTENTOS = 5
    RATELIMIT_VENTANA_SEGUNDOS = 60
    HSTS_ENABLED = False
    MAX_BYTES_IMAGEN = 5 * 1024 * 1024

    def __init__(self, variables: Mapping[str, str] | None = None) -> None:
        self._env: Mapping[str, str] = os.environ if variables is None else variables
        self.SECRET_KEY = self._clave_secreta()
        self.DATABASE_URL = self._url_base_datos()
        self.DIRECTORIO_SUBIDAS = Path(
            self._env.get("DIRECTORIO_SUBIDAS", str(RAIZ_PROYECTO / "static" / "uploads"))
        )

    # ---- ganchos que cada entorno puede cambiar --------------------------------------------
    def _clave_secreta(self) -> str:
        return self._env.get("SECRET_KEY") or secrets.token_hex(32)

    def _url_base_datos(self) -> str:
        return self._env.get("DATABASE_URL", "sqlite://")

    def como_diccionario(self) -> dict[str, object]:
        """Valores en MAYÚSCULAS, listos para ``app.config.update(...)`` de Flask."""
        return {n: getattr(self, n) for n in dir(self) if n.isupper()}


class ConfigDesarrollo(ConfigBase):
    entorno = "desarrollo"
    DEBUG = True

    def _url_base_datos(self) -> str:
        if "DATABASE_URL" in self._env:
            return self._env["DATABASE_URL"]
        carpeta = RAIZ_PROYECTO / "instance"
        carpeta.mkdir(exist_ok=True)
        return f"sqlite:///{(carpeta / 'tinta.db').as_posix()}"


class ConfigPruebas(ConfigBase):
    entorno = "pruebas"
    TESTING = True
    RATELIMIT_ENABLED = False

    def _url_base_datos(self) -> str:
        return "sqlite://"   # en memoria: cada prueba empieza limpia


class ConfigProduccion(ConfigBase):
    entorno = "produccion"
    SESSION_COOKIE_SECURE = True
    HSTS_ENABLED = True

    def _clave_secreta(self) -> str:
        clave = self._env.get("SECRET_KEY", "")
        if len(clave) < 32:
            raise ConfigInvalida("Producción exige SECRET_KEY de al menos 32 caracteres")
        return clave

    def _url_base_datos(self) -> str:
        url = self._env.get("DATABASE_URL", "")
        if not url:
            raise ConfigInvalida("Producción exige DATABASE_URL")
        return url


_ENTORNOS: dict[str, type[ConfigBase]] = {
    "desarrollo": ConfigDesarrollo,
    "pruebas": ConfigPruebas,
    "produccion": ConfigProduccion,
}


def obtener_config(nombre: str | None = None,
                   variables: Mapping[str, str] | None = None) -> ConfigBase:
    """Elige la configuración por nombre o por la variable TINTA_ENTORNO."""
    env = os.environ if variables is None else variables
    elegido = (nombre or env.get("TINTA_ENTORNO", "desarrollo")).lower()
    if elegido not in _ENTORNOS:
        raise ConfigInvalida(f"Entorno desconocido: {elegido!r}")
    return _ENTORNOS[elegido](variables)
