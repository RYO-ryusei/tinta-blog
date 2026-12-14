import pytest

from tinta.dominio.errores import (
    ConflictoDeDatos,
    CredencialesInvalidas,
    NoEncontrado,
    PermisoDenegado,
    ValorInvalido,
)
from tinta.dominio.valores import EstadoCuenta, Rol


def test_registro_publico_crea_lector_pendiente_que_no_puede_entrar(app) -> None:  # type: ignore[no-untyped-def]
    u = app.usuarios.registrar_lector("Pedro Quispe", "pedro@x.com", "clave-larga-123")
    assert u.rol is Rol.LECTOR and u.estado is EstadoCuenta.PENDIENTE
    with pytest.raises(CredencialesInvalidas):
        app.usuarios.autenticar("pedro@x.com", "clave-larga-123")


def test_el_admin_aprueba_y_luego_puede_entrar(app, admin) -> None:  # type: ignore[no-untyped-def]
    u = app.usuarios.registrar_lector("Pedro Quispe", "pedro@x.com", "clave-larga-123")
    app.usuarios.aprobar_cuenta(admin, u.id)
    assert app.usuarios.autenticar("PEDRO@x.com", "clave-larga-123") is u


def test_correo_repetido_se_rechaza(app) -> None:  # type: ignore[no-untyped-def]
    app.usuarios.registrar_lector("Pedro Quispe", "pedro@x.com", "clave-larga-123")
    with pytest.raises(ConflictoDeDatos):
        app.usuarios.registrar_lector("Otro Pedro", "Pedro@X.com", "otra-clave-larga")


def test_clave_corta_no_crea_la_cuenta(app) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(ValorInvalido):
        app.usuarios.registrar_lector("Pedro Quispe", "pedro@x.com", "corta")


def test_solo_el_admin_invita_autores(app, admin, editor) -> None:  # type: ignore[no-untyped-def]
    u = app.usuarios.crear_usuario(admin, "Nueva Autora", "nueva@x.com", "clave-larga-123", Rol.AUTOR)
    assert u.activo and u.rol is Rol.AUTOR
    with pytest.raises(PermisoDenegado):
        app.usuarios.crear_usuario(editor, "Intruso", "i@x.com", "clave-larga-123", Rol.ADMINISTRADOR)


def test_autenticacion_mismo_error_para_correo_inexistente_y_clave_mala(app, admin) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(CredencialesInvalidas) as a:
        app.usuarios.autenticar("noexiste@x.com", "clave-de-prueba-1")
    with pytest.raises(CredencialesInvalidas) as b:
        app.usuarios.autenticar("admin@tinta.pe", "clave-equivocada")
    with pytest.raises(CredencialesInvalidas):
        app.usuarios.autenticar("no-es-correo", "x")
    assert str(a.value) == str(b.value)


def test_cuenta_suspendida_no_entra(app, admin, autor) -> None:  # type: ignore[no-untyped-def]
    app.usuarios.autenticar("autora@tinta.pe", "clave-de-prueba-1")
    app.usuarios.suspender_cuenta(admin, autor.id)
    with pytest.raises(CredencialesInvalidas):
        app.usuarios.autenticar("autora@tinta.pe", "clave-de-prueba-1")


def test_cambiar_clave_exige_la_actual(app, autor) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(CredencialesInvalidas):
        app.usuarios.cambiar_clave(autor.id, "mala", "clave-nueva-larga")
    app.usuarios.cambiar_clave(autor.id, "clave-de-prueba-1", "clave-nueva-larga")
    app.usuarios.autenticar("autora@tinta.pe", "clave-nueva-larga")
    with pytest.raises(CredencialesInvalidas):
        app.usuarios.autenticar("autora@tinta.pe", "clave-de-prueba-1")


def test_cambiar_rol_y_limites_del_admin(app, admin, autor) -> None:  # type: ignore[no-untyped-def]
    app.usuarios.cambiar_rol(admin, autor.id, Rol.EDITOR)
    assert autor.rol is Rol.EDITOR
    with pytest.raises(PermisoDenegado):
        app.usuarios.cambiar_rol(admin, admin.id, Rol.LECTOR)
    with pytest.raises(PermisoDenegado):
        app.usuarios.suspender_cuenta(admin, admin.id)
    with pytest.raises(NoEncontrado):
        app.usuarios.cambiar_rol(admin, 999, Rol.EDITOR)


def test_listar_solo_para_admin(app, admin, autor) -> None:  # type: ignore[no-untyped-def]
    assert {u.id for u in app.usuarios.listar(admin)} == {admin.id, autor.id}
    with pytest.raises(PermisoDenegado):
        app.usuarios.listar(autor)
