from collections.abc import Callable
from datetime import datetime, timezone

from ..puertos.unidad_trabajo import IUnidadDeTrabajo

FabricaUnidadTrabajo = Callable[[], IUnidadDeTrabajo]
Reloj = Callable[[], datetime]


def ahora_utc() -> datetime:
    """Hora actual en UTC sin zona (el proyecto guarda siempre UTC)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
