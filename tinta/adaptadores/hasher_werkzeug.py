from werkzeug.security import check_password_hash, generate_password_hash

from ..puertos.hasher import IHasherClaves


class HasherWerkzeug(IHasherClaves):
    """Adapter: envuelve werkzeug.security detrás del puerto IHasherClaves."""

    def hashear(self, clave: str) -> str:
        return generate_password_hash(clave)

    def verificar(self, hash_guardado: str, clave: str) -> bool:
        return check_password_hash(hash_guardado, clave)
