"""Entorno de Alembic: conecta las migraciones con los modelos y la configuración."""

from logging.config import fileConfig

from alembic import context

from tinta.adaptadores.orm.modelos import Base
from tinta.adaptadores.orm.sesion import crear_motor
from tinta.config import obtener_config

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def _url() -> str:
    return config.get_main_option("sqlalchemy.url") or obtener_config().DATABASE_URL


def _correr(conexion) -> None:  # type: ignore[no-untyped-def]
    context.configure(
        connection=conexion,
        target_metadata=target_metadata,
        compare_type=True,
        # SQLite no sabe cambiar columnas con ALTER; "batch" reconstruye la tabla.
        render_as_batch=conexion.dialect.name == "sqlite",
    )
    with context.begin_transaction():
        context.run_migrations()


def migrar_sin_conexion() -> None:
    context.configure(url=_url(), target_metadata=target_metadata, literal_binds=True,
                      dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def migrar_con_conexion() -> None:
    # Las pruebas pasan una conexión ya abierta con config.attributes["connection"].
    conexion = config.attributes.get("connection")
    if conexion is not None:
        _correr(conexion)
        return
    motor = crear_motor(_url())
    with motor.connect() as conexion:
        _correr(conexion)
    motor.dispose()


if context.is_offline_mode():
    migrar_sin_conexion()
else:
    migrar_con_conexion()
