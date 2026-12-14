"""Entrega controlada de imágenes generadas por AlmacenLocal."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from flask import Blueprint, abort, g, send_from_directory

bp = Blueprint("media", __name__, url_prefix="/media")


@bp.get("/<nombre>/<int:ancho>.<extension>")
def imagen(nombre: str, ancho: int, extension: str) -> Any:
    if ancho not in {480, 960, 1600} or extension not in {"webp", "jpg"}:
        abort(404)
    rutas = g.contenedor.almacen.archivos_de(nombre)
    esperado = f"{nombre}-{ancho}.{extension}"
    if not any(r.name == esperado for r in rutas):
        abort(404)
    directorio = getattr(g.contenedor.almacen, "_directorio", None)
    if not isinstance(directorio, Path):
        abort(404)
    return send_from_directory(directorio, esperado)
