"""Contenedor: arma los servicios con sus adaptadores (inyección de dependencias)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .adaptadores.memoria.auxiliares import (
    AlmacenImagenesMemoria,
    HasherDePrueba,
    SanitizadorDePrueba,
)
from .adaptadores.memoria.repositorios import BaseDatosMemoria
from .adaptadores.memoria.unidad_trabajo import UnidadTrabajoMemoria
from .adaptadores.auditoria import AuditoriaMemoria
from .dominio.videos import FabricaVideo
from .puertos.auditoria import IAuditoria
from .puertos.almacen import IAlmacenImagenes
from .puertos.hasher import IHasherClaves
from .puertos.sanitizador import ISanitizadorHTML
from .servicios.bus import BusEventos
from .servicios.comentarios import ServicioComentarios
from .servicios.noticias import ServicioNoticias
from .servicios.politicas import PoliticaPermisos
from .servicios.tipos import FabricaUnidadTrabajo, Reloj, ahora_utc
from .servicios.usuarios import ServicioUsuarios

if TYPE_CHECKING:
    from .config import ConfigBase


@dataclass
class Contenedor:
    noticias: ServicioNoticias
    comentarios: ServicioComentarios
    usuarios: ServicioUsuarios
    bus: BusEventos
    uow: FabricaUnidadTrabajo
    almacen: IAlmacenImagenes
    auditoria: IAuditoria


def _armar(
    uow: FabricaUnidadTrabajo,
    hasher: IHasherClaves,
    sanitizador: ISanitizadorHTML,
    almacen: IAlmacenImagenes,
    reloj: Reloj,
) -> Contenedor:
    """Conecta los servicios con sus adaptadores. Es lo único que cambia entre entornos."""
    politica = PoliticaPermisos()
    bus = BusEventos()
    return Contenedor(
        noticias=ServicioNoticias(uow, politica, sanitizador, FabricaVideo(), bus, reloj),
        comentarios=ServicioComentarios(uow, politica, bus, reloj),
        usuarios=ServicioUsuarios(uow, politica, hasher),
        bus=bus,
        uow=uow,
        almacen=almacen,
        auditoria=AuditoriaMemoria(),
    )


def crear_contenedor_en_memoria(
    reloj: Reloj = ahora_utc,
    hasher: IHasherClaves | None = None,
    sanitizador: ISanitizadorHTML | None = None,
) -> Contenedor:
    """Contenedor para pruebas del núcleo: sin base de datos ni librerías externas."""
    bd = BaseDatosMemoria()

    def uow() -> UnidadTrabajoMemoria:
        return UnidadTrabajoMemoria(bd)

    return _armar(
        uow,
        hasher or HasherDePrueba(),
        sanitizador or SanitizadorDePrueba(),
        AlmacenImagenesMemoria(),
        reloj,
    )


def crear_contenedor_sqlalchemy(config: ConfigBase, reloj: Reloj = ahora_utc,
                                crear_tablas: bool = False) -> Contenedor:
    """Contenedor real: SQLAlchemy, nh3, Pillow y Werkzeug.

    Las importaciones están aquí dentro a propósito: así el núcleo y sus pruebas siguen
    funcionando aunque SQLAlchemy, nh3 o Pillow no estén instalados.
    """
    from .adaptadores.almacen_local import AlmacenLocal
    from .adaptadores.auditoria import AuditoriaSQLA
    from .adaptadores.hasher_werkzeug import HasherWerkzeug
    from .adaptadores.orm.sesion import crear_fabrica_sesiones, crear_motor
    from .adaptadores.orm.sesion import crear_tablas as crear_tablas_directo
    from .adaptadores.sanitizador_nh3 import SanitizadorNh3
    from .adaptadores.unidad_trabajo_sqla import UnidadTrabajoSQLA

    motor = crear_motor(config.DATABASE_URL)
    if crear_tablas:   # atajo para desarrollo y pruebas; en producción se usa Alembic
        crear_tablas_directo(motor)
    sesiones = crear_fabrica_sesiones(motor)
    fabrica_video = FabricaVideo()

    def uow() -> UnidadTrabajoSQLA:
        return UnidadTrabajoSQLA(sesiones, fabrica_video)

    almacen = AlmacenLocal(config.DIRECTORIO_SUBIDAS, max_bytes=config.MAX_BYTES_IMAGEN)
    contenedor = _armar(uow, HasherWerkzeug(), SanitizadorNh3(), almacen, reloj)
    contenedor.auditoria = AuditoriaSQLA(sesiones)
    return contenedor
