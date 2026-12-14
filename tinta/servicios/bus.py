"""Bus de eventos (patrón Observer). Quien publica no conoce a quien escucha."""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Callable, Iterable

from ..dominio.eventos import EventoDominio

Manejador = Callable[[EventoDominio], None]
_log = logging.getLogger(__name__)


class BusEventos:
    def __init__(self) -> None:
        self._manejadores: dict[type[EventoDominio], list[Manejador]] = defaultdict(list)

    def suscribir(self, tipo: type[EventoDominio], manejador: Manejador) -> None:
        self._manejadores[tipo].append(manejador)

    def publicar_eventos(self, eventos: Iterable[EventoDominio]) -> None:
        """Entrega cada evento a sus suscriptores. Un suscriptor que falla no frena a los demás."""
        for evento in eventos:
            for tipo, manejadores in self._manejadores.items():
                if isinstance(evento, tipo):
                    for manejador in manejadores:
                        try:
                            manejador(evento)
                        except Exception:  # noqa: BLE001 - el aviso no debe romper el caso de uso
                            _log.exception("Falló el manejador de %s", type(evento).__name__)
