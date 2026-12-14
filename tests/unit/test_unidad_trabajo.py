import pytest

from tinta.adaptadores.memoria.repositorios import BaseDatosMemoria
from tinta.adaptadores.memoria.unidad_trabajo import UnidadTrabajoMemoria
from tinta.dominio.entidades import Seccion


def test_confirmar_guarda() -> None:
    bd = BaseDatosMemoria()
    with UnidadTrabajoMemoria(bd) as uow:
        uow.secciones.agregar(Seccion("Local"))
        uow.confirmar()
    assert len(bd.secciones) == 1


def test_sin_confirmar_se_revierte() -> None:
    bd = BaseDatosMemoria()
    with UnidadTrabajoMemoria(bd) as uow:
        uow.secciones.agregar(Seccion("Local"))
    assert bd.secciones == {}


def test_si_hay_error_se_revierte_todo() -> None:
    bd = BaseDatosMemoria()
    with pytest.raises(RuntimeError):
        with UnidadTrabajoMemoria(bd) as uow:
            uow.secciones.agregar(Seccion("Local"))
            uow.secciones.agregar(Seccion("Región"))
            raise RuntimeError("falla a mitad del caso de uso")
    assert bd.secciones == {}


def test_los_ids_son_consecutivos_y_no_se_reutilizan_tras_revertir() -> None:
    bd = BaseDatosMemoria()
    with UnidadTrabajoMemoria(bd) as uow:
        uow.secciones.agregar(Seccion("Local"))
        uow.confirmar()
    with UnidadTrabajoMemoria(bd) as uow:
        uow.secciones.agregar(Seccion("Región"))
    with UnidadTrabajoMemoria(bd) as uow:
        s = Seccion("Cultura")
        uow.secciones.agregar(s)
        uow.confirmar()
    assert s.id == 2 and sorted(bd.secciones) == [1, 2]


def test_una_consulta_no_reemplaza_los_objetos_guardados() -> None:
    bd = BaseDatosMemoria()
    with UnidadTrabajoMemoria(bd) as uow:
        s = Seccion("Local")
        uow.secciones.agregar(s)
        uow.confirmar()
    with UnidadTrabajoMemoria(bd) as uow:
        assert uow.secciones.obtener(1) is s     # solo lectura: sin confirmar y sin revertir
    assert bd.secciones[1] is s


def test_cambiar_una_entidad_sin_confirmar_tambien_se_revierte() -> None:
    bd = BaseDatosMemoria()
    with UnidadTrabajoMemoria(bd) as uow:
        uow.secciones.agregar(Seccion("Local"))
        uow.confirmar()
    with UnidadTrabajoMemoria(bd) as uow:
        uow.secciones.obtener(1).nombre = "Cambiado"  # type: ignore[union-attr]
    assert bd.secciones[1].nombre == "Local"
