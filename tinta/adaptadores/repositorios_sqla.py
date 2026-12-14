"""Repositorios SQLAlchemy: implementan los puertos del núcleo (patrón Adapter + Repository).

Cada repositorio mantiene un *mapa de identidad*: la misma fila siempre devuelve la misma
entidad dentro de una unidad de trabajo. Al confirmar, ``sincronizar()`` copia el estado de
cada entidad a su fila, y SQLAlchemy escribe solo lo que cambió. Así el servicio modifica
entidades puras (``noticia.publicar(...)``) sin saber que existe una base de datos.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Generic, TypeVar

from sqlalchemy import ColumnElement, Select, String, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..dominio.entidades import Comentario, Noticia, Seccion, Usuario
from ..dominio.errores import ConflictoDeDatos
from ..dominio.valores import EstadoCuenta, EstadoNoticia, Slug
from ..dominio.videos import FabricaVideo
from ..puertos.repositorios import (
    IRepositorioComentario,
    IRepositorioNoticia,
    IRepositorioSeccion,
    IRepositorioUsuario,
)
from .orm import mapeadores as mapa
from .orm.modelos import (
    ComentarioORM,
    ConId,
    EtiquetaORM,
    NoticiaORM,
    SeccionORM,
    UsuarioORM,
)

E = TypeVar("E")            # entidad del dominio
F = TypeVar("F", bound=ConId)  # fila ORM

_VISIBLES = (EstadoNoticia.PUBLICADA.value, EstadoNoticia.PROGRAMADA.value)


class _RepositorioBase(ABC, Generic[E, F]):
    """Template Method: la base hace el trabajo común y cada repositorio define 3 ganchos."""

    _mensaje_conflicto = "Los datos entran en conflicto con otro registro"

    def __init__(self, sesion: Session) -> None:
        self._sesion = sesion
        self._seguidos: dict[int, tuple[E, F]] = {}   # id -> (entidad, fila)

    # ---- ganchos que cada repositorio define -------------------------------------------
    @abstractmethod
    def _nueva_fila(self, entidad: E) -> F: ...

    @abstractmethod
    def _a_dominio(self, fila: F) -> E: ...

    @abstractmethod
    def _volcar(self, entidad: E, fila: F) -> None: ...

    @abstractmethod
    def _asignar_id(self, entidad: E, id: int) -> None: ...

    # ---- trabajo común -------------------------------------------------------------------
    def _vaciar(self) -> None:
        """Envía los cambios pendientes a la base (sin confirmar la transacción)."""
        try:
            self._sesion.flush()
        except IntegrityError as error:
            raise ConflictoDeDatos(self._mensaje_conflicto) from error

    def _guardar_nueva(self, entidad: E) -> None:
        fila = self._nueva_fila(entidad)
        self._sesion.add(fila)
        self._vaciar()                      # aquí la base asigna el id
        self._asignar_id(entidad, fila.id)
        self._seguidos[fila.id] = (entidad, fila)

    def _adoptar(self, fila: F) -> E:
        """Convierte una fila en entidad, reutilizando la que ya se entregó antes."""
        previa = self._seguidos.get(fila.id)
        if previa is not None and previa[1] is fila:
            return previa[0]
        entidad = self._a_dominio(fila)
        self._seguidos[fila.id] = (entidad, fila)
        return entidad

    def _por_id(self, modelo: type[F], id: int) -> E | None:
        fila = self._sesion.get(modelo, id)
        return None if fila is None else self._adoptar(fila)

    def _lista(self, consulta: Select[tuple[F]]) -> list[E]:
        self.sincronizar()   # que la consulta vea los cambios hechos en memoria
        return [self._adoptar(f) for f in self._sesion.scalars(consulta).all()]

    def sincronizar(self) -> None:
        for entidad, fila in list(self._seguidos.values()):
            self._volcar(entidad, fila)

    def olvidar(self) -> None:
        self._seguidos.clear()


class RepositorioNoticiaSQLA(_RepositorioBase[Noticia, NoticiaORM], IRepositorioNoticia):
    _mensaje_conflicto = "Ya existe una noticia con esa URL, o la sección o el autor no existen"

    def __init__(self, sesion: Session, fabrica_video: FabricaVideo) -> None:
        super().__init__(sesion)
        self._fabrica_video = fabrica_video

    # ---- ganchos ---------------------------------------------------------------------------
    def _nueva_fila(self, entidad: Noticia) -> NoticiaORM:
        fila = NoticiaORM()
        self._volcar(entidad, fila)
        return fila

    def _a_dominio(self, fila: NoticiaORM) -> Noticia:
        return mapa.noticia_a_dominio(fila, self._fabrica_video)

    def _volcar(self, entidad: Noticia, fila: NoticiaORM) -> None:
        mapa.volcar_noticia(entidad, fila)
        nombres = [e.nombre for e in entidad.etiquetas]
        if {e.nombre for e in fila.etiquetas} != set(nombres):
            fila.etiquetas = self._etiquetas_orm(nombres)

    def _asignar_id(self, entidad: Noticia, id: int) -> None:
        entidad.id = id

    def _etiquetas_orm(self, nombres: list[str]) -> list[EtiquetaORM]:
        """Busca las etiquetas existentes y crea las que faltan."""
        if not nombres:
            return []
        existentes = {
            e.nombre: e
            for e in self._sesion.scalars(
                select(EtiquetaORM).where(EtiquetaORM.nombre.in_(nombres))
            )
        }
        resultado = []
        for nombre in nombres:
            etiqueta = existentes.get(nombre)
            if etiqueta is None:
                etiqueta = EtiquetaORM(nombre=nombre)
                self._sesion.add(etiqueta)
                existentes[nombre] = etiqueta
            resultado.append(etiqueta)
        return resultado

    # ---- puerto IRepositorioNoticia ---------------------------------------------------------
    def agregar(self, noticia: Noticia) -> None:
        self._guardar_nueva(noticia)

    def obtener(self, id: int) -> Noticia | None:
        return self._por_id(NoticiaORM, id)

    def por_slug(self, anio: int, mes: int, slug: str) -> Noticia | None:
        try:
            inicio = datetime(anio, mes, 1)
            fin = datetime(anio + 1, 1, 1) if mes == 12 else datetime(anio, mes + 1, 1)
        except ValueError:
            return None
        consulta = select(NoticiaORM).where(
            NoticiaORM.slug == slug,
            NoticiaORM.fecha_publicacion >= inicio,
            NoticiaORM.fecha_publicacion < fin,
        )
        self.sincronizar()
        fila = self._sesion.scalars(consulta).first()
        return None if fila is None else self._adoptar(fila)

    def existe_slug(self, slug: Slug) -> bool:
        self.sincronizar()
        cantidad = self._sesion.scalar(
            select(func.count()).select_from(NoticiaORM).where(NoticiaORM.slug == str(slug))
        )
        return bool(cantidad)

    @staticmethod
    def _condiciones_visibles(
        ahora: datetime, seccion_id: int | None = None
    ) -> list[ColumnElement[bool]]:
        condiciones: list[ColumnElement[bool]] = [
            NoticiaORM.estado.in_(_VISIBLES),
            NoticiaORM.fecha_publicacion.is_not(None),
            NoticiaORM.fecha_publicacion <= ahora,
        ]
        if seccion_id is not None:
            condiciones.append(NoticiaORM.seccion_id == seccion_id)
        return condiciones

    @staticmethod
    def _mas_nuevas_primero(consulta: Select[tuple[NoticiaORM]]) -> Select[tuple[NoticiaORM]]:
        return consulta.order_by(NoticiaORM.fecha_publicacion.desc(), NoticiaORM.id.desc())

    def publicadas(self, ahora: datetime, pagina: int = 1, por_pagina: int = 10,
                   seccion_id: int | None = None) -> list[Noticia]:
        consulta = self._mas_nuevas_primero(
            select(NoticiaORM).where(*self._condiciones_visibles(ahora, seccion_id))
        )
        inicio = (max(pagina, 1) - 1) * por_pagina
        return self._lista(consulta.offset(inicio).limit(por_pagina))

    def contar_publicadas(self, ahora: datetime, seccion_id: int | None = None) -> int:
        self.sincronizar()
        total = self._sesion.scalar(
            select(func.count()).select_from(NoticiaORM)
            .where(*self._condiciones_visibles(ahora, seccion_id))
        )
        return int(total or 0)

    def destacadas(self, ahora: datetime, limite: int = 3) -> list[Noticia]:
        consulta = self._mas_nuevas_primero(
            select(NoticiaORM)
            .where(*self._condiciones_visibles(ahora))
            .where(NoticiaORM.destacada.is_(True))
        )
        return self._lista(consulta.limit(limite))

    def archivo(self, ahora: datetime, anio: int, mes: int) -> list[Noticia]:
        try:
            inicio = datetime(anio, mes, 1)
            fin = datetime(anio + 1, 1, 1) if mes == 12 else datetime(anio, mes + 1, 1)
        except ValueError:
            return []
        consulta = self._mas_nuevas_primero(
            select(NoticiaORM).where(*self._condiciones_visibles(ahora)).where(
                NoticiaORM.fecha_publicacion >= inicio,
                NoticiaORM.fecha_publicacion < fin,
            )
        )
        return self._lista(consulta)

    def buscar(self, texto: str, ahora: datetime, limite: int = 20) -> list[Noticia]:
        buscado = texto.lower()
        # autoescape: un "%" o "_" escrito por el visitante se busca como texto, no como comodín
        coincide = or_(
            func.lower(NoticiaORM.titulo, type_=String).contains(buscado, autoescape=True),
            func.lower(NoticiaORM.resumen, type_=String).contains(buscado, autoescape=True),
        )
        consulta = self._mas_nuevas_primero(
            select(NoticiaORM).where(*self._condiciones_visibles(ahora)).where(coincide)
        )
        return self._lista(consulta.limit(limite))

    def por_estado(self, estado: EstadoNoticia) -> list[Noticia]:
        return self._lista(
            select(NoticiaORM).where(NoticiaORM.estado == estado.value).order_by(NoticiaORM.id)
        )

    def de_autor(self, autor_id: int) -> list[Noticia]:
        return self._lista(
            select(NoticiaORM).where(NoticiaORM.autor_id == autor_id).order_by(NoticiaORM.id)
        )


class RepositorioUsuarioSQLA(_RepositorioBase[Usuario, UsuarioORM], IRepositorioUsuario):
    _mensaje_conflicto = "Ya existe una cuenta con ese correo"

    def _nueva_fila(self, entidad: Usuario) -> UsuarioORM:
        fila = UsuarioORM()
        self._volcar(entidad, fila)
        return fila

    def _a_dominio(self, fila: UsuarioORM) -> Usuario:
        return mapa.usuario_a_dominio(fila)

    def _volcar(self, entidad: Usuario, fila: UsuarioORM) -> None:
        mapa.volcar_usuario(entidad, fila)

    def _asignar_id(self, entidad: Usuario, id: int) -> None:
        entidad.id = id

    def agregar(self, usuario: Usuario) -> None:
        self._guardar_nueva(usuario)

    def obtener(self, id: int) -> Usuario | None:
        return self._por_id(UsuarioORM, id)

    def por_correo(self, correo: str) -> Usuario | None:
        self.sincronizar()
        fila = self._sesion.scalars(
            select(UsuarioORM).where(UsuarioORM.correo == correo.strip().lower())
        ).first()
        return None if fila is None else self._adoptar(fila)

    def listar(self, estado: EstadoCuenta | None = None) -> list[Usuario]:
        consulta = select(UsuarioORM).order_by(UsuarioORM.id)
        if estado is not None:
            consulta = consulta.where(UsuarioORM.estado == estado.value)
        return self._lista(consulta)


class RepositorioComentarioSQLA(_RepositorioBase[Comentario, ComentarioORM],
                                IRepositorioComentario):
    _mensaje_conflicto = "La noticia o el autor del comentario no existen"

    def _nueva_fila(self, entidad: Comentario) -> ComentarioORM:
        fila = ComentarioORM()
        self._volcar(entidad, fila)
        return fila

    def _a_dominio(self, fila: ComentarioORM) -> Comentario:
        return mapa.comentario_a_dominio(fila)

    def _volcar(self, entidad: Comentario, fila: ComentarioORM) -> None:
        mapa.volcar_comentario(entidad, fila)

    def _asignar_id(self, entidad: Comentario, id: int) -> None:
        entidad.id = id

    def agregar(self, comentario: Comentario) -> None:
        self._guardar_nueva(comentario)

    def obtener(self, id: int) -> Comentario | None:
        return self._por_id(ComentarioORM, id)

    def de_noticia(self, noticia_id: int, solo_aprobados: bool = True) -> list[Comentario]:
        consulta = select(ComentarioORM).where(ComentarioORM.noticia_id == noticia_id)
        if solo_aprobados:
            consulta = consulta.where(ComentarioORM.aprobado.is_(True))
        return self._lista(consulta.order_by(ComentarioORM.fecha, ComentarioORM.id))

    def pendientes(self) -> list[Comentario]:
        return self._lista(
            select(ComentarioORM).where(ComentarioORM.aprobado.is_(False))
            .order_by(ComentarioORM.fecha, ComentarioORM.id)
        )

    def eliminar(self, comentario: Comentario) -> None:
        if comentario.id is None:
            return
        fila = self._sesion.get(ComentarioORM, comentario.id)
        self._seguidos.pop(comentario.id, None)
        if fila is not None:
            self._sesion.delete(fila)
            self._vaciar()


class RepositorioSeccionSQLA(_RepositorioBase[Seccion, SeccionORM], IRepositorioSeccion):
    _mensaje_conflicto = "Ya existe una sección con ese nombre"

    def _nueva_fila(self, entidad: Seccion) -> SeccionORM:
        fila = SeccionORM()
        self._volcar(entidad, fila)
        return fila

    def _a_dominio(self, fila: SeccionORM) -> Seccion:
        return mapa.seccion_a_dominio(fila)

    def _volcar(self, entidad: Seccion, fila: SeccionORM) -> None:
        mapa.volcar_seccion(entidad, fila)

    def _asignar_id(self, entidad: Seccion, id: int) -> None:
        entidad.id = id

    def agregar(self, seccion: Seccion) -> None:
        self._guardar_nueva(seccion)

    def obtener(self, id: int) -> Seccion | None:
        return self._por_id(SeccionORM, id)

    def por_slug(self, slug: str) -> Seccion | None:
        self.sincronizar()
        fila = self._sesion.scalars(select(SeccionORM).where(SeccionORM.slug == slug)).first()
        return None if fila is None else self._adoptar(fila)

    def todas(self) -> list[Seccion]:
        return self._lista(select(SeccionORM).order_by(SeccionORM.orden, SeccionORM.nombre))
