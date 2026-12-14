"""Autenticación y registro público."""
from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for

from ..dominio.errores import ErrorDominio

bp = Blueprint("auth", __name__, url_prefix="/auth")


def _siguiente_seguro(valor: str | None) -> str:
    if not valor:
        return url_for("publico.portada")
    parsed = urlparse(valor)
    return valor if not parsed.netloc and valor.startswith("/") else url_for("publico.portada")


@bp.route("/login", methods=["GET", "POST"])
def login() -> Any:
    if request.method == "POST":
        try:
            usuario = g.contenedor.usuarios.autenticar(request.form.get("correo", ""), request.form.get("clave", ""))
        except ErrorDominio:
            flash("Correo o clave incorrectos.", "error")
        else:
            session.clear()
            session["usuario_id"] = usuario.id
            session["csrf_token"] = __import__("secrets").token_urlsafe(32)
            return redirect(_siguiente_seguro(request.args.get("siguiente")))
    return render_template("auth/login.html")


@bp.route("/registro", methods=["GET", "POST"])
def registro() -> Any:
    if request.method == "POST":
        try:
            g.contenedor.usuarios.registrar_lector(request.form.get("nombre", ""), request.form.get("correo", ""), request.form.get("clave", ""))
        except ErrorDominio as error:
            flash(str(error), "error")
        else:
            flash("Registro recibido. Un administrador debe aprobar tu cuenta antes del primer acceso.", "success")
            return redirect(url_for("auth.login"))
    return render_template("auth/registro.html")


@bp.post("/logout")
def logout() -> Any:
    session.clear()
    flash("Sesión cerrada.", "success")
    return redirect(url_for("publico.portada"))
