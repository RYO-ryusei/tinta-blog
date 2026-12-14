"""Objetos de valor y enumeraciones. Son inmutables y se validan al crearse."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from enum import Enum

from .errores import ValorInvalido


class EstadoNoticia(Enum):
    BORRADOR = "borrador"
    EN_REVISION = "en_revision"
    PROGRAMADA = "programada"
    PUBLICADA = "publicada"
    ARCHIVADA = "archivada"


class Rol(Enum):
    ADMINISTRADOR = "administrador"
    EDITOR = "editor"
    AUTOR = "autor"
    LECTOR = "lector"


class EstadoCuenta(Enum):
    PENDIENTE = "pendiente"
    APROBADA = "aprobada"
    RECHAZADA = "rechazada"
    SUSPENDIDA = "suspendida"


class Accion(Enum):
    """Acciones que se pueden permitir o negar según el rol."""

    CREAR_NOTICIA = "crear_noticia"
    EDITAR_PROPIA = "editar_propia"
    EDITAR_CUALQUIERA = "editar_cualquiera"
    ENVIAR_A_REVISION = "enviar_a_revision"
    PUBLICAR = "publicar"
    PROGRAMAR = "programar"
    DEVOLVER = "devolver"
    ARCHIVAR = "archivar"
    COMENTAR = "comentar"
    MODERAR_COMENTARIOS = "moderar_comentarios"
    GESTIONAR_SECCIONES = "gestionar_secciones"
    GESTIONAR_USUARIOS = "gestionar_usuarios"
    VER_AUDITORIA = "ver_auditoria"


_EDITORIALES = frozenset(
    {
        Accion.CREAR_NOTICIA,
        Accion.EDITAR_PROPIA,
        Accion.EDITAR_CUALQUIERA,
        Accion.ENVIAR_A_REVISION,
        Accion.PUBLICAR,
        Accion.PROGRAMAR,
        Accion.DEVOLVER,
        Accion.ARCHIVAR,
        Accion.COMENTAR,
        Accion.MODERAR_COMENTARIOS,
        Accion.GESTIONAR_SECCIONES,
    }
)

#: Qué puede hacer cada rol. El administrador puede todo.
PERMISOS_POR_ROL: dict[Rol, frozenset[Accion]] = {
    Rol.ADMINISTRADOR: frozenset(Accion),
    Rol.EDITOR: _EDITORIALES,
    Rol.AUTOR: frozenset(
        {
            Accion.CREAR_NOTICIA,
            Accion.EDITAR_PROPIA,
            Accion.ENVIAR_A_REVISION,
            Accion.COMENTAR,
        }
    ),
    Rol.LECTOR: frozenset({Accion.COMENTAR}),
}


def _sin_tildes(texto: str) -> str:
    descompuesto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


_PATRON_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_PATRON_CORREO = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")


@dataclass(frozen=True)
class Slug:
    """Texto para URL legible: minúsculas, sin tildes, palabras unidas por guiones."""

    texto: str

    def __post_init__(self) -> None:
        if not _PATRON_SLUG.match(self.texto) or len(self.texto) > 120:
            raise ValorInvalido(f"Slug inválido: {self.texto!r}")

    @classmethod
    def desde_titulo(cls, titulo: str) -> Slug:
        base = _sin_tildes(titulo).lower()
        base = re.sub(r"[^a-z0-9]+", "-", base).strip("-")
        base = base[:120].strip("-")
        if not base:
            raise ValorInvalido("No se puede crear un slug a partir de ese título")
        return cls(base)

    def con_sufijo(self, numero: int) -> Slug:
        sufijo = f"-{numero}"
        return Slug(self.texto[: 120 - len(sufijo)].rstrip("-") + sufijo)

    def __str__(self) -> str:
        return self.texto


@dataclass(frozen=True)
class Correo:
    """Dirección de correo normalizada en minúsculas."""

    direccion: str

    def __post_init__(self) -> None:
        normalizada = self.direccion.strip().lower()
        if len(normalizada) > 254 or not _PATRON_CORREO.match(normalizada):
            raise ValorInvalido("El correo no tiene un formato válido")
        object.__setattr__(self, "direccion", normalizada)

    def __str__(self) -> str:
        return self.direccion


@dataclass(frozen=True)
class Etiqueta:
    """Palabra clave de una noticia, siempre en minúsculas."""

    nombre: str

    def __post_init__(self) -> None:
        limpio = " ".join(self.nombre.split()).lower()
        if not limpio or len(limpio) > 40:
            raise ValorInvalido("La etiqueta debe tener entre 1 y 40 caracteres")
        object.__setattr__(self, "nombre", limpio)
