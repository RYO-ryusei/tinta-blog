"""Verifica la regla de dependencia del PDF leyendo los imports de cada capa."""

import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2] / "tinta"

PROHIBIDO_EXTERNO = {"flask", "sqlalchemy", "flask_sqlalchemy", "flask_wtf", "flask_limiter",
                     "nh3", "PIL", "werkzeug", "alembic", "pymysql"}

# capa -> capas internas que NO puede importar
REGLAS = {
    "dominio": {"puertos", "servicios", "adaptadores"},
    "puertos": {"servicios", "adaptadores"},
    "servicios": {"adaptadores"},
}


def _imports(archivo: Path) -> list[tuple[str, int]]:
    """Devuelve (módulo, nivel) de cada import. nivel>0 es import relativo."""
    encontrados: list[tuple[str, int]] = []
    for nodo in ast.walk(ast.parse(archivo.read_text(encoding="utf-8"))):
        if isinstance(nodo, ast.Import):
            encontrados += [(a.name, 0) for a in nodo.names]
        elif isinstance(nodo, ast.ImportFrom):
            encontrados.append((nodo.module or "", nodo.level))
    return encontrados


def _primer_segmento_interno(modulo: str, nivel: int, capa: str) -> str:
    """Capa interna a la que apunta un import relativo (..puertos.x -> puertos)."""
    if nivel == 0:
        return modulo.split(".")[1] if modulo.startswith("tinta.") else ""
    if nivel == 1:
        return capa if modulo else ""
    return modulo.split(".")[0] if modulo else ""


def test_ninguna_capa_importa_hacia_afuera() -> None:
    errores = []
    for capa, prohibidas in REGLAS.items():
        for archivo in (RAIZ / capa).rglob("*.py"):
            for modulo, nivel in _imports(archivo):
                destino = _primer_segmento_interno(modulo, nivel, capa)
                if destino in prohibidas:
                    errores.append(f"{archivo.relative_to(RAIZ)} importa {destino}")
    assert errores == []


def test_nucleo_no_usa_librerias_de_infraestructura() -> None:
    errores = []
    for capa in ("dominio", "puertos", "servicios"):
        for archivo in (RAIZ / capa).rglob("*.py"):
            for modulo, nivel in _imports(archivo):
                if nivel == 0 and modulo.split(".")[0] in PROHIBIDO_EXTERNO:
                    errores.append(f"{archivo.relative_to(RAIZ)} importa {modulo}")
    assert errores == []


def test_el_dominio_no_conoce_las_tablas_ni_los_mapeadores() -> None:
    """Los modelos ORM viven en adaptadores/orm; ninguna capa interna los importa."""
    errores = []
    for capa in ("dominio", "puertos", "servicios"):
        for archivo in (RAIZ / capa).rglob("*.py"):
            for modulo, _nivel in _imports(archivo):
                if "orm" in modulo.split("."):
                    errores.append(f"{archivo.relative_to(RAIZ)} importa {modulo}")
    assert errores == []


def test_los_adaptadores_en_memoria_no_dependen_de_sqlalchemy() -> None:
    for archivo in (RAIZ / "adaptadores" / "memoria").rglob("*.py"):
        for modulo, nivel in _imports(archivo):
            assert not (nivel == 0 and modulo.split(".")[0] in {"sqlalchemy", "nh3", "PIL"})
