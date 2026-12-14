from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from tinta.contenedor import Contenedor, crear_contenedor_en_memoria
from tinta.dominio.entidades import Seccion, Usuario
from tinta.dominio.valores import EstadoCuenta, Rol


class RelojFalso:
    """Reloj que se controla desde la prueba."""

    def __init__(self) -> None:
        self.actual = datetime(2026, 12, 14, 10, 0, 0)

    def __call__(self) -> datetime:
        return self.actual

    def avanzar(self, **kwargs: int) -> None:
        self.actual += timedelta(**kwargs)


@pytest.fixture
def reloj() -> RelojFalso:
    return RelojFalso()


@pytest.fixture
def app(reloj: RelojFalso) -> Contenedor:
    return crear_contenedor_en_memoria(reloj=reloj)


def _crear(app: Contenedor, nombre: str, correo: str, rol: Rol) -> Usuario:
    usuario = Usuario.nuevo(nombre, correo, "clave-de-prueba-1", lambda c: "hash:" + c[::-1],
                            rol=rol, estado=EstadoCuenta.APROBADA)
    with app.uow() as uow:
        uow.usuarios.agregar(usuario)
        uow.confirmar()
    return usuario


@pytest.fixture
def admin(app: Contenedor) -> Usuario:
    return _crear(app, "Ada Admin", "admin@tinta.pe", Rol.ADMINISTRADOR)


@pytest.fixture
def editor(app: Contenedor) -> Usuario:
    return _crear(app, "Edgar Editor", "editor@tinta.pe", Rol.EDITOR)


@pytest.fixture
def autor(app: Contenedor) -> Usuario:
    return _crear(app, "Aura Autora", "autora@tinta.pe", Rol.AUTOR)


@pytest.fixture
def otro_autor(app: Contenedor) -> Usuario:
    return _crear(app, "Omar Otro", "omar@tinta.pe", Rol.AUTOR)


@pytest.fixture
def lector(app: Contenedor) -> Usuario:
    return _crear(app, "Lola Lectora", "lola@tinta.pe", Rol.LECTOR)


@pytest.fixture
def seccion(app: Contenedor) -> Seccion:
    s = Seccion("Cultura")
    with app.uow() as uow:
        uow.secciones.agregar(s)
        uow.confirmar()
    return s
