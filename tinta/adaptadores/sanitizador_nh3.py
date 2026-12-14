"""Sanitizador de HTML con nh3 (Adapter + Strategy).

Lista blanca: solo se permiten las etiquetas y atributos que produce el editor Quill.
Se limpia al GUARDAR, nunca al mostrar; las plantillas reciben HTML ya limpio.
Se usa nh3 y no bleach: el autor de bleach lo dio por obsoleto en 2023.
"""

from __future__ import annotations

import nh3

from ..puertos.sanitizador import ISanitizadorHTML

ETIQUETAS_PERMITIDAS = frozenset({
    "p", "br", "strong", "b", "em", "i", "u", "s", "h2", "h3", "h4",
    "ul", "ol", "li", "blockquote", "pre", "code", "a", "img", "figure", "figcaption",
})

ATRIBUTOS_PERMITIDOS = {
    "a": frozenset({"href", "title", "target"}),   # "rel" lo agrega nh3 solo (link_rel)
    "img": frozenset({"src", "alt", "title", "width", "height", "loading"}),
}

#: Clases que usa Quill para alinear y sangrar. Cualquier otra clase se elimina.
_CLASES_QUILL = frozenset(
    {"ql-align-center", "ql-align-right", "ql-align-justify"}
    | {f"ql-indent-{n}" for n in range(1, 9)}
)
CLASES_PERMITIDAS = {t: _CLASES_QUILL for t in ("p", "li", "h2", "h3", "h4", "blockquote")}

#: Sin "javascript:" ni "data:". Los enlaces relativos (/static/...) siguen permitidos.
ESQUEMAS_PERMITIDOS = frozenset({"http", "https", "mailto"})


class SanitizadorNh3(ISanitizadorHTML):
    def limpiar(self, html: str) -> str:
        return nh3.clean(
            html,
            tags=set(ETIQUETAS_PERMITIDAS),
            attributes={etiqueta: set(attrs) for etiqueta, attrs in ATRIBUTOS_PERMITIDOS.items()},
            allowed_classes={etiqueta: set(c) for etiqueta, c in CLASES_PERMITIDAS.items()},
            url_schemes=set(ESQUEMAS_PERMITIDOS),
            link_rel="noopener noreferrer",
            strip_comments=True,
        )
