from __future__ import annotations

import copy
import pickle
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from ...dominio.entidades import Comentario, Noticia, Seccion, Usuario
from ...dominio.errores import ConflictoDeDatos
from ...dominio.valores import EstadoCuenta, EstadoNoticia, Slug
from ...puertos.repositorios import (
    IRepositorioComentario,
    IRepositorioNoticia,
    IRepositorioSeccion,
    IRepositorioUsuario,
)


@dataclass
class BaseDatosMemoria:
    """Lo que normalmente guardaría la base de datos, en diccionarios."""

    noticias: dict[int, Noticia] = field(default_factory=dict)
    usuarios: dict[int, Usuario] = field(default_factory=dict)
    comentarios: dict[int, Comentario] = field(default_factory=dict)
    secciones: dict[int, Seccion] = field(default_factory=dict)
    siguiente: dict[str, int] = field(default_factory=lambda: {
        "noticias": 1, "usuarios": 1, "comentarios": 1, "secciones": 1})

    def nuevo_id(self, tabla: str) -> int:
        valor = self.siguiente[tabla]
        self.siguiente[tabla] = valor + 1
        return valor

    def instantanea(self) -> dict[str, Any]:
        return copy.deepcopy(self.__dict__)

    def restaurar(self, copia: dict[str, Any]) -> None:
        self.__dict__.update(copy.deepcopy(copia))

    def huella(self) -> bytes:
        """Resumen del contenido actual. Si no cambia, no hace falta revertir nada."""
        return pickle.dumps(self.__dict__, protocol=pickle.HIGHEST_PROTOCOL)


class RepositorioNoticiaMemoria(IRepositorioNoticia):
    def __init__(self, bd: BaseDatosMemoria) -> None:
        self._bd = bd

    def agregar(self, noticia: Noticia) -> None:
        if self.existe_slug(noticia.slug):  # igual que la restricción UNIQUE de la base real
            raise ConflictoDeDatos("Ya existe una noticia con esa URL")
        noticia.id = self._bd.nuevo_id("noticias")
        self._bd.noticias[noticia.id] = noticia

    def obtener(self, id: int) -> Noticia | None:
        return self._bd.noticias.get(id)

    def por_slug(self, anio: int, mes: int, slug: str) -> Noticia | None:
        for n in self._bd.noticias.values():
            f = n.fecha_publicacion
            if f and str(n.slug) == slug and f.year == anio and f.month == mes:
                return n
        return None

    def existe_slug(self, slug: Slug) -> bool:
        return any(n.slug == slug for n in self._bd.noticias.values())

    def _visibles(self, ahora: datetime, seccion_id: int | None) -> list[Noticia]:
        encontradas = [
            n for n in self._bd.noticias.values()
            if n.esta_visible(ahora) and (seccion_id is None or n.seccion_id == seccion_id)
        ]
        encontradas.sort(key=lambda n: (n.fecha_publicacion or datetime.min, n.id or 0),
                         reverse=True)
        return encontradas

    def publicadas(self, ahora: datetime, pagina: int = 1, por_pagina: int = 10,
                   seccion_id: int | None = None) -> list[Noticia]:
        inicio = (max(pagina, 1) - 1) * por_pagina
        return self._visibles(ahora, seccion_id)[inicio:inicio + por_pagina]

    def contar_publicadas(self, ahora: datetime, seccion_id: int | None = None) -> int:
        return len(self._visibles(ahora, seccion_id))

    def destacadas(self, ahora: datetime, limite: int = 3) -> list[Noticia]:
        return [n for n in self._visibles(ahora, None) if n.destacada][:limite]

    def archivo(self, ahora: datetime, anio: int, mes: int) -> list[Noticia]:
        return [n for n in self._visibles(ahora, None)
                if n.fecha_publicacion and n.fecha_publicacion.year == anio
                and n.fecha_publicacion.month == mes]

    def buscar(self, texto: str, ahora: datetime, limite: int = 20) -> list[Noticia]:
        buscado = texto.lower()
        return [
            n for n in self._visibles(ahora, None)
            if buscado in n.titulo.lower() or buscado in n.resumen.lower()
        ][:limite]

    def por_estado(self, estado: EstadoNoticia) -> list[Noticia]:
        return [n for n in self._bd.noticias.values() if n.estado is estado]

    def de_autor(self, autor_id: int) -> list[Noticia]:
        return [n for n in self._bd.noticias.values() if n.autor_id == autor_id]


class RepositorioUsuarioMemoria(IRepositorioUsuario):
    def __init__(self, bd: BaseDatosMemoria) -> None:
        self._bd = bd

    def agregar(self, usuario: Usuario) -> None:
        if self.por_correo(str(usuario.correo)) is not None:
            raise ConflictoDeDatos("Ya existe una cuenta con ese correo")
        usuario.id = self._bd.nuevo_id("usuarios")
        self._bd.usuarios[usuario.id] = usuario

    def obtener(self, id: int) -> Usuario | None:
        return self._bd.usuarios.get(id)

    def por_correo(self, correo: str) -> Usuario | None:
        for u in self._bd.usuarios.values():
            if str(u.correo) == correo.strip().lower():
                return u
        return None

    def listar(self, estado: EstadoCuenta | None = None) -> list[Usuario]:
        return [u for u in self._bd.usuarios.values() if estado is None or u.estado is estado]


class RepositorioComentarioMemoria(IRepositorioComentario):
    def __init__(self, bd: BaseDatosMemoria) -> None:
        self._bd = bd

    def agregar(self, comentario: Comentario) -> None:
        comentario.id = self._bd.nuevo_id("comentarios")
        self._bd.comentarios[comentario.id] = comentario

    def obtener(self, id: int) -> Comentario | None:
        return self._bd.comentarios.get(id)

    def de_noticia(self, noticia_id: int, solo_aprobados: bool = True) -> list[Comentario]:
        encontrados = [c for c in self._bd.comentarios.values()
                       if c.noticia_id == noticia_id and (c.aprobado or not solo_aprobados)]
        return sorted(encontrados, key=lambda c: c.fecha)

    def pendientes(self) -> list[Comentario]:
        return sorted((c for c in self._bd.comentarios.values() if not c.aprobado),
                      key=lambda c: c.fecha)

    def eliminar(self, comentario: Comentario) -> None:
        if comentario.id is not None:
            self._bd.comentarios.pop(comentario.id, None)


class RepositorioSeccionMemoria(IRepositorioSeccion):
    def __init__(self, bd: BaseDatosMemoria) -> None:
        self._bd = bd

    def agregar(self, seccion: Seccion) -> None:
        if self.por_slug(str(seccion.slug)) is not None:
            raise ConflictoDeDatos("Ya existe una sección con ese nombre")
        seccion.id = self._bd.nuevo_id("secciones")
        self._bd.secciones[seccion.id] = seccion

    def obtener(self, id: int) -> Seccion | None:
        return self._bd.secciones.get(id)

    def por_slug(self, slug: str) -> Seccion | None:
        for s in self._bd.secciones.values():
            if str(s.slug) == slug:
                return s
        return None

    def todas(self) -> list[Seccion]:
        return sorted(self._bd.secciones.values(), key=lambda s: (s.orden, s.nombre))
