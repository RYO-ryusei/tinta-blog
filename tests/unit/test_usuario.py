import pytest

from tinta.dominio.entidades import Usuario
from tinta.dominio.errores import TransicionInvalida, ValorInvalido
from tinta.dominio.valores import Accion, EstadoCuenta, Rol

hash_falso = lambda c: "h:" + c  # noqa: E731


def usuario(rol: Rol = Rol.AUTOR, estado: EstadoCuenta = EstadoCuenta.APROBADA) -> Usuario:
    return Usuario.nuevo("Kevin Vilca", "kevin@unap.edu.pe", "clave-larga-123", hash_falso, rol, estado)


def test_la_clave_se_guarda_como_hash_no_en_texto() -> None:
    u = usuario()
    assert u.hash_clave == "h:clave-larga-123" and "clave-larga-123" != u.hash_clave


def test_clave_corta_se_rechaza_al_crear_y_al_cambiar() -> None:
    with pytest.raises(ValorInvalido):
        Usuario.nuevo("Kevin", "k@x.com", "corta", hash_falso)
    u = usuario()
    with pytest.raises(ValorInvalido):
        u.cambiar_clave("123456789", hash_falso)
    u.cambiar_clave("otra-clave-larga", hash_falso)
    assert u.hash_clave == "h:otra-clave-larga"


def test_cuenta_nueva_queda_pendiente_y_no_puede_nada() -> None:
    u = Usuario.nuevo("Lola Lector", "l@x.com", "clave-larga-123", hash_falso, Rol.ADMINISTRADOR)
    assert u.estado is EstadoCuenta.PENDIENTE and not u.activo
    assert not any(u.puede(a) for a in Accion)


@pytest.mark.parametrize("rol,accion,esperado", [
    (Rol.LECTOR, Accion.COMENTAR, True),
    (Rol.LECTOR, Accion.CREAR_NOTICIA, False),
    (Rol.AUTOR, Accion.CREAR_NOTICIA, True),
    (Rol.AUTOR, Accion.PUBLICAR, False),
    (Rol.AUTOR, Accion.EDITAR_CUALQUIERA, False),
    (Rol.EDITOR, Accion.PUBLICAR, True),
    (Rol.EDITOR, Accion.MODERAR_COMENTARIOS, True),
    (Rol.EDITOR, Accion.GESTIONAR_USUARIOS, False),
    (Rol.ADMINISTRADOR, Accion.GESTIONAR_USUARIOS, True),
    (Rol.ADMINISTRADOR, Accion.VER_AUDITORIA, True),
])
def test_permisos_por_rol(rol: Rol, accion: Accion, esperado: bool) -> None:
    assert usuario(rol).puede(accion) is esperado


def test_cuenta_suspendida_pierde_todos_los_permisos() -> None:
    u = usuario(Rol.ADMINISTRADOR)
    u.suspender()
    assert not u.puede(Accion.GESTIONAR_USUARIOS)
    u.aprobar()
    assert u.puede(Accion.GESTIONAR_USUARIOS)


def test_transiciones_de_cuenta_invalidas() -> None:
    u = usuario(estado=EstadoCuenta.PENDIENTE)
    with pytest.raises(TransicionInvalida):
        u.suspender()
    u.rechazar()
    with pytest.raises(TransicionInvalida):
        u.aprobar()
