import pytest

from tinta.config import (
    ConfigDesarrollo,
    ConfigInvalida,
    ConfigProduccion,
    ConfigPruebas,
    obtener_config,
)

CLAVE = "x" * 40


def test_produccion_exige_clave_secreta_larga() -> None:
    with pytest.raises(ConfigInvalida, match="SECRET_KEY"):
        ConfigProduccion({"DATABASE_URL": "mysql+pymysql://u:p@localhost/db"})
    with pytest.raises(ConfigInvalida, match="SECRET_KEY"):
        ConfigProduccion({"SECRET_KEY": "corta", "DATABASE_URL": "mysql+pymysql://u:p@localhost/db"})


def test_produccion_exige_url_de_base_de_datos() -> None:
    with pytest.raises(ConfigInvalida, match="DATABASE_URL"):
        ConfigProduccion({"SECRET_KEY": CLAVE})


def test_produccion_activa_cookies_seguras() -> None:
    config = ConfigProduccion({"SECRET_KEY": CLAVE, "DATABASE_URL": "mysql+pymysql://u:p@h/db"})
    assert config.SESSION_COOKIE_SECURE and config.SESSION_COOKIE_HTTPONLY
    assert config.SESSION_COOKIE_SAMESITE == "Lax" and not config.DEBUG
    assert config.DATABASE_URL == "mysql+pymysql://u:p@h/db"


def test_pruebas_usa_sqlite_en_memoria_y_sin_limite_de_intentos() -> None:
    config = ConfigPruebas({})
    assert config.DATABASE_URL == "sqlite://" and config.TESTING and not config.RATELIMIT_ENABLED


def test_desarrollo_genera_una_clave_distinta_cada_vez_si_no_hay_variable() -> None:
    a, b = ConfigDesarrollo({"DATABASE_URL": "sqlite://"}), ConfigDesarrollo({"DATABASE_URL": "sqlite://"})
    assert a.SECRET_KEY != b.SECRET_KEY and len(a.SECRET_KEY) >= 32 and a.DEBUG


def test_no_hay_clave_escrita_en_el_codigo() -> None:
    assert ConfigDesarrollo({"SECRET_KEY": CLAVE, "DATABASE_URL": "sqlite://"}).SECRET_KEY == CLAVE


def test_obtener_config_por_nombre_y_por_variable() -> None:
    assert isinstance(obtener_config("pruebas", {}), ConfigPruebas)
    assert isinstance(obtener_config(None, {"TINTA_ENTORNO": "pruebas"}), ConfigPruebas)
    with pytest.raises(ConfigInvalida):
        obtener_config("inventado", {})


def test_como_diccionario_solo_trae_claves_en_mayusculas() -> None:
    datos = ConfigPruebas({}).como_diccionario()
    assert datos["TESTING"] is True and "SECRET_KEY" in datos and "entorno" not in datos
