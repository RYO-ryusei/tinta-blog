"""Errores del dominio. Las capas externas los traducen (por ejemplo a HTTP 403 o 404)."""


class ErrorDominio(Exception):
    """Base de todos los errores de reglas del negocio."""


class ValorInvalido(ErrorDominio):
    """Un dato no cumple las reglas del objeto de valor o de la entidad."""


class TransicionInvalida(ErrorDominio):
    """Se intentó un cambio de estado que el ciclo de vida no permite."""


class PermisoDenegado(ErrorDominio):
    """El usuario no tiene permiso para la acción pedida."""


class VideoNoSoportado(ErrorDominio):
    """El enlace no pertenece a YouTube, TikTok ni Facebook, o no se pudo reconocer."""


class NoEncontrado(ErrorDominio):
    """No existe la entidad pedida (o no es visible para quien la pide)."""


class CredencialesInvalidas(ErrorDominio):
    """Correo o clave incorrectos. El mensaje es genérico a propósito."""


class ConflictoDeDatos(ErrorDominio):
    """El dato ya existe (por ejemplo, un correo repetido)."""
