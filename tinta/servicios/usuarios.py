"""ServicioUsuarios: acceso, cuentas y roles. Solo invitados escriben; lectores con cuenta aprobada."""

from __future__ import annotations

from collections.abc import Callable

from ..dominio.entidades import Usuario
from ..dominio.errores import (
    ConflictoDeDatos,
    CredencialesInvalidas,
    NoEncontrado,
    PermisoDenegado,
    ValorInvalido,
)
from ..dominio.valores import Accion, Correo, EstadoCuenta, Rol
from ..puertos.hasher import IHasherClaves
from ..puertos.unidad_trabajo import IUnidadDeTrabajo
from .politicas import PoliticaPermisos
from .tipos import FabricaUnidadTrabajo


class ServicioUsuarios:
    def __init__(self, uow: FabricaUnidadTrabajo, politica: PoliticaPermisos,
                 hasher: IHasherClaves) -> None:
        self._uow = uow
        self._politica = politica
        self._hasher = hasher
        # Hash de relleno para gastar el mismo tiempo cuando el correo no existe.
        self._hash_falso = hasher.hashear("clave-de-relleno-no-valida")

    def registrar_lector(self, nombre: str, correo: str, clave: str) -> Usuario:
        """Registro público: crea un lector PENDIENTE; un administrador debe aprobarlo."""
        usuario = Usuario.nuevo(nombre, correo, clave, self._hasher.hashear,
                                rol=Rol.LECTOR, estado=EstadoCuenta.PENDIENTE)
        return self._guardar_nuevo(usuario)

    def crear_usuario(self, admin: Usuario, nombre: str, correo: str, clave_inicial: str,
                      rol: Rol) -> Usuario:
        """Invitación: el administrador crea la cuenta de un autor o editor ya aprobada."""
        self._politica.verificar(admin, Accion.GESTIONAR_USUARIOS)
        usuario = Usuario.nuevo(nombre, correo, clave_inicial, self._hasher.hashear,
                                rol=rol, estado=EstadoCuenta.APROBADA)
        return self._guardar_nuevo(usuario)

    def crear_administrador_inicial(self, nombre: str, correo: str, clave: str) -> Usuario:
        """Crea el primer administrador y bloquea el alta cuando ya existe cualquier usuario."""
        usuario = Usuario.nuevo(nombre, correo, clave, self._hasher.hashear,
                                rol=Rol.ADMINISTRADOR, estado=EstadoCuenta.APROBADA)
        with self._uow() as uow:
            if uow.usuarios.listar():
                raise ConflictoDeDatos("Ya existe al menos una cuenta; usa el panel de administración")
            uow.usuarios.agregar(usuario)
            uow.confirmar()
        return usuario

    def _guardar_nuevo(self, usuario: Usuario) -> Usuario:
        with self._uow() as uow:
            if uow.usuarios.por_correo(str(usuario.correo)) is not None:
                raise ConflictoDeDatos("Ya existe una cuenta con ese correo")
            uow.usuarios.agregar(usuario)
            uow.confirmar()
        return usuario

    def autenticar(self, correo: str, clave: str) -> Usuario:
        """Error genérico para no revelar si el correo existe o si la cuenta está bloqueada."""
        try:
            direccion = str(Correo(correo))
        except ValorInvalido:
            self._hasher.verificar(self._hash_falso, clave)
            raise CredencialesInvalidas("Correo o clave incorrectos") from None
        with self._uow() as uow:
            usuario = uow.usuarios.por_correo(direccion)
        hash_guardado = usuario.hash_clave if usuario else self._hash_falso
        clave_ok = self._hasher.verificar(hash_guardado, clave)
        if usuario is None or not clave_ok or not usuario.activo:
            raise CredencialesInvalidas("Correo o clave incorrectos")
        return usuario

    def cambiar_clave(self, usuario_id: int, clave_actual: str, clave_nueva: str) -> None:
        with self._uow() as uow:
            usuario = self._obtener(uow, usuario_id)
            if not self._hasher.verificar(usuario.hash_clave, clave_actual):
                raise CredencialesInvalidas("La clave actual es incorrecta")
            usuario.cambiar_clave(clave_nueva, self._hasher.hashear)
            uow.confirmar()

    # ---- administración -------------------------------------------------------------
    def aprobar_cuenta(self, admin: Usuario, usuario_id: int) -> Usuario:
        return self._cambiar_cuenta(admin, usuario_id, Usuario.aprobar)

    def rechazar_cuenta(self, admin: Usuario, usuario_id: int) -> Usuario:
        return self._cambiar_cuenta(admin, usuario_id, Usuario.rechazar)

    def suspender_cuenta(self, admin: Usuario, usuario_id: int) -> Usuario:
        if admin.id == usuario_id:
            raise PermisoDenegado("No puedes suspender tu propia cuenta")
        return self._cambiar_cuenta(admin, usuario_id, Usuario.suspender)

    def cambiar_rol(self, admin: Usuario, usuario_id: int, rol: Rol) -> Usuario:
        if admin.id == usuario_id:
            raise PermisoDenegado("No puedes cambiar tu propio rol")
        self._politica.verificar(admin, Accion.GESTIONAR_USUARIOS)
        with self._uow() as uow:
            usuario = self._obtener(uow, usuario_id)
            usuario.asignar_rol(rol)
            uow.confirmar()
        return usuario

    def listar(self, admin: Usuario, estado: EstadoCuenta | None = None) -> list[Usuario]:
        self._politica.verificar(admin, Accion.GESTIONAR_USUARIOS)
        with self._uow() as uow:
            return uow.usuarios.listar(estado)

    def _cambiar_cuenta(self, admin: Usuario, usuario_id: int,
                        operacion: Callable[[Usuario], None]) -> Usuario:
        self._politica.verificar(admin, Accion.GESTIONAR_USUARIOS)
        with self._uow() as uow:
            usuario = self._obtener(uow, usuario_id)
            operacion(usuario)
            uow.confirmar()
        return usuario

    @staticmethod
    def _obtener(uow: IUnidadDeTrabajo, usuario_id: int) -> Usuario:
        usuario = uow.usuarios.obtener(usuario_id)
        if usuario is None:
            raise NoEncontrado("El usuario no existe")
        return usuario
