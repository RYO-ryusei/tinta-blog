import pytest

from tinta.dominio.errores import PermisoDenegado
from tinta.dominio.valores import Accion
from tinta.servicios.politicas import PoliticaPermisos

politica = PoliticaPermisos()


def test_sin_usuario_se_deniega(admin) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(PermisoDenegado):
        politica.verificar(None, Accion.COMENTAR)


def test_verificar_segun_rol(autor, editor) -> None:  # type: ignore[no-untyped-def]
    politica.verificar(editor, Accion.PUBLICAR)
    with pytest.raises(PermisoDenegado):
        politica.verificar(autor, Accion.PUBLICAR)
