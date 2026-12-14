"""Fábrica de aplicación Flask para Tinta."""

from __future__ import annotations

import hmac
import secrets
import time
from collections import defaultdict, deque
from functools import wraps
from typing import Any, Callable, TypeVar, cast

from flask import Flask, abort, g, redirect, request, session, url_for

from .config import ConfigBase, ConfigPruebas, obtener_config
from .contenedor import Contenedor, crear_contenedor_sqlalchemy
from .dominio.entidades import Seccion, Usuario
from .dominio.errores import ErrorDominio
from .dominio.valores import Rol

__version__ = "1.0.0"
F = TypeVar("F", bound=Callable[..., Any])


def _cargar_usuario(contenedor: Contenedor) -> Usuario | None:
    usuario_id = session.get("usuario_id")
    if not isinstance(usuario_id, int):
        return None
    with contenedor.uow() as uow:
        return uow.usuarios.obtener(usuario_id)


def _sembrar_secciones(contenedor: Contenedor) -> None:
    nombres = ("Local", "Región", "Cultura", "Educación", "Deportes", "Opinión")
    with contenedor.uow() as uow:
        if uow.secciones.todas():
            return
        for orden, nombre in enumerate(nombres):
            uow.secciones.agregar(Seccion(nombre, orden=orden))
        uow.confirmar()


def create_app(config: ConfigBase | None = None, *, crear_tablas: bool | None = None) -> Flask:
    """Construye la aplicación web sin acoplar las rutas a SQLAlchemy."""
    configuracion = config or obtener_config()
    app = Flask(__name__, template_folder="web/templates", static_folder="web/static")
    app.config.update(configuracion.como_diccionario())
    app.config["SECRET_KEY"] = configuracion.SECRET_KEY
    if crear_tablas is None:
        crear_tablas = isinstance(configuracion, ConfigPruebas) or configuracion.entorno == "desarrollo"
    contenedor = crear_contenedor_sqlalchemy(configuracion, crear_tablas=crear_tablas)
    app.extensions["tinta_contenedor"] = contenedor
    app.extensions["tinta_login_intentos"] = defaultdict(deque)
    if crear_tablas:
        _sembrar_secciones(contenedor)

    @app.before_request
    def cargar_contexto() -> None:
        g.contenedor = contenedor
        g.usuario = _cargar_usuario(contenedor)
        if (request.endpoint == "auth.login" and request.method == "POST"
                and configuracion.RATELIMIT_ENABLED):
            ahora = time.monotonic()
            clave = request.remote_addr or "desconocido"
            intentos = app.extensions["tinta_login_intentos"][clave]
            while intentos and ahora - intentos[0] >= configuracion.RATELIMIT_VENTANA_SEGUNDOS:
                intentos.popleft()
            if len(intentos) >= configuracion.RATELIMIT_MAX_INTENTOS:
                abort(429, description="Demasiados intentos. Espera un minuto e inténtalo de nuevo.")
            intentos.append(ahora)
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            esperado = session.get("csrf_token")
            recibido = request.form.get("csrf_token", "")
            if not esperado or not hmac.compare_digest(str(esperado), recibido):
                abort(400, description="Token CSRF inválido")

    @app.after_request
    def cabeceras_seguras(respuesta):  # type: ignore[no-untyped-def]
        respuesta.headers.setdefault("X-Content-Type-Options", "nosniff")
        respuesta.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        respuesta.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        respuesta.headers.setdefault("Content-Security-Policy", "default-src 'self'; script-src 'self'; img-src 'self' data: https:; frame-src https://www.youtube-nocookie.com https://www.tiktok.com https://www.facebook.com; style-src 'self'; base-uri 'self'; form-action 'self'; frame-ancestors 'self'")
        if configuracion.HSTS_ENABLED:
            respuesta.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return respuesta

    @app.context_processor
    def contexto_plantillas() -> dict[str, Any]:
        token = session.setdefault("csrf_token", secrets.token_urlsafe(32))
        return {
            "current_user": g.get("usuario"),
            "csrf_token": token,
            "blog_name": "Tinta",
            "blog_tagline": "Escribe, comparte, inspira",
        }

    @app.errorhandler(ErrorDominio)
    def error_dominio(error: ErrorDominio) -> Any:
        from flask import flash
        flash(str(error), "error")
        return redirect(request.referrer or url_for("publico.portada"))

    from .web.auth import bp as auth_bp
    from .web.media import bp as media_bp
    from .web.panel import bp as panel_bp
    from .web.publico import bp as publico_bp
    app.register_blueprint(publico_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(media_bp)
    app.register_blueprint(panel_bp)

    @app.cli.command("crear-admin")
    def crear_admin() -> None:
        """Crea el primer administrador mediante preguntas interactivas seguras."""
        import click

        nombre = click.prompt("Nombre del administrador")
        correo = click.prompt("Correo del administrador")
        clave = click.prompt("Clave", hide_input=True, confirmation_prompt=True)
        try:
            usuario = contenedor.usuarios.crear_administrador_inicial(nombre, correo, clave)
        except ErrorDominio as error:
            raise click.ClickException(str(error)) from error
        click.echo(f"Administrador creado: {usuario.correo}")

    return app


def requiere_login(view: F) -> F:
    @wraps(view)
    def envuelta(*args: Any, **kwargs: Any) -> Any:
        if g.get("usuario") is None:
            return redirect(url_for("auth.login", siguiente=request.path))
        return view(*args, **kwargs)
    return cast(F, envuelta)


def requiere_rol(*roles: Rol) -> Callable[[F], F]:
    def decorador(view: F) -> F:
        @wraps(view)
        def envuelta(*args: Any, **kwargs: Any) -> Any:
            usuario = g.get("usuario")
            if usuario is None:
                return redirect(url_for("auth.login", siguiente=request.path))
            if usuario.rol not in roles:
                abort(403)
            return view(*args, **kwargs)
        return cast(F, envuelta)
    return decorador
