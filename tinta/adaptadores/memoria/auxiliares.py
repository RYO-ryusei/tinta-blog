"""Piezas falsas para pruebas: no usan librerías externas."""

from __future__ import annotations

import re
from typing import BinaryIO

from ...puertos.almacen import IAlmacenImagenes
from ...puertos.hasher import IHasherClaves
from ...puertos.sanitizador import ISanitizadorHTML


class SanitizadorDePrueba(ISanitizadorHTML):
    """Quita <script> y atributos on*. La versión real (nh3) llega en la fase 2."""

    def limpiar(self, html: str) -> str:
        sin_scripts = re.sub(r"<script.*?>.*?</script>", "", html, flags=re.I | re.S)
        return re.sub(r"\son\w+\s*=\s*(\"[^\"]*\"|'[^']*')", "", sin_scripts, flags=re.I)


class HasherDePrueba(IHasherClaves):
    """Hash trivial y rápido, solo para pruebas."""

    def hashear(self, clave: str) -> str:
        return "hash:" + clave[::-1]

    def verificar(self, hash_guardado: str, clave: str) -> bool:
        return hash_guardado == self.hashear(clave)


class AlmacenImagenesMemoria(IAlmacenImagenes):
    def __init__(self) -> None:
        self.archivos: dict[str, bytes] = {}
        self._contador = 0

    def guardar(self, archivo: BinaryIO, tipo: str) -> str:
        self._contador += 1
        nombre = f"img{self._contador}.{tipo}"
        self.archivos[nombre] = archivo.read()
        return nombre

    def eliminar(self, nombre: str) -> None:
        self.archivos.pop(nombre, None)
