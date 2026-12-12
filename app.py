import os
import random
from datetime import datetime
from functools import wraps

from flask import Flask, render_template, redirect, url_for, flash, request, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import (LoginManager, UserMixin, login_user, logout_user,
                         login_required, current_user)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "cambia-esto-por-una-clave-secreta")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("BLOG_DB", "sqlite:///blog_v2.db")
app.config["BLOG_NAME"] = "Tinta"                      # <- cambia el nombre aquí
app.config["BLOG_TAGLINE"] = "Escribe, comparte, inspira"    # <- y el eslogan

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
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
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
    return dict(right_data=right_data,
                blog_name=app.config["BLOG_NAME"],
                blog_tagline=app.config["BLOG_TAGLINE"],
                all_categories=Category.query.order_by(Category.name).all(),
                colors=COLORS)


@app.template_filter("fecha")
def fecha(d):
    return f"{d.day} {MESES[d.month - 1]} {d.year}"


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
    if request.method == "POST":
        title = request.form["title"].strip()
        content = request.form["content"].strip()
        if not title or not content:
            flash("Título y contenido son obligatorios.", "error")
        else:
            post = Post(title=title, content=content, author=current_user,
                        category_id=read_category())
            db.session.add(post)
            db.session.commit()
            flash("Post publicado.", "ok")
            return redirect(url_for("post_detail", post_id=post.id))
    return render_template("post_form.html", post=None)


@app.route("/post/<int:post_id>/editar", methods=["GET", "POST"])
@login_required
def edit_post(post_id):
    post = db.get_or_404(Post, post_id)
    if post.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    if request.method == "POST":
        post.title = request.form["title"].strip()
        post.content = request.form["content"].strip()
        post.category_id = read_category()
        db.session.commit()
        flash("Post actualizado.", "ok")
        return redirect(url_for("post_detail", post_id=post.id))
    return render_template("post_form.html", post=post)


@app.route("/post/<int:post_id>/eliminar", methods=["POST"])
@login_required
def delete_post(post_id):
    post = db.get_or_404(Post, post_id)
    if post.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    db.session.delete(post)
    db.session.commit()
    flash("Post eliminado.", "ok")
    return redirect(url_for("index"))


# ---------- COMENTARIOS ----------
@app.route("/post/<int:post_id>/comentar", methods=["POST"])
@login_required
def add_comment(post_id):
    post = db.get_or_404(Post, post_id)
    text = request.form["content"].strip()[:500]
    if text:
        db.session.add(Comment(content=text, author=current_user, post=post))
        db.session.commit()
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
    if request.method == "POST":
        username = request.form["username"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        if len(username) < 3:
            flash("El usuario debe tener al menos 3 caracteres.", "error")
        elif len(password) < 6:
            flash("La contraseña debe tener al menos 6 caracteres.", "error")
        elif User.query.filter((User.username == username) | (User.email == email)).first():
            flash("Ese usuario o correo ya existe.", "error")
        else:
            role = "admin" if User.query.count() == 0 else "user"   # el primero es admin
            user = User(username=username, email=email, role=role,
                        avatar_color=random.choice(COLORS),
                        password_hash=generate_password_hash(password))
            db.session.add(user)
            db.session.commit()
            flash("Perfil creado. ¡Ya puedes iniciar sesión!", "ok")
            return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = User.query.filter_by(username=request.form["username"].strip()).first()
        if user and check_password_hash(user.password_hash, request.form["password"]):
            login_user(user)
            return redirect(request.args.get("next") or url_for("index"))
        flash("Usuario o contraseña incorrectos.", "error")
    return render_template("login.html")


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
        db.session.commit()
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
    if not email:
        flash("El correo no puede estar vacío.", "error")
    elif other:
        flash("Ese correo ya está en uso.", "error")
    else:
        current_user.email = email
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
    db.session.delete(user)
    db.session.commit()
    flash("Tu cuenta fue eliminada.", "ok")
    return redirect(url_for("index"))


# ---------- ADMINISTRACIÓN ----------
@app.route("/admin")
@admin_required
def admin():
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


@app.route("/admin/usuario/<int:user_id>/eliminar", methods=["POST"])
@admin_required
def delete_user(user_id):
    user = db.get_or_404(User, user_id)
    if user.id == current_user.id:
        flash("No puedes eliminarte a ti mismo desde aquí.", "error")
    else:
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


@app.errorhandler(404)
def not_found(e):
    return render_template("error.html", code=404, msg="No encontramos esa página."), 404


def init_db():
    db.create_all()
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


# Crea tablas y categorías al importar la app (así también funciona en un servidor)
with app.app_context():
    init_db()

if __name__ == "__main__":
    app.run(debug=True)