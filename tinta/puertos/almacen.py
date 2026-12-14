from abc import ABC, abstractmethod
from typing import BinaryIO


class IAlmacenImagenes(ABC):
    @abstractmethod
    def guardar(self, archivo: BinaryIO, tipo: str) -> str:
        """Valida y guarda la imagen. Devuelve el nombre del archivo guardado."""

    @abstractmethod
    def eliminar(self, nombre: str) -> None: ...
