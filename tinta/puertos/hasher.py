from abc import ABC, abstractmethod


class IHasherClaves(ABC):
    @abstractmethod
    def hashear(self, clave: str) -> str: ...

    @abstractmethod
    def verificar(self, hash_guardado: str, clave: str) -> bool: ...
