"""Modelos ORM (SQLAlchemy 2.0 con ``Mapped[T]``).

Son solo tablas: no tienen reglas de negocio. Las reglas viven en las entidades del dominio
y ``mapeadores.py`` traduce entre ambos mundos.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    MetaData,
    String,
    Table,
    Text,
)
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

#: Nombres fijos para restricciones e índices: Alembic y SQLite los necesitan estables.
CONVENCION_NOMBRES = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

#: TEXT de MySQL/MariaDB solo guarda 64 KB; una noticia larga necesita MEDIUMTEXT (16 MB).
TextoLargo = Text().with_variant(MEDIUMTEXT(), "mysql").with_variant(MEDIUMTEXT(), "mariadb")


def _ahora_utc() -> datetime:
    """UTC sin zona: el proyecto guarda siempre UTC."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=CONVENCION_NOMBRES)


class ConId:
    """Mixin: todas las tablas usan un id entero como clave primaria."""

    id: Mapped[int] = mapped_column(primary_key=True)


noticia_etiqueta = Table(
    "noticia_etiqueta",
    Base.metadata,
    Column("noticia_id", ForeignKey("noticias.id", ondelete="CASCADE"), primary_key=True),
    Column("etiqueta_id", ForeignKey("etiquetas.id", ondelete="CASCADE"), primary_key=True),
)


class UsuarioORM(ConId, Base):
    __tablename__ = "usuarios"

    nombre: Mapped[str] = mapped_column(String(80))
    correo: Mapped[str] = mapped_column(String(254), unique=True)
    hash_clave: Mapped[str] = mapped_column(String(255))
    rol: Mapped[str] = mapped_column(String(20))
    estado: Mapped[str] = mapped_column(String(20), index=True)
    fecha_solicitud: Mapped[datetime] = mapped_column(DateTime, default=_ahora_utc)
    # Se llena en la fase 4 (panel de usuarios); queda nulo mientras tanto.
    aprobada_por_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL")
    )


class SeccionORM(ConId, Base):
    __tablename__ = "secciones"

    nombre: Mapped[str] = mapped_column(String(60))
    slug: Mapped[str] = mapped_column(String(120), unique=True)
    orden: Mapped[int] = mapped_column(default=0)


class EtiquetaORM(ConId, Base):
    __tablename__ = "etiquetas"

    nombre: Mapped[str] = mapped_column(String(40), unique=True)


class NoticiaORM(ConId, Base):
    __tablename__ = "noticias"
    __table_args__ = (Index("ix_noticias_estado_fecha_publicacion", "estado",
                            "fecha_publicacion"),)

    titulo: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(120), unique=True)
    resumen: Mapped[str] = mapped_column(String(400))
    cuerpo_html: Mapped[str] = mapped_column(TextoLargo)
    estado: Mapped[str] = mapped_column(String(20))
    fecha_publicacion: Mapped[datetime | None] = mapped_column(DateTime)
    destacada: Mapped[bool] = mapped_column(Boolean, default=False)
    portada: Mapped[str | None] = mapped_column(String(255))
    motivo_devolucion: Mapped[str | None] = mapped_column(String(400))
    # El video se guarda como datos, nunca como HTML (el reproductor se arma al mostrar).
    video_plataforma: Mapped[str | None] = mapped_column(String(20))
    video_id: Mapped[str | None] = mapped_column(String(40))
    video_url: Mapped[str | None] = mapped_column(String(500))
    autor_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    seccion_id: Mapped[int] = mapped_column(ForeignKey("secciones.id"), index=True)

    etiquetas: Mapped[list[EtiquetaORM]] = relationship(
        secondary=noticia_etiqueta, order_by=EtiquetaORM.nombre, lazy="selectin"
    )


class ComentarioORM(ConId, Base):
    __tablename__ = "comentarios"

    noticia_id: Mapped[int] = mapped_column(
        ForeignKey("noticias.id", ondelete="CASCADE"), index=True
    )
    autor_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), index=True)
    texto: Mapped[str] = mapped_column(String(1000))
    aprobado: Mapped[bool] = mapped_column(Boolean, default=False)
    fecha: Mapped[datetime] = mapped_column(DateTime)


class RegistroAccionORM(ConId, Base):
    __tablename__ = "registro_acciones"

    usuario_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL"), index=True
    )
    accion: Mapped[str] = mapped_column(String(80))
    entidad: Mapped[str] = mapped_column(String(40))
    entidad_id: Mapped[int | None] = mapped_column()
    detalle: Mapped[str] = mapped_column(String(500), default="")
    fecha: Mapped[datetime] = mapped_column(DateTime, default=_ahora_utc, index=True)
