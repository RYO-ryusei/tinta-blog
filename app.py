import os
import random
import uuid
from datetime import datetime, timedelta
from functools import wraps

from flask import Flask, render_template, redirect, url_for, flash, request, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import (LoginManager, UserMixin, login_user, logout_user,
                         login_required, current_user)
from werkzeug.security import generate_password_hash, check_password_hash
import smtplib
import ssl
import time
from email.message import EmailMessage
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from markupsafe import escape
from sqlalchemy import inspect as sa_inspect, text as sa_text
from PIL import Image, ImageOps, UnidentifiedImageError

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "cambia-esto-por-una-clave-secreta")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("BLOG_DB", "sqlite:///blog_v2.db")
app.config["BLOG_NAME"] = "Tinta"                      # <- cambia el nombre aquí
app.config["BLOG_TAGLINE"] = "Escribe, comparte, inspira"    # <- y el eslogan

# --- Correo para verificar cuentas (se activa SOLO si defines MAIL_USER y MAIL_PASSWORD) ---
app.config["MAIL_SERVER"] = os.environ.get("MAIL_SERVER", "smtp.gmail.com")
app.config["MAIL_PORT"] = int(os.environ.get("MAIL_PORT", "587"))
app.config["MAIL_USER"] = os.environ.get("MAIL_USER", "")
app.config["MAIL_PASSWORD"] = os.environ.get("MAIL_PASSWORD", "")
app.config["BASE_URL"] = os.environ.get("BASE_URL", "").rstrip("/")   # ej: https://kevin0.pythonanywhere.com

app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024   # máximo 5 MB por subida
Image.MAX_IMAGE_PIXELS = 40_000_000                    # protege contra imágenes "bomba"

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Inicia sesión para continuar."

# Paleta elegante (dorado, terracota, esmeralda, azul acero, vino, salvia, bronce, pizarra)
COLORS = ["#b8892b", "#b85c3f", "#2f8570", "#4a74a8",
          "#a3456f", "#72895f", "#9c6f2e", "#6f7a8d"]
OLD_COLORS = ["#6366f1", "#ec4899", "#f59e0b", "#10b981",
              "#06b6d4", "#ef4444", "#8b5cf6", "#64748b"]   # paleta anterior (se migra sola)
DEFAULT_CATEGORIES = [("Tecnología", COLORS[3]), ("Estilo de vida", COLORS[4]),
                      ("Viajes", COLORS[2]), ("Educación", COLORS[0]),
                      ("Entretenimiento", COLORS[1])]
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


# ---------- MODELOS ----------
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(10), default="user")          # "user" o "admin"
    display_name = db.Column(db.String(50), default="")
    bio = db.Column(db.String(300), default="")
    avatar_color = db.Column(db.String(10), default="#b8892b")
    avatar_file = db.Column(db.String(100))   # foto de perfil (nombre del archivo)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    email_verified = db.Column(db.Boolean, nullable=False, default=True)
    posts = db.relationship("Post", backref="author", cascade="all, delete-orphan")
    comments = db.relationship("Comment", backref="author", cascade="all, delete-orphan")

    @property
    def is_admin(self):
        return self.role == "admin"

    @property
    def name(self):
        return self.display_name or self.username

    @property
    def initial(self):
        return self.name[0].upper()


class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(40), unique=True, nullable=False)
    color = db.Column(db.String(10), default="#b8892b")
    posts = db.relationship("Post", backref="category")


class Post(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey("category.id"), nullable=True)
    cover_file = db.Column(db.String(100))    # portada del post (nombre del archivo)
    comments = db.relationship("Comment", backref="post", cascade="all, delete-orphan",
                               order_by="Comment.created_at")

    @property
    def excerpt(self):
        return self.content[:170] + ("…" if len(self.content) > 170 else "")

    @property
    def read_time(self):
        return max(1, len(self.content.split()) // 200)


class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.String(500), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    post_id = db.Column(db.Integer, db.ForeignKey("post.id"), nullable=False)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def admin_required(f):
    @wraps(f)
    @login_required
    def wrapper(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return f(*args, **kwargs)
    return wrapper


def right_data():
    """Datos para el panel derecho (se calculan solo cuando se muestra)."""
    popular = [p for p, n in db.session.query(Post, db.func.count(Comment.id))
               .outerjoin(Comment, Comment.post_id == Post.id).group_by(Post.id)
               .order_by(db.func.count(Comment.id).desc(), Post.created_at.desc())
               .limit(4).all()]
    authors = [u for u, n in db.session.query(User, db.func.count(Post.id))
               .join(Post, Post.user_id == User.id).group_by(User.id)
               .order_by(db.func.count(Post.id).desc()).limit(4).all()]
    recent = Comment.query.order_by(Comment.created_at.desc()).limit(3).all()
    stats = dict(posts=Post.query.count(), users=User.query.count(),
                 comments=Comment.query.count())
    return dict(popular=popular, authors=authors, recent=recent, stats=stats)


@app.context_processor
def inject_globals():
    return dict(right_data=right_data, mail_on=mail_enabled(),
                blog_name=app.config["BLOG_NAME"],
                blog_tagline=app.config["BLOG_TAGLINE"],
                all_categories=Category.query.order_by(Category.name).all(),
                colors=COLORS)


@app.template_filter("fecha")
def fecha(d):
    return f"{d.day} {MESES[d.month - 1]} {d.year}"


# ---------- IMÁGENES ----------
def upload_dir(kind):
    return os.path.join(app.static_folder, "uploads", kind)


def save_image(file, kind):
    """Valida, limpia y guarda una imagen. Devuelve (nombre, error)."""
    try:
        img = Image.open(file.stream)
        if img.format not in ("JPEG", "PNG", "WEBP"):
            return None, "Solo se aceptan imágenes JPG, PNG o WebP."
        img = ImageOps.exif_transpose(img)           # corrige fotos giradas del celular
        if img.mode in ("RGBA", "LA", "P"):          # transparencias -> fondo blanco
            img = img.convert("RGBA")
            fondo = Image.new("RGB", img.size, (255, 255, 255))
            fondo.paste(img, mask=img.split()[-1])
            img = fondo
        else:
            img = img.convert("RGB")
        if kind == "avatars":
            img = ImageOps.fit(img, (320, 320), Image.LANCZOS)   # cuadrada
        else:
            img.thumbnail((1400, 1400), Image.LANCZOS)           # reduce tamaño
        os.makedirs(upload_dir(kind), exist_ok=True)
        name = uuid.uuid4().hex + ".jpg"                         # nombre nuevo y seguro
        img.save(os.path.join(upload_dir(kind), name), "JPEG", quality=85, optimize=True)
        return name, None
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError):
        return None, "No se pudo leer esa imagen. Prueba con otra (JPG, PNG o WebP)."


def remove_upload(kind, name):
    if not name:
        return
    try:
        os.remove(os.path.join(upload_dir(kind), os.path.basename(name)))
    except OSError:
        pass


def delete_user_files(user):
    """Borra del disco la foto y las portadas de un usuario antes de eliminarlo."""
    remove_upload("avatars", user.avatar_file)
    for p in user.posts:
        remove_upload("covers", p.cover_file)


# ---------- CORREOS TEMPORALES Y LIMPIEZA ----------
BLOCKED_DOMAINS = {
    "mailinator.com", "10minutemail.com", "10minutemail.net", "guerrillamail.com", "guerrillamail.net",
    "guerrillamail.org", "sharklasers.com", "tempmail.com", "temp-mail.org", "tempmail.net", "yopmail.com",
    "yopmail.net", "trashmail.com", "throwawaymail.com", "getnada.com", "maildrop.cc", "dispostable.com",
    "fakeinbox.com", "mintemail.com", "emailondeck.com", "mohmal.com", "tempail.com", "tmpmail.org",
    "burnermail.io", "moakt.com", "mailnesia.com", "spamgourmet.com", "mytemp.email", "tempr.email",
    "discard.email", "getairmail.com", "mailcatch.com", "inboxkitten.com", "emailfake.com",
}


def is_disposable(email):
    domain = email.rsplit("@", 1)[-1].lower()
    return any(domain == d or domain.endswith("." + d) for d in BLOCKED_DOMAINS)


def cleanup_unverified(hours=48):
    """Borra cuentas que nunca verificaron su correo (solo si la verificación está activa)."""
    if not mail_enabled():
        return 0
    limit = datetime.utcnow() - timedelta(hours=hours)
    old = User.query.filter(User.email_verified.is_(False), User.role != "admin",
                            User.created_at < limit).all()
    for u in old:
        delete_user_files(u)
        db.session.delete(u)
    if old:
        db.session.commit()
    return len(old)


# ---------- VERIFICACIÓN DE CORREO ----------
_last_sent = {}   # usuario -> momento del último correo (evita enviar spam)


def mail_enabled():
    """La verificación solo se exige si hay un correo configurado en las variables de entorno."""
    return bool(app.config["MAIL_USER"] and app.config["MAIL_PASSWORD"])


def needs_verification(user):
    """Los admins nunca se bloquean, para no quedarte fuera de tu propio blog."""
    return mail_enabled() and not user.email_verified and not user.is_admin


def send_email(to, subject, text_body, html_body):
    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = f'{app.config["BLOG_NAME"]} <{app.config["MAIL_USER"]}>'
        msg["To"] = to
        msg.set_content(text_body)
        msg.add_alternative(html_body, subtype="html")
        with smtplib.SMTP(app.config["MAIL_SERVER"], app.config["MAIL_PORT"], timeout=15) as server:
            server.starttls(context=ssl.create_default_context())
            server.login(app.config["MAIL_USER"], app.config["MAIL_PASSWORD"])
            server.send_message(msg)
        return True
    except Exception as e:
        app.logger.error("No se pudo enviar el correo: %s", e)
        return False


def send_verification(user):
    """Devuelve True (enviado), False (falló el envío) o None (demasiado pronto)."""
    now = time.time()
    key = (user.id, user.email)   # el límite es por correo: un correo nuevo se envía al instante
    if now - _last_sent.get(key, 0) < 60:
        return None
    token = URLSafeTimedSerializer(app.config["SECRET_KEY"]).dumps(
        {"id": user.id, "email": user.email}, salt="verificar-correo")
    base = app.config["BASE_URL"] or request.host_url.rstrip("/")
    link = base + url_for("verify_email", token=token)
    name = app.config["BLOG_NAME"]
    text_body = (f"Hola {user.username},\n\nConfirma que este correo es tuyo para activar tu cuenta en {name}:\n"
                 f"{link}\n\nEl enlace vence en 48 horas. Si no creaste esta cuenta, ignora este mensaje.")
    html_body = f"""
<div style="font-family:Arial,sans-serif;background:#f7f5ef;padding:32px">
  <div style="max-width:460px;margin:auto;background:#ffffff;border-radius:16px;padding:32px;border:1px solid #ebe5d6">
    <h2 style="font-family:Georgia,serif;margin:0 0 12px;color:#17130a">Bienvenido a {escape(name)}</h2>
    <p style="color:#444;line-height:1.6">Hola <b>{escape(user.username)}</b>, confirma que este correo es tuyo para activar tu cuenta.</p>
    <p style="text-align:center;margin:28px 0">
      <a href="{link}" style="background:#c9a227;color:#17130a;text-decoration:none;padding:12px 26px;border-radius:10px;font-weight:bold">Verificar mi correo</a>
    </p>
    <p style="color:#888;font-size:12px;line-height:1.5">El enlace vence en 48 horas. Si no creaste esta cuenta, ignora este mensaje.<br>{link}</p>
  </div>
</div>"""
    ok = send_email(user.email, f"Verifica tu correo en {name}", text_body, html_body)
    if ok:
        _last_sent[key] = now
    return ok


@app.route("/verificar/<token>")
def verify_email(token):
    try:
        data = URLSafeTimedSerializer(app.config["SECRET_KEY"]).loads(
            token, salt="verificar-correo", max_age=60 * 60 * 48)
    except SignatureExpired:
        flash("Ese enlace venció. Inicia sesión para pedir uno nuevo.", "error")
    except BadSignature:
        flash("Enlace de verificación inválido.", "error")
    else:
        user = db.session.get(User, data.get("id"))
        if user and user.email == data.get("email"):
            user.email_verified = True
            db.session.commit()
            flash("¡Correo verificado! Ya puedes iniciar sesión.", "ok")
        else:
            flash("Enlace de verificación inválido.", "error")
    return redirect(url_for("login"))


@app.route("/verificacion/reenviar", methods=["POST"])
@login_required
def resend_verification():
    if needs_verification(current_user):
        sent = send_verification(current_user)
        if sent:
            flash("Te enviamos un nuevo correo de verificación.", "ok")
        elif sent is None:
            flash("Espera un minuto antes de pedir otro correo.", "error")
        else:
            flash("No pudimos enviar el correo. Pídele al administrador que active tu cuenta.", "error")
    return redirect(url_for("settings"))


# ---------- INICIO Y CATEGORÍAS ----------
def listing(title, subtitle, category=None):
    q = request.args.get("q", "").strip()
    page = request.args.get("page", 1, type=int)
    query = Post.query
    if category:
        query = query.filter_by(category_id=category.id)
    if q:
        query = query.filter(Post.title.ilike(f"%{q}%") | Post.content.ilike(f"%{q}%"))
    posts = query.order_by(Post.created_at.desc()).paginate(page=page, per_page=6)
    return render_template("index.html", posts=posts, q=q, title=title,
                           subtitle=subtitle, active_cat=category)


@app.route("/")
def index():
    return listing("Últimas publicaciones", "Lo más reciente de la comunidad")


@app.route("/categorias")
def categories():
    return render_template("categories.html")


@app.route("/categoria/<int:cat_id>")
def category(cat_id):
    cat = db.get_or_404(Category, cat_id)
    return listing(cat.name, f"{len(cat.posts)} publicaciones en esta categoría", cat)


# ---------- POSTS ----------
@app.route("/post/<int:post_id>")
def post_detail(post_id):
    return render_template("post.html", post=db.get_or_404(Post, post_id))


def read_category():
    cat_id = request.form.get("category_id", type=int)
    return cat_id if cat_id and db.session.get(Category, cat_id) else None


@app.route("/post/nuevo", methods=["GET", "POST"])
@login_required
def create_post():
    if needs_verification(current_user):
        flash("Verifica tu correo para poder publicar.", "error")
        return redirect(url_for("settings"))
    if request.method == "POST":
        title = request.form["title"].strip()
        content = request.form["content"].strip()
        if not title or not content:
            flash("Título y contenido son obligatorios.", "error")
        else:
            post = Post(title=title, content=content, author=current_user,
                        category_id=read_category())
            image_error = None
            file = request.files.get("cover")
            if file and file.filename:
                post.cover_file, image_error = save_image(file, "covers")
            db.session.add(post)
            db.session.commit()
            flash("Post publicado.", "ok")
            if image_error:
                flash("La portada no se pudo usar: " + image_error, "error")
            return redirect(url_for("post_detail", post_id=post.id))
    return render_template("post_form.html", post=None)


@app.route("/post/<int:post_id>/editar", methods=["GET", "POST"])
@login_required
def edit_post(post_id):
    post = db.get_or_404(Post, post_id)
    if post.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    if request.method == "POST":
        title = request.form["title"].strip()
        content = request.form["content"].strip()
        if not title or not content:
            flash("Título y contenido son obligatorios.", "error")
            return render_template("post_form.html", post=post)
        post.title, post.content = title, content
        post.category_id = read_category()
        image_error = None
        if request.form.get("remove_cover"):
            remove_upload("covers", post.cover_file)
            post.cover_file = None
        file = request.files.get("cover")
        if file and file.filename:
            name, image_error = save_image(file, "covers")
            if name:
                remove_upload("covers", post.cover_file)
                post.cover_file = name
        db.session.commit()
        flash("Post actualizado.", "ok")
        if image_error:
            flash("La portada no se pudo usar: " + image_error, "error")
        return redirect(url_for("post_detail", post_id=post.id))
    return render_template("post_form.html", post=post)


@app.route("/post/<int:post_id>/eliminar", methods=["POST"])
@login_required
def delete_post(post_id):
    post = db.get_or_404(Post, post_id)
    if post.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    remove_upload("covers", post.cover_file)
    db.session.delete(post)
    db.session.commit()
    flash("Post eliminado.", "ok")
    return redirect(url_for("index"))


# ---------- COMENTARIOS ----------
@app.route("/post/<int:post_id>/comentar", methods=["POST"])
@login_required
def add_comment(post_id):
    post = db.get_or_404(Post, post_id)
    if needs_verification(current_user):
        flash("Verifica tu correo para poder comentar.", "error")
        return redirect(url_for("post_detail", post_id=post.id))
    content = request.form.get("content", "").strip()[:500]
    if content:
        db.session.add(Comment(content=content, author=current_user, post=post))
        db.session.commit()
        flash("Comentario publicado.", "ok")
    return redirect(url_for("post_detail", post_id=post.id) + "#comentarios")


@app.route("/comentario/<int:comment_id>/eliminar", methods=["POST"])
@login_required
def delete_comment(comment_id):
    c = db.get_or_404(Comment, comment_id)
    if current_user.id not in (c.user_id, c.post.user_id) and not current_user.is_admin:
        abort(403)
    post_id = c.post_id
    db.session.delete(c)
    db.session.commit()
    return redirect(url_for("post_detail", post_id=post_id) + "#comentarios")


# ---------- CUENTA: REGISTRO / LOGIN ----------
@app.route("/registro", methods=["GET", "POST"])
def register():
    cleanup_unverified()
    if request.method == "POST":
        username = request.form["username"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        if len(username) < 3:
            flash("El usuario debe tener al menos 3 caracteres.", "error")
        elif len(password) < 6:
            flash("La contraseña debe tener al menos 6 caracteres.", "error")
        elif "@" not in email or "." not in email.split("@")[-1]:
            flash("Escribe un correo válido.", "error")
        elif is_disposable(email):
            flash("Usa un correo real, no uno temporal.", "error")
        elif User.query.filter((User.username == username) | (User.email == email)).first():
            flash("Ese usuario o correo ya existe.", "error")
        else:
            role = "admin" if User.query.count() == 0 else "user"   # el primero es admin
            verified = (not mail_enabled()) or role == "admin"
            user = User(username=username, email=email, role=role, email_verified=verified,
                        avatar_color=random.choice(COLORS),
                        password_hash=generate_password_hash(password))
            db.session.add(user)
            db.session.commit()
            if verified:
                flash("Perfil creado. ¡Ya puedes iniciar sesión!", "ok")
            elif send_verification(user):
                flash(f"Te enviamos un correo a {email}. Haz clic en el enlace para activar tu cuenta "
                      "(revisa también la carpeta de spam).", "ok")
            else:
                flash("Tu cuenta se creó, pero no pudimos enviar el correo de verificación. "
                      "Inicia sesión para reintentar o pide al administrador que la active.", "error")
            return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    unverified, username = False, ""
    if request.method == "POST":
        username = request.form["username"].strip()
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password_hash, request.form["password"]):
            if needs_verification(user):
                unverified = True
                if request.form.get("resend"):
                    sent = send_verification(user)
                    if sent:
                        flash("Listo, te enviamos un nuevo correo de verificación.", "ok")
                    elif sent is None:
                        flash("Espera un minuto antes de pedir otro correo.", "error")
                    else:
                        flash("No pudimos enviar el correo. Pide al administrador que active tu cuenta.", "error")
                else:
                    flash("Primero verifica tu correo. Revisa tu bandeja de entrada (y el spam).", "error")
            else:
                login_user(user)
                nxt = request.args.get("next", "")
                if not nxt.startswith("/") or nxt.startswith("//"):
                    nxt = url_for("index")
                return redirect(nxt)
        else:
            flash("Usuario o contraseña incorrectos.", "error")
    return render_template("login.html", unverified=unverified, username=username)


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("index"))


# ---------- PERFIL ----------
@app.route("/usuario/<username>")
def profile(username):
    user = User.query.filter_by(username=username).first_or_404()
    posts = Post.query.filter_by(user_id=user.id).order_by(Post.created_at.desc()).all()
    return render_template("profile.html", user=user, posts=posts)


@app.route("/perfil/editar", methods=["GET", "POST"])
@login_required
def edit_profile():
    if request.method == "POST":
        current_user.display_name = request.form["display_name"].strip()[:50]
        current_user.bio = request.form["bio"].strip()[:300]
        color = request.form.get("avatar_color")
        if color in COLORS:
            current_user.avatar_color = color
        error = None
        if request.form.get("remove_avatar"):
            remove_upload("avatars", current_user.avatar_file)
            current_user.avatar_file = None
        file = request.files.get("avatar")
        if file and file.filename:
            name, error = save_image(file, "avatars")
            if name:
                remove_upload("avatars", current_user.avatar_file)
                current_user.avatar_file = name
        db.session.commit()
        if error:
            flash(error, "error")
            return redirect(url_for("edit_profile"))
        flash("Perfil actualizado.", "ok")
        return redirect(url_for("profile", username=current_user.username))
    return render_template("profile_edit.html")


# ---------- CONFIGURACIÓN ----------
@app.route("/configuracion")
@login_required
def settings():
    return render_template("settings.html")


@app.route("/configuracion/email", methods=["POST"])
@login_required
def change_email():
    email = request.form["email"].strip().lower()
    other = User.query.filter(User.email == email, User.id != current_user.id).first()
    if "@" not in email or "." not in email.split("@")[-1]:
        flash("Escribe un correo válido.", "error")
    elif is_disposable(email):
        flash("Usa un correo real, no uno temporal.", "error")
    elif other:
        flash("Ese correo ya está en uso.", "error")
    elif email == current_user.email:
        flash("Ese ya es tu correo actual.", "error")
    else:
        current_user.email = email
        if mail_enabled():
            current_user.email_verified = False
            db.session.commit()
            if send_verification(current_user):
                flash("Enviamos un enlace a tu nuevo correo. Confírmalo para seguir publicando.", "ok")
            else:
                flash("Correo actualizado, pero no pudimos enviar la verificación. Intenta reenviarla en un minuto.", "error")
        else:
            db.session.commit()
            flash("Correo actualizado.", "ok")
    return redirect(url_for("settings"))


@app.route("/configuracion/password", methods=["POST"])
@login_required
def change_password():
    cur, new, conf = request.form["current"], request.form["new"], request.form["confirm"]
    if not check_password_hash(current_user.password_hash, cur):
        flash("La contraseña actual es incorrecta.", "error")
    elif len(new) < 6:
        flash("La nueva contraseña debe tener al menos 6 caracteres.", "error")
    elif new != conf:
        flash("Las contraseñas nuevas no coinciden.", "error")
    else:
        current_user.password_hash = generate_password_hash(new)
        db.session.commit()
        flash("Contraseña actualizada.", "ok")
    return redirect(url_for("settings"))


@app.route("/configuracion/eliminar", methods=["POST"])
@login_required
def delete_account():
    user = current_user._get_current_object()
    if not check_password_hash(user.password_hash, request.form["password"]):
        flash("Contraseña incorrecta. No se eliminó la cuenta.", "error")
        return redirect(url_for("settings"))
    if user.is_admin and User.query.filter_by(role="admin").count() == 1:
        flash("Eres el único administrador. Da el rol a otra persona antes de irte.", "error")
        return redirect(url_for("settings"))
    logout_user()
    delete_user_files(user)
    db.session.delete(user)
    db.session.commit()
    flash("Tu cuenta fue eliminada.", "ok")
    return redirect(url_for("index"))


# ---------- ADMINISTRACIÓN ----------
@app.route("/admin")
@admin_required
def admin():
    cleanup_unverified()
    stats = dict(users=User.query.count(), posts=Post.query.count(),
                 comments=Comment.query.count(), categories=Category.query.count())
    return render_template("admin.html", stats=stats,
                           users=User.query.order_by(User.id).all(),
                           posts=Post.query.order_by(Post.created_at.desc()).all())


@app.route("/admin/usuario/<int:user_id>/rol", methods=["POST"])
@admin_required
def toggle_role(user_id):
    user = db.get_or_404(User, user_id)
    if user.id == current_user.id:
        flash("No puedes cambiar tu propio rol.", "error")
    else:
        user.role = "user" if user.is_admin else "admin"
        db.session.commit()
        flash(f"Rol de {user.username} cambiado a {user.role}.", "ok")
    return redirect(url_for("admin"))


@app.route("/admin/usuario/<int:user_id>/verificar", methods=["POST"])
@admin_required
def admin_verify_user(user_id):
    user = db.get_or_404(User, user_id)
    user.email_verified = True
    db.session.commit()
    flash(f"Cuenta de {user.username} activada manualmente.", "ok")
    return redirect(url_for("admin"))


@app.route("/admin/usuario/<int:user_id>/eliminar", methods=["POST"])
@admin_required
def delete_user(user_id):
    user = db.get_or_404(User, user_id)
    if user.id == current_user.id:
        flash("No puedes eliminarte a ti mismo desde aquí.", "error")
    else:
        delete_user_files(user)
        db.session.delete(user)
        db.session.commit()
        flash(f"Usuario {user.username} eliminado.", "ok")
    return redirect(url_for("admin"))


@app.route("/admin/categoria/nueva", methods=["POST"])
@admin_required
def add_category():
    name = request.form["name"].strip()[:40]
    color = request.form.get("color") if request.form.get("color") in COLORS else COLORS[0]
    if not name:
        flash("Escribe un nombre para la categoría.", "error")
    elif Category.query.filter(db.func.lower(Category.name) == name.lower()).first():
        flash("Esa categoría ya existe.", "error")
    else:
        db.session.add(Category(name=name, color=color))
        db.session.commit()
        flash("Categoría creada.", "ok")
    return redirect(url_for("admin") + "#categorias")


@app.route("/admin/categoria/<int:cat_id>/eliminar", methods=["POST"])
@admin_required
def delete_category(cat_id):
    cat = db.get_or_404(Category, cat_id)
    Post.query.filter_by(category_id=cat.id).update({"category_id": None})
    db.session.delete(cat)
    db.session.commit()
    flash("Categoría eliminada (sus posts quedaron sin categoría).", "ok")
    return redirect(url_for("admin") + "#categorias")


# ---------- ERRORES ----------
@app.errorhandler(403)
def forbidden(e):
    return render_template("error.html", code=403, msg="No tienes permiso para hacer eso."), 403


@app.errorhandler(413)
def too_large(e):
    return render_template("error.html", code=413, msg="La imagen es demasiado grande (máximo 5 MB)."), 413


@app.errorhandler(404)
def not_found(e):
    return render_template("error.html", code=404, msg="No encontramos esa página."), 404


def migrate_db():
    """Agrega columnas nuevas a bases de datos creadas con versiones anteriores."""
    nuevas = {
        "user": [("email_verified", 'ALTER TABLE "user" ADD COLUMN email_verified BOOLEAN NOT NULL DEFAULT 1'),
                 ("avatar_file", 'ALTER TABLE "user" ADD COLUMN avatar_file VARCHAR(100)')],
        "post": [("cover_file", 'ALTER TABLE post ADD COLUMN cover_file VARCHAR(100)')],
    }
    for tabla, columnas in nuevas.items():
        existentes = [c["name"] for c in sa_inspect(db.engine).get_columns(tabla)]
        for nombre, sql in columnas:
            if nombre not in existentes:
                db.session.execute(sa_text(sql))
                db.session.commit()


def init_db():
    db.create_all()
    migrate_db()
    if Category.query.count() == 0:
        for name, color in DEFAULT_CATEGORIES:
            db.session.add(Category(name=name, color=color))
        db.session.commit()
    # Migra los colores de la paleta anterior a la nueva
    remap = dict(zip(OLD_COLORS, COLORS))
    for cat in Category.query.all():
        cat.color = remap.get(cat.color, cat.color)
    for user in User.query.all():
        user.avatar_color = remap.get(user.avatar_color, user.avatar_color)
    db.session.commit()
    cleanup_unverified()


# Crea tablas y categorías al importar la app (así también funciona en un servidor)
with app.app_context():
    init_db()

if __name__ == "__main__":
    app.run(debug=True)
