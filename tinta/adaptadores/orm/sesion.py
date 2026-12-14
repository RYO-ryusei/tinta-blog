"""Motor y sesiones de SQLAlchemy. Es el único lugar que conoce la URL de conexión."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from .modelos import Base


def _activar_claves_foraneas(conexion_dbapi: Any, _registro: Any) -> None:
    """SQLite ignora las claves foráneas salvo que se pidan; MariaDB ya las exige."""
    cursor = conexion_dbapi.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def crear_motor(url: str) -> Engine:
    """Crea el motor según el tipo de base: SQLite (desarrollo/pruebas) o MariaDB."""
    parsed = make_url(url)
    opciones: dict[str, Any] = {}
    nombre = parsed.get_backend_name()
    if nombre == "sqlite":
        if parsed.database in (None, "", ":memory:"):
            # Una sola conexión compartida: si no, cada conexión vería su propia base vacía.
            opciones["connect_args"] = {"check_same_thread": False}
            opciones["poolclass"] = StaticPool
    elif nombre in ("mysql", "mariadb"):
        opciones["connect_args"] = {"charset": "utf8mb4"}
        opciones["pool_pre_ping"] = True   # el hosting compartido corta conexiones ociosas
        opciones["pool_recycle"] = 280
    motor = create_engine(url, **opciones)
    if nombre == "sqlite":
        event.listen(motor, "connect", _activar_claves_foraneas)
    return motor


def crear_tablas(motor: Engine) -> None:
    """Crea todas las tablas de golpe. Solo para pruebas; producción usa Alembic."""
    Base.metadata.create_all(motor)


def crear_fabrica_sesiones(motor: Engine) -> sessionmaker[Session]:
    # expire_on_commit=False: tras confirmar, las filas siguen legibles sin otra consulta.
    return sessionmaker(bind=motor, expire_on_commit=False)
