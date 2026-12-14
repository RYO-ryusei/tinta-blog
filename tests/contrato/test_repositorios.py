"""Pruebas de contrato: el MISMO conjunto corre contra el repositorio en memoria y contra
SQLAlchemy. Si pasan las dos versiones, cumplen el mismo puerto (principio de Liskov).
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import datetime, timedelta

import pytest

from tinta.adaptadores.memoria.repositorios import BaseDatosMemoria
from tinta.adaptadores.memoria.unidad_trabajo import UnidadTrabajoMemoria
from tinta.dominio.entidades import Comentario, Noticia, Seccion, Usuario
from tinta.dominio.errores import ConflictoDeDatos
from tinta.dominio.valores import EstadoCuenta, EstadoNoticia, Etiqueta, Rol
from tinta.dominio.videos import FabricaVideo
from tinta.puertos.unidad_trabajo import IUnidadDeTrabajo

FabricaUow = Callable[[], IUnidadDeTrabajo]
AHORA = datetime(2026, 12, 14, 10, 0, 0)
TIKTOK = "https://www.tiktok.com/@puno.noticias/video/7412345678901234567"


@pytest.fixture(params=["memoria", "sqlalchemy"])
def fabrica_uow(request: pytest.FixtureRequest) -> Iterator[FabricaUow]:
    if request.param == "memoria":
        bd = BaseDatosMemoria()
        yield lambda: UnidadTrabajoMemoria(bd)
        return
    pytest.importorskip("sqlalchemy")
    from tinta.adaptadores.orm.sesion import crear_fabrica_sesiones, crear_motor, crear_tablas
    from tinta.adaptadores.unidad_trabajo_sqla import UnidadTrabajoSQLA

    motor = crear_motor("sqlite://")
    crear_tablas(motor)
    sesiones = crear_fabrica_sesiones(motor)
    yield lambda: UnidadTrabajoSQLA(sesiones, FabricaVideo())
    motor.dispose()


# ---- ayudas ---------------------------------------------------------------------------------
def _usuario(fabrica: FabricaUow, correo: str = "autora@tinta.pe", rol: Rol = Rol.AUTOR) -> int:
    usuario = Usuario.nuevo("Aura Autora", correo, "clave-de-prueba-1", lambda c: "hash:" + c,
                            rol=rol, estado=EstadoCuenta.APROBADA)
    with fabrica() as uow:
        uow.usuarios.agregar(usuario)
        uow.confirmar()
    assert usuario.id is not None
    return usuario.id


def _seccion(fabrica: FabricaUow, nombre: str = "Cultura", orden: int = 0) -> int:
    seccion = Seccion(nombre, orden=orden)
    with fabrica() as uow:
        uow.secciones.agregar(seccion)
        uow.confirmar()
    assert seccion.id is not None
    return seccion.id


def _noticia(fabrica: FabricaUow, autor_id: int, seccion_id: int, titulo: str = "Fiesta en Puno",
             publicada: datetime | None = None, destacada: bool = False,
             etiquetas: tuple[str, ...] = ()) -> int:
    noticia = Noticia.nueva(titulo, "Resumen de prueba", "<p>Cuerpo</p>", autor_id, seccion_id,
                            etiquetas=[Etiqueta(e) for e in etiquetas])
    if publicada is not None:
        noticia.enviar_a_revision()
        noticia.publicar(publicada)
        noticia.destacar(destacada)
    with fabrica() as uow:
        uow.noticias.agregar(noticia)
        uow.confirmar()
    assert noticia.id is not None
    return noticia.id


# ---- secciones ------------------------------------------------------------------------------
def test_seccion_se_guarda_y_se_busca(fabrica_uow: FabricaUow) -> None:
    sid = _seccion(fabrica_uow, "Educación")
    with fabrica_uow() as uow:
        assert uow.secciones.obtener(sid).nombre == "Educación"  # type: ignore[union-attr]
        assert str(uow.secciones.por_slug("educacion").slug) == "educacion"  # type: ignore[union-attr]
        assert uow.secciones.por_slug("no-existe") is None
        assert uow.secciones.obtener(999) is None


def test_secciones_salen_ordenadas(fabrica_uow: FabricaUow) -> None:
    _seccion(fabrica_uow, "Deportes", orden=2)
    _seccion(fabrica_uow, "Local", orden=1)
    _seccion(fabrica_uow, "Cultura", orden=1)
    with fabrica_uow() as uow:
        assert [s.nombre for s in uow.secciones.todas()] == ["Cultura", "Local", "Deportes"]


def test_seccion_repetida_es_conflicto(fabrica_uow: FabricaUow) -> None:
    _seccion(fabrica_uow, "Local")
    with pytest.raises(ConflictoDeDatos):
        _seccion(fabrica_uow, "Local")


# ---- usuarios -------------------------------------------------------------------------------
def test_usuario_ida_y_vuelta(fabrica_uow: FabricaUow) -> None:
    uid = _usuario(fabrica_uow, "Aura@Tinta.pe", Rol.EDITOR)
    with fabrica_uow() as uow:
        u = uow.usuarios.obtener(uid)
        assert u is not None
        assert (u.nombre, str(u.correo), u.rol, u.estado) == (
            "Aura Autora", "aura@tinta.pe", Rol.EDITOR, EstadoCuenta.APROBADA)
        assert u.hash_clave == "hash:clave-de-prueba-1"
        assert uow.usuarios.por_correo("  AURA@tinta.pe ") is u   # mismo objeto en la unidad


def test_usuario_inexistente(fabrica_uow: FabricaUow) -> None:
    with fabrica_uow() as uow:
        assert uow.usuarios.obtener(1) is None
        assert uow.usuarios.por_correo("nadie@tinta.pe") is None


def test_correo_repetido_es_conflicto(fabrica_uow: FabricaUow) -> None:
    _usuario(fabrica_uow, "uno@tinta.pe")
    with pytest.raises(ConflictoDeDatos):
        _usuario(fabrica_uow, "uno@tinta.pe")


def test_cambios_de_usuario_se_guardan_al_confirmar(fabrica_uow: FabricaUow) -> None:
    usuario = Usuario.nuevo("Lola Lectora", "lola@tinta.pe", "clave-de-prueba-1", str)
    with fabrica_uow() as uow:
        uow.usuarios.agregar(usuario)
        uow.confirmar()
    with fabrica_uow() as uow:
        uow.usuarios.obtener(usuario.id).aprobar()  # type: ignore[arg-type, union-attr]
        uow.confirmar()
    with fabrica_uow() as uow:
        assert uow.usuarios.obtener(usuario.id).estado is EstadoCuenta.APROBADA  # type: ignore[arg-type, union-attr]
        assert [u.nombre for u in uow.usuarios.listar(EstadoCuenta.PENDIENTE)] == []
        assert len(uow.usuarios.listar(EstadoCuenta.APROBADA)) == 1


def test_cambios_sin_confirmar_no_se_guardan(fabrica_uow: FabricaUow) -> None:
    uid = _usuario(fabrica_uow)
    with fabrica_uow() as uow:
        uow.usuarios.obtener(uid).asignar_rol(Rol.ADMINISTRADOR)  # type: ignore[union-attr]
    with fabrica_uow() as uow:
        assert uow.usuarios.obtener(uid).rol is Rol.AUTOR  # type: ignore[union-attr]


# ---- noticias -------------------------------------------------------------------------------
def test_noticia_ida_y_vuelta_completa(fabrica_uow: FabricaUow) -> None:
    autor, seccion = _usuario(fabrica_uow), _seccion(fabrica_uow)
    noticia = Noticia.nueva("Fiesta de la Candelaria", "Resumen", "<p>Hola</p>", autor, seccion,
                            etiquetas=[Etiqueta("Fiesta"), Etiqueta("puno")])
    noticia.asignar_video(FabricaVideo().crear(TIKTOK))
    noticia.portada = "abc123"
    with fabrica_uow() as uow:
        uow.noticias.agregar(noticia)
        uow.confirmar()
    with fabrica_uow() as uow:
        leida = uow.noticias.obtener(noticia.id)  # type: ignore[arg-type]
        assert leida is not None
        assert (leida.titulo, str(leida.slug), leida.resumen, leida.cuerpo_html) == (
            "Fiesta de la Candelaria", "fiesta-de-la-candelaria", "Resumen", "<p>Hola</p>")
        assert leida.estado is EstadoNoticia.BORRADOR
        assert (leida.autor_id, leida.seccion_id, leida.portada) == (autor, seccion, "abc123")
        assert {e.nombre for e in leida.etiquetas} == {"fiesta", "puno"}
        assert leida.video == noticia.video
        assert leida.video.orientacion == "vertical"  # type: ignore[union-attr]


def test_cambios_de_estado_se_guardan(fabrica_uow: FabricaUow) -> None:
    nid = _noticia(fabrica_uow, _usuario(fabrica_uow), _seccion(fabrica_uow))
    with fabrica_uow() as uow:
        n = uow.noticias.obtener(nid)
        n.enviar_a_revision()  # type: ignore[union-attr]
        n.publicar(AHORA)  # type: ignore[union-attr]
        n.destacar(True)  # type: ignore[union-attr]
        uow.confirmar()
    with fabrica_uow() as uow:
        n = uow.noticias.obtener(nid)
        assert n.estado is EstadoNoticia.PUBLICADA  # type: ignore[union-attr]
        assert n.fecha_publicacion == AHORA  # type: ignore[union-attr]
        assert n.destacada  # type: ignore[union-attr]


def test_editar_cambia_texto_etiquetas_y_quita_video(fabrica_uow: FabricaUow) -> None:
    nid = _noticia(fabrica_uow, _usuario(fabrica_uow), _seccion(fabrica_uow),
                   etiquetas=("uno", "dos"))
    with fabrica_uow() as uow:
        n = uow.noticias.obtener(nid)
        n.editar("Título nuevo", "Otro resumen", "<p>Nuevo</p>", [Etiqueta("dos"), Etiqueta("tres")])  # type: ignore[union-attr]
        n.asignar_video(FabricaVideo().crear(TIKTOK))  # type: ignore[union-attr]
        uow.confirmar()
    with fabrica_uow() as uow:
        n = uow.noticias.obtener(nid)
        assert n.titulo == "Título nuevo"  # type: ignore[union-attr]
        assert {e.nombre for e in n.etiquetas} == {"dos", "tres"}  # type: ignore[union-attr]
        assert n.video is not None  # type: ignore[union-attr]
        n.asignar_video(None)  # type: ignore[union-attr]
        uow.confirmar()
    with fabrica_uow() as uow:
        assert uow.noticias.obtener(nid).video is None  # type: ignore[union-attr]


def test_noticia_sin_confirmar_no_queda(fabrica_uow: FabricaUow) -> None:
    autor, seccion = _usuario(fabrica_uow), _seccion(fabrica_uow)
    with fabrica_uow() as uow:
        uow.noticias.agregar(Noticia.nueva("Hola", "r", "<p>x</p>", autor, seccion))
    with fabrica_uow() as uow:
        assert uow.noticias.por_estado(EstadoNoticia.BORRADOR) == []


def test_una_falla_a_mitad_revierte_todo(fabrica_uow: FabricaUow) -> None:
    autor, seccion = _usuario(fabrica_uow), _seccion(fabrica_uow)
    with pytest.raises(RuntimeError):
        with fabrica_uow() as uow:
            uow.noticias.agregar(Noticia.nueva("Una", "r", "<p>x</p>", autor, seccion))
            uow.noticias.agregar(Noticia.nueva("Dos", "r", "<p>x</p>", autor, seccion))
            raise RuntimeError("falla")
    with fabrica_uow() as uow:
        assert uow.noticias.de_autor(autor) == []


def test_slug_repetido_es_conflicto(fabrica_uow: FabricaUow) -> None:
    autor, seccion = _usuario(fabrica_uow), _seccion(fabrica_uow)
    _noticia(fabrica_uow, autor, seccion, "Mismo título")
    with pytest.raises(ConflictoDeDatos):
        _noticia(fabrica_uow, autor, seccion, "Mismo título")


def test_existe_slug_y_por_slug(fabrica_uow: FabricaUow) -> None:
    autor, seccion = _usuario(fabrica_uow), _seccion(fabrica_uow)
    _noticia(fabrica_uow, autor, seccion, "Noticia fechada", publicada=datetime(2026, 12, 31, 23, 59))
    _noticia(fabrica_uow, autor, seccion, "Otra", publicada=datetime(2027, 1, 1))
    with fabrica_uow() as uow:
        from tinta.dominio.valores import Slug
        assert uow.noticias.existe_slug(Slug("noticia-fechada"))
        assert not uow.noticias.existe_slug(Slug("no-existe"))
        assert uow.noticias.por_slug(2026, 12, "noticia-fechada") is not None
        assert uow.noticias.por_slug(2026, 11, "noticia-fechada") is None
        assert uow.noticias.por_slug(2027, 1, "noticia-fechada") is None
        assert uow.noticias.por_slug(2027, 1, "otra") is not None
        assert uow.noticias.por_slug(2026, 13, "otra") is None   # mes inválido: no falla


def test_publicadas_filtra_ordena_y_pagina(fabrica_uow: FabricaUow) -> None:
    autor, local, cultura = _usuario(fabrica_uow), _seccion(fabrica_uow, "Local"), _seccion(fabrica_uow, "Cultura")
    _noticia(fabrica_uow, autor, local, "Borrador")                                        # no
    _noticia(fabrica_uow, autor, local, "Vieja", publicada=AHORA - timedelta(days=3))
    _noticia(fabrica_uow, autor, cultura, "Media", publicada=AHORA - timedelta(days=2))
    _noticia(fabrica_uow, autor, local, "Nueva", publicada=AHORA - timedelta(days=1))
    _noticia(fabrica_uow, autor, local, "Futura", publicada=AHORA + timedelta(days=1))      # aún no
    with fabrica_uow() as uow:
        titulos = [n.titulo for n in uow.noticias.publicadas(AHORA)]
        assert titulos == ["Nueva", "Media", "Vieja"]
        assert [n.titulo for n in uow.noticias.publicadas(AHORA, pagina=2, por_pagina=2)] == ["Vieja"]
        assert [n.titulo for n in uow.noticias.publicadas(AHORA, seccion_id=cultura)] == ["Media"]
        assert uow.noticias.contar_publicadas(AHORA) == 3
        assert uow.noticias.contar_publicadas(AHORA, seccion_id=local) == 2
        # Cuando llega la fecha, la futura aparece sola (sin cron).
        assert uow.noticias.contar_publicadas(AHORA + timedelta(days=2)) == 4


def test_programada_se_vuelve_visible_sola(fabrica_uow: FabricaUow) -> None:
    autor, seccion = _usuario(fabrica_uow), _seccion(fabrica_uow)
    nid = _noticia(fabrica_uow, autor, seccion, "Programada")
    with fabrica_uow() as uow:
        n = uow.noticias.obtener(nid)
        n.enviar_a_revision()  # type: ignore[union-attr]
        n.programar(AHORA + timedelta(hours=2), AHORA)  # type: ignore[union-attr]
        uow.confirmar()
    with fabrica_uow() as uow:
        assert uow.noticias.publicadas(AHORA) == []
        assert [n.titulo for n in uow.noticias.publicadas(AHORA + timedelta(hours=3))] == ["Programada"]


def test_destacadas(fabrica_uow: FabricaUow) -> None:
    autor, seccion = _usuario(fabrica_uow), _seccion(fabrica_uow)
    _noticia(fabrica_uow, autor, seccion, "Normal", publicada=AHORA - timedelta(days=1))
    _noticia(fabrica_uow, autor, seccion, "Estrella", publicada=AHORA - timedelta(days=2), destacada=True)
    _noticia(fabrica_uow, autor, seccion, "Otra estrella", publicada=AHORA - timedelta(days=3), destacada=True)
    with fabrica_uow() as uow:
        assert [n.titulo for n in uow.noticias.destacadas(AHORA)] == ["Estrella", "Otra estrella"]
        assert [n.titulo for n in uow.noticias.destacadas(AHORA, limite=1)] == ["Estrella"]


def test_buscar_en_titulo_y_resumen_sin_comodines(fabrica_uow: FabricaUow) -> None:
    autor, seccion = _usuario(fabrica_uow), _seccion(fabrica_uow)
    _noticia(fabrica_uow, autor, seccion, "Festival del Lago Titicaca", publicada=AHORA - timedelta(days=1))
    _noticia(fabrica_uow, autor, seccion, "Descuento del 50% en ferias", publicada=AHORA - timedelta(days=2))
    _noticia(fabrica_uow, autor, seccion, "Borrador del lago")  # no visible
    with fabrica_uow() as uow:
        assert [n.titulo for n in uow.noticias.buscar("LAGO", AHORA)] == ["Festival del Lago Titicaca"]
        assert [n.titulo for n in uow.noticias.buscar("resumen de prueba", AHORA)] != []
        assert [n.titulo for n in uow.noticias.buscar("50%", AHORA)] == ["Descuento del 50% en ferias"]
        assert uow.noticias.buscar("%", AHORA)[0].titulo == "Descuento del 50% en ferias"
        assert [n.titulo for n in uow.noticias.buscar("_ago", AHORA)] == []   # "_" no es comodín


def test_por_estado_y_de_autor(fabrica_uow: FabricaUow) -> None:
    uno, dos = _usuario(fabrica_uow, "uno@tinta.pe"), _usuario(fabrica_uow, "dos@tinta.pe")
    seccion = _seccion(fabrica_uow)
    a = _noticia(fabrica_uow, uno, seccion, "A")
    _noticia(fabrica_uow, dos, seccion, "B", publicada=AHORA - timedelta(days=1))
    with fabrica_uow() as uow:
        assert [n.id for n in uow.noticias.de_autor(uno)] == [a]
        assert [n.titulo for n in uow.noticias.por_estado(EstadoNoticia.PUBLICADA)] == ["B"]
        assert [n.titulo for n in uow.noticias.por_estado(EstadoNoticia.BORRADOR)] == ["A"]


def test_la_misma_fila_da_la_misma_entidad(fabrica_uow: FabricaUow) -> None:
    nid = _noticia(fabrica_uow, _usuario(fabrica_uow), _seccion(fabrica_uow))
    with fabrica_uow() as uow:
        assert uow.noticias.obtener(nid) is uow.noticias.obtener(nid)


# ---- comentarios ----------------------------------------------------------------------------
def _comentario(fabrica: FabricaUow, nid: int, uid: int, texto: str, minutos: int,
                aprobado: bool = False) -> int:
    c = Comentario(nid, uid, texto, AHORA + timedelta(minutes=minutos), aprobado=aprobado)
    with fabrica() as uow:
        uow.comentarios.agregar(c)
        uow.confirmar()
    assert c.id is not None
    return c.id


def test_comentarios_aprobados_y_pendientes(fabrica_uow: FabricaUow) -> None:
    uid = _usuario(fabrica_uow)
    nid = _noticia(fabrica_uow, uid, _seccion(fabrica_uow), publicada=AHORA - timedelta(days=1))
    _comentario(fabrica_uow, nid, uid, "segundo", 2, aprobado=True)
    _comentario(fabrica_uow, nid, uid, "primero", 1, aprobado=True)
    pendiente = _comentario(fabrica_uow, nid, uid, "pendiente", 3)
    with fabrica_uow() as uow:
        assert [c.texto for c in uow.comentarios.de_noticia(nid)] == ["primero", "segundo"]
        assert len(uow.comentarios.de_noticia(nid, solo_aprobados=False)) == 3
        assert [c.id for c in uow.comentarios.pendientes()] == [pendiente]


def test_aprobar_y_eliminar_comentario(fabrica_uow: FabricaUow) -> None:
    uid = _usuario(fabrica_uow)
    nid = _noticia(fabrica_uow, uid, _seccion(fabrica_uow), publicada=AHORA - timedelta(days=1))
    a_aprobar = _comentario(fabrica_uow, nid, uid, "bueno", 1)
    a_borrar = _comentario(fabrica_uow, nid, uid, "malo", 2)
    with fabrica_uow() as uow:
        uow.comentarios.obtener(a_aprobar).aprobar()  # type: ignore[union-attr]
        uow.comentarios.eliminar(uow.comentarios.obtener(a_borrar))  # type: ignore[arg-type]
        uow.confirmar()
    with fabrica_uow() as uow:
        assert uow.comentarios.obtener(a_aprobar).aprobado  # type: ignore[union-attr]
        assert uow.comentarios.obtener(a_borrar) is None
        assert uow.comentarios.pendientes() == []
