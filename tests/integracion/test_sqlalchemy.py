"""Pruebas propias de la implementación SQLAlchemy (lo que el contrato no cubre)."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import pytest

pytest.importorskip("sqlalchemy")
pytest.importorskip("nh3")

from sqlalchemy import inspect, select, text  # noqa: E402

from tinta.adaptadores.orm.modelos import EtiquetaORM, NoticiaORM  # noqa: E402
from tinta.adaptadores.orm.sesion import (  # noqa: E402
    crear_fabrica_sesiones,
    crear_motor,
    crear_tablas,
)
from tinta.adaptadores.unidad_trabajo_sqla import UnidadTrabajoSQLA  # noqa: E402
from tinta.config import ConfigPruebas  # noqa: E402
from tinta.contenedor import Contenedor, crear_contenedor_sqlalchemy  # noqa: E402
from tinta.dominio.entidades import Noticia, Seccion, Usuario  # noqa: E402
from tinta.dominio.errores import ConflictoDeDatos, NoEncontrado  # noqa: E402
from tinta.dominio.eventos import NoticiaPublicada  # noqa: E402
from tinta.dominio.valores import EstadoCuenta, EstadoNoticia, Etiqueta, Rol  # noqa: E402

TIKTOK = "https://www.tiktok.com/@puno.noticias/video/7412345678901234567"


class Reloj:
    def __init__(self) -> None:
        self.actual = datetime(2026, 12, 14, 10, 0, 0)

    def __call__(self) -> datetime:
        return self.actual


@pytest.fixture
def reloj() -> Reloj:
    return Reloj()


@pytest.fixture
def app(reloj: Reloj, tmp_path: Path) -> Contenedor:
    config = ConfigPruebas({"DIRECTORIO_SUBIDAS": str(tmp_path)})
    return crear_contenedor_sqlalchemy(config, reloj=reloj, crear_tablas=True)


def _cuenta(app: Contenedor, nombre: str, correo: str, rol: Rol) -> Usuario:
    usuario = Usuario.nuevo(nombre, correo, "clave-de-prueba-1", lambda c: "hash:" + c,
                            rol=rol, estado=EstadoCuenta.APROBADA)
    with app.uow() as uow:
        uow.usuarios.agregar(usuario)
        uow.confirmar()
    return usuario


# ---- recorrido completo con la base real ----------------------------------------------------
def test_recorrido_editorial_completo(app: Contenedor, reloj: Reloj) -> None:
    publicadas: list[object] = []
    app.bus.suscribir(NoticiaPublicada, publicadas.append)

    admin = _cuenta(app, "Ada Admin", "admin@tinta.pe", Rol.ADMINISTRADOR)
    editor = _cuenta(app, "Edgar Editor", "editor@tinta.pe", Rol.EDITOR)
    seccion = Seccion("Cultura")
    with app.uow() as uow:
        uow.secciones.agregar(seccion)
        uow.confirmar()
    autor = app.usuarios.crear_usuario(admin, "Aura Autora", "aura@tinta.pe",
                                       "clave-de-prueba-1", Rol.AUTOR)

    borrador = app.noticias.crear_borrador(
        autor, "Fiesta de la Candelaria", "Resumen",
        '<p onclick="robar()">Hola</p><script>alert(1)</script><a href="javascript:alert(2)">x</a>',
        seccion.id, ["Fiesta", "Puno"],  # type: ignore[arg-type]
    )
    assert "script" not in borrador.cuerpo_html and "onclick" not in borrador.cuerpo_html
    assert "javascript" not in borrador.cuerpo_html

    app.noticias.enviar_a_revision(autor, borrador.id)  # type: ignore[arg-type]
    publicada = app.noticias.publicar(editor, borrador.id, url_video=TIKTOK)  # type: ignore[arg-type]
    assert publicada.estado is EstadoNoticia.PUBLICADA
    assert len(publicadas) == 1                      # el evento salió después de confirmar

    vista = app.noticias.ver_publica(2026, 12, "fiesta-de-la-candelaria")
    assert vista.video is not None and vista.video.plataforma == "tiktok"
    assert {e.nombre for e in vista.etiquetas} == {"fiesta", "puno"}
    assert [n.titulo for n in app.noticias.portada()] == ["Fiesta de la Candelaria"]
    assert [n.titulo for n in app.noticias.buscar("candelaria")] == ["Fiesta de la Candelaria"]

    comentario = app.comentarios.comentar(autor, borrador.id, "Buenísima nota")  # type: ignore[arg-type]
    assert app.comentarios.de_noticia(borrador.id) == []   # type: ignore[arg-type]
    app.comentarios.aprobar(editor, comentario.id)          # type: ignore[arg-type]
    assert [c.texto for c in app.comentarios.de_noticia(borrador.id)] == ["Buenísima nota"]  # type: ignore[arg-type]

    # Una noticia no publicada no se puede ver desde la web pública.
    otra = app.noticias.crear_borrador(autor, "Sin publicar", "r", "<p>x</p>", seccion.id)  # type: ignore[arg-type]
    with pytest.raises(NoEncontrado):
        app.noticias.ver_publica(2026, 12, str(otra.slug))


def test_la_autenticacion_funciona_con_la_base_real(app: Contenedor) -> None:
    admin = _cuenta(app, "Ada Admin", "admin@tinta.pe", Rol.ADMINISTRADOR)
    app.usuarios.crear_usuario(admin, "Aura Autora", "aura@tinta.pe", "clave-segura-123", Rol.AUTOR)
    # el hasher real es Werkzeug: la clave no se guarda en claro
    with app.uow() as uow:
        guardado = uow.usuarios.por_correo("aura@tinta.pe")
        assert guardado is not None and "clave-segura-123" not in guardado.hash_clave
    assert app.usuarios.autenticar("AURA@tinta.pe", "clave-segura-123").nombre == "Aura Autora"


# ---- detalles de SQLAlchemy -----------------------------------------------------------------
def test_las_etiquetas_se_reutilizan_y_salen_ordenadas() -> None:
    motor = crear_motor("sqlite://")
    crear_tablas(motor)
    sesiones = crear_fabrica_sesiones(motor)
    with UnidadTrabajoSQLA(sesiones) as uow:
        uow.usuarios.agregar(Usuario.nuevo("Aura Autora", "a@tinta.pe", "clave-de-prueba-1", str))
        uow.secciones.agregar(Seccion("Local"))
        uow.noticias.agregar(Noticia.nueva("Una", "r", "<p>x</p>", 1, 1,
                                           [Etiqueta("zeta"), Etiqueta("alfa")]))
        uow.noticias.agregar(Noticia.nueva("Dos", "r", "<p>x</p>", 1, 1, [Etiqueta("alfa")]))
        uow.confirmar()
    with UnidadTrabajoSQLA(sesiones) as uow:
        assert [e.nombre for e in uow.noticias.obtener(1).etiquetas] == ["alfa", "zeta"]  # type: ignore[union-attr]
    with sesiones() as sesion:
        assert sesion.scalars(select(EtiquetaORM.nombre).order_by(EtiquetaORM.nombre)).all() == [
            "alfa", "zeta"]                    # "alfa" existe una sola vez


def test_las_claves_foraneas_se_respetan_en_sqlite() -> None:
    motor = crear_motor("sqlite://")
    crear_tablas(motor)
    sesiones = crear_fabrica_sesiones(motor)
    with pytest.raises(ConflictoDeDatos):
        with UnidadTrabajoSQLA(sesiones) as uow:
            uow.noticias.agregar(Noticia.nueva("Huérfana", "r", "<p>x</p>", 99, 99))


def test_el_video_se_guarda_como_datos_no_como_html() -> None:
    motor = crear_motor("sqlite://")
    crear_tablas(motor)
    sesiones = crear_fabrica_sesiones(motor)
    from tinta.dominio.videos import FabricaVideo
    with UnidadTrabajoSQLA(sesiones) as uow:
        uow.usuarios.agregar(Usuario.nuevo("Aura Autora", "a@tinta.pe", "clave-de-prueba-1", str))
        uow.secciones.agregar(Seccion("Local"))
        n = Noticia.nueva("Con video", "r", "<p>x</p>", 1, 1)
        n.asignar_video(FabricaVideo().crear(TIKTOK))
        uow.noticias.agregar(n)
        uow.confirmar()
    with sesiones() as sesion:
        fila = sesion.get(NoticiaORM, 1)
        assert fila is not None
        assert (fila.video_plataforma, fila.video_id) == ("tiktok", "7412345678901234567")
        assert "iframe" not in (fila.cuerpo_html + (fila.video_url or ""))


def test_los_datos_sobreviven_entre_conexiones(tmp_path: Path) -> None:
    url = f"sqlite:///{(tmp_path / 'prueba.db').as_posix()}"
    motor = crear_motor(url)
    crear_tablas(motor)
    with UnidadTrabajoSQLA(crear_fabrica_sesiones(motor)) as uow:
        uow.secciones.agregar(Seccion("Región"))
        uow.confirmar()
    motor.dispose()
    otro = crear_motor(url)                       # como reiniciar la aplicación
    with UnidadTrabajoSQLA(crear_fabrica_sesiones(otro)) as uow:
        assert uow.secciones.por_slug("region") is not None
    otro.dispose()


def test_esquema_creado_tiene_las_tablas_esperadas() -> None:
    motor = crear_motor("sqlite://")
    crear_tablas(motor)
    assert set(inspect(motor).get_table_names()) == {
        "usuarios", "secciones", "etiquetas", "noticias", "noticia_etiqueta", "comentarios",
        "registro_acciones"}
    with motor.connect() as conexion:
        assert conexion.execute(text("PRAGMA foreign_keys")).scalar() == 1
