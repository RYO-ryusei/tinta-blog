"""La migración de Alembic debe dejar exactamente el esquema que describen los modelos."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("sqlalchemy")
alembic = pytest.importorskip("alembic")

from alembic import command  # noqa: E402
from alembic.autogenerate import compare_metadata  # noqa: E402
from alembic.config import Config  # noqa: E402
from alembic.migration import MigrationContext  # noqa: E402
from sqlalchemy import inspect  # noqa: E402

from tinta.adaptadores.orm.modelos import Base  # noqa: E402
from tinta.adaptadores.orm.sesion import crear_motor  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
TABLAS = {"usuarios", "secciones", "etiquetas", "noticias", "noticia_etiqueta", "comentarios"}


def _config(conexion: object) -> Config:
    config = Config()
    config.set_main_option("script_location", str(RAIZ / "migrations"))
    config.attributes["connection"] = conexion
    return config


def test_subir_deja_el_esquema_igual_a_los_modelos() -> None:
    motor = crear_motor("sqlite://")
    with motor.begin() as conexion:
        command.upgrade(_config(conexion), "head")
        assert TABLAS <= set(inspect(conexion).get_table_names())
        contexto = MigrationContext.configure(conexion, opts={"compare_type": True})
        assert compare_metadata(contexto, Base.metadata) == []


def test_bajar_borra_todas_las_tablas() -> None:
    motor = crear_motor("sqlite://")
    with motor.begin() as conexion:
        config = _config(conexion)
        command.upgrade(config, "head")
        command.downgrade(config, "base")
        assert TABLAS.isdisjoint(inspect(conexion).get_table_names())
