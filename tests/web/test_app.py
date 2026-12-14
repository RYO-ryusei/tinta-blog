from __future__ import annotations

import re

from tinta import create_app
from tinta.config import ConfigDesarrollo, ConfigProduccion, ConfigPruebas


TOKEN = re.compile(r'name="csrf_token" value="([^"]+)"')


def _app():
    return create_app(ConfigPruebas({"SECRET_KEY": "x" * 40}), crear_tablas=True)


def test_portada_y_login_se_pueden_abrir() -> None:
    cliente = _app().test_client()
    assert cliente.get("/").status_code == 200
    assert cliente.get("/auth/login").status_code == 200


def test_las_escrituras_exigen_csrf() -> None:
    cliente = _app().test_client()
    respuesta = cliente.post("/auth/registro", data={"nombre": "Ana"})
    assert respuesta.status_code == 400


def test_registro_recibe_token_y_muestra_confirmacion() -> None:
    cliente = _app().test_client()
    pagina = cliente.get("/auth/registro").get_data(as_text=True)
    token = TOKEN.search(pagina)
    assert token is not None
    respuesta = cliente.post(
        "/auth/registro",
        data={
            "csrf_token": token.group(1),
            "nombre": "Ana Puno",
            "correo": "ana@example.com",
            "clave": "clave-segura-123",
        },
    )
    assert respuesta.status_code == 302
    assert respuesta.headers["Location"].endswith("/auth/login")


def test_csp_no_permite_estilos_inline() -> None:
    respuesta = _app().test_client().get("/")
    politica = respuesta.headers["Content-Security-Policy"]
    assert "style-src 'self'" in politica
    assert "unsafe-inline" not in politica


def test_produccion_envia_hsts() -> None:
    config = ConfigProduccion({"SECRET_KEY": "x" * 40, "DATABASE_URL": "sqlite://"})
    respuesta = create_app(config, crear_tablas=True).test_client().get("/")
    assert "max-age=31536000" in respuesta.headers["Strict-Transport-Security"]


def test_login_limita_intentos_por_ip() -> None:
    config = ConfigDesarrollo({"SECRET_KEY": "x" * 40, "DATABASE_URL": "sqlite://"})
    cliente = create_app(config, crear_tablas=True).test_client()
    token = TOKEN.search(cliente.get("/auth/login").get_data(as_text=True))
    assert token is not None
    for _ in range(5):
        respuesta = cliente.post("/auth/login", data={
            "csrf_token": token.group(1), "correo": "no@existe.pe", "clave": "incorrecta",
        })
        assert respuesta.status_code == 200
    assert cliente.post("/auth/login", data={
        "csrf_token": token.group(1), "correo": "no@existe.pe", "clave": "incorrecta",
    }).status_code == 429
