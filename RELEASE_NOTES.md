# Tinta v1.0

## Cambios incluidos

- Panel de administración de usuarios: creación de cuentas editoriales, aprobación, rechazo, suspensión y cambio de rol.

- Panel de administración de secciones.

- Rate limiting en memoria para `/auth/login`: cinco intentos por minuto por IP en entornos no configurados como pruebas.

- CSP endurecida: sin `unsafe-inline`, con `script-src 'self'`, `form-action`, `base-uri` y `frame-ancestors`.

- HSTS habilitado en `ConfigProduccion`.

- Editor visual local para formato básico e inserción de imágenes mediante URL HTTPS.

- Dependencias de ejecución fijadas a versiones concretas.

- Pruebas web para CSP, HSTS y rate limiting.

- Paquete limpiado de cachés, `.pyc`, bases de datos y cargas de prueba.

- Comando seguro `crear-admin` para inicializar el primer administrador sin credenciales
  predeterminadas; se bloquea si ya existe cualquier cuenta.

## Validación

- Suite pytest: todas las pruebas pasan.

- `mypy --strict tinta`: sin errores.ya

- `compileall`: correcto.

- `python -m flask --app 'tinta:create_app()' crear-admin`: disponible para el primer arranque.

## Pendiente antes de producción

- Ejecutar `pip-audit`.

- Probar `alembic upgrade head` y los flujos contra MariaDB real.

- Probar Passenger/Plesk con HTTPS y permisos de `instance/` y `static/uploads/`.

- Configurar copias de seguridad y variables `SECRET_KEY`, `DATABASE_URL` y `TINTA_ENTORNO=produccion`.

- El rate limiting en memoria es por proceso; con varios procesos Passenger se recomienda un almacenamiento compartido.
