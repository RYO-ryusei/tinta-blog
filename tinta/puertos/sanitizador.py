from abc import ABC, abstractmethod


class ISanitizadorHTML(ABC):
    """Limpia el HTML que escriben los autores. Se aplica al guardar, nunca al mostrar."""

    @abstractmethod
    def limpiar(self, html: str) -> str: ...
