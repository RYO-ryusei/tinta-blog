# Tinta — Fase 5 (v1.0): seguridad y despliegue

Tinta (plataforma de blog en Flask) reconstruida con arquitectura en capas (hexagonal), siguiendo el documento
*Tinta: investigación de repositorios y diseño de arquitectura POO* del docente.

La **fase 1** (v0.1) fue el núcleo: dominio, puertos, servicios y repositorios en memoria.
La **fase 2** (v0.2) agrega la persistencia real sin tocar las reglas del negocio: modelos
SQLAlchemy, repositorios y unidad de trabajo SQLAlchemy, migraciones Alembic, limpieza de HTML
con nh3 y almacén de imágenes con Pillow. La fase 3 agregó la capa web Flask y la fase 4
incorpora publicación, multimedia y auditoría.

## Cómo correrlo
```bash
python -m venv venv
venv\Scripts\activate            # Windows  (Mac/Linux: source venv/bin/activate)
pip install -r requirements-dev.txt
python -m pytest                 # ~240 pruebas (las del núcleo no necesitan base de datos)
mypy --strict tinta         # tipado estático

# Crear la base de desarrollo (SQLite en instance/tinta.db) con Alembic:
alembic upgrade head
# Crear el primer administrador (solicita nombre, correo y clave sin mostrarla):
python -m flask --app 'tinta:create_app()' crear-admin
# Producción (MariaDB): define SECRET_KEY, DATABASE_URL y TINTA_ENTORNO=produccion, y corre lo mismo.
# Ejemplo de URL:  mysql+pymysql://usuario:clave@localhost/basededatos?charset=utf8mb4
```

El comando `crear-admin` solo funciona cuando todavía no existe ninguna cuenta. No hay
credenciales predeterminadas. Después de crear el administrador, entra en `/auth/login` y
aprueba desde **Panel editorial → Usuarios** las cuentas de lectores que se registren.

En Windows PowerShell, con `.venv` activado:

```powershell
python -m flask --app "tinta:create_app()" crear-admin
```

Para arrancar la web en desarrollo:

```bash
flask --app 'tinta:create_app()' run --debug
```

La Fase 3 incluye `create_app()`, sesión y autenticación, registro de lectores, portada,
búsqueda, lectura de noticias, comentarios, panel editorial, creación de borradores, envío a
revisión, publicación, programación y moderación. También añade token CSRF propio, cabeceras
HTTP básicas, CSP, plantillas responsive en español y los puntos de entrada `wsgi.py` y
`passenger_wsgi.py`.

La Fase 4 añade RSS (`/rss.xml`), sitemap (`/sitemap.xml`), metadatos Open Graph, páginas
fijas de Acerca de y Contacto, archivo mensual, carga segura de portadas con Pillow y entrega
de variantes WebP/JPEG. También incorpora `registro_acciones`, su migración `0002`, el puerto y
los adaptadores de auditoría, además de la vista administrativa de acciones. La v1.0 añade
administración de usuarios y secciones, editor visual local, CSP estricta, HSTS en producción,
límite de cinco intentos de login por minuto y dependencias fijadas.

## Capas y regla de dependencia
```
dominio   <-  puertos  <-  servicios  <-  adaptadores / web
(no depende de nada)
```
| Carpeta | Qué hay |
|---|---|
| `dominio/` | `Noticia`, `Usuario`, `Comentario`, `Seccion`; `Slug`, `Correo`, `Etiqueta`; `EstadoNoticia`, `Rol`, `EstadoCuenta`, `Accion` (Enum); `ProveedorVideo`, `VideoYouTube/TikTok/Facebook`, `FabricaVideo`; eventos; errores |
| `puertos/` | repositorios, `IAuditoria`, `IUnidadDeTrabajo`, `ISanitizadorHTML`, `IAlmacenImagenes`, `IHasherClaves` (todas ABC) |
| `servicios/` | `ServicioNoticias` (fachada), `ServicioComentarios`, `ServicioUsuarios`, `PoliticaPermisos`, `BusEventos` |
| `adaptadores/memoria/` | repositorios y unidad de trabajo en memoria, piezas falsas para pruebas |
| `adaptadores/orm/` | `modelos.py` (tablas con `Mapped[T]`), `mapeadores.py` (dominio ⇄ fila), `sesion.py` (motor) |
| `adaptadores/` | `repositorios_sqla.py`, `unidad_trabajo_sqla.py`, `sanitizador_nh3.py`, `almacen_local.py`, `hasher_werkzeug.py` |
| `config.py` | `ConfigBase`, `ConfigDesarrollo`, `ConfigPruebas`, `ConfigProduccion` (secretos desde el entorno) |
| `contenedor.py` | inyección de dependencias: `crear_contenedor_en_memoria` y `crear_contenedor_sqlalchemy` |
| `migrations/` | Alembic: `0001_tablas_iniciales.py`, `0002_registro_acciones.py` |

## Patrones (semana SIS206)
SOLID y Enum (S10) · Factory Method: `FabricaVideo.crear` (S11) · Strategy: `ProveedorVideo`,
`ISanitizadorHTML` (S12) · Observer: `BusEventos` (S12) · Facade: `ServicioNoticias` (S13) ·
Repository y Unit of Work (S13/S15) · Template Method: `ProveedorVideo.incrustar` (S16) ·
Adapter: `HasherWerkzeug` (S16) · Pruebas con dependencias invertidas (S17).

## Ciclo de vida de una noticia
`BORRADOR → EN_REVISION → PUBLICADA | PROGRAMADA → ARCHIVADA`. Solo cambia por métodos de la
entidad; cualquier otro cambio lanza `TransicionInvalida`. Una noticia programada se vuelve
visible sola cuando pasa su fecha (`esta_visible(ahora)`), sin tarea programada.

## Cómo funciona la persistencia (para explicarlo en clase)
- Las entidades del dominio son clases Python puras; las tablas son otras clases (`*ORM`).
- Cada repositorio SQLAlchemy guarda un **mapa de identidad**: la misma fila devuelve la misma
  entidad dentro de una unidad de trabajo. El servicio cambia la entidad (`noticia.publicar(...)`)
  y `confirmar()` copia el estado a las filas y hace `commit`. Sin `confirmar()` hay `rollback`.
- `UnidadTrabajoMemoria` y `UnidadTrabajoSQLA` cumplen el mismo puerto: `tests/contrato/` corre
  **las mismas pruebas contra ambas** (principio de sustitución de Liskov).
- El video se guarda como `plataforma + id + enlace` y el reproductor se arma al leer
  (`FabricaVideo.reconstruir`).
- `tests/integracion/test_migraciones.py` comprueba que Alembic deja el mismo esquema que los modelos.

## Decisiones tomadas
- Solo autores invitados: el administrador crea las cuentas; los lectores se registran y esperan aprobación.
- Comentarios con moderación previa (el editor y el administrador comentan sin moderación).
- Las etiquetas de una noticia salen en orden alfabético al leerlas de la base (no se guarda su orden).
- Las imágenes se guardan con nombre aleatorio y 3 anchos (480/960/1600) en WebP y JPEG; sin EXIF.
  Las imágenes procesadas se guardan en disco y `registro_acciones` guarda operaciones editoriales.
- Programada → Borrador está permitido (cancelar una programación); el PDF no lo menciona.

## Qué sigue
La implementación queda lista para revisión de aceptación. Antes de producción real todavía
se debe ejecutar `pip-audit`, probar `alembic upgrade head` y los flujos contra MariaDB real,
probar Passenger en Plesk con HTTPS, configurar una copia de seguridad y revisar los permisos de
`instance/` y `static/uploads/`. En producción se deben definir `SECRET_KEY` (32 caracteres o
más), `DATABASE_URL` y `TINTA_ENTORNO=produccion`. El rate limiting incluido es por proceso;
con varios procesos Passenger se recomienda un almacenamiento compartido. El editor visual
permite formato básico e imágenes por URL HTTPS; una biblioteca multimedia con subida inline es
un incremento posterior opcional.
