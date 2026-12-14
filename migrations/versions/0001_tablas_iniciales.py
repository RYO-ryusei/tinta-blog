"""Tablas iniciales: usuarios, secciones, etiquetas, noticias, comentarios.

Revision ID: 0001
Revises:
Create Date: 2026-12-13
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

TEXTO_LARGO = sa.Text().with_variant(mysql.MEDIUMTEXT(), "mysql").with_variant(
    mysql.MEDIUMTEXT(), "mariadb"
)


def upgrade() -> None:
    op.create_table(
        "usuarios",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nombre", sa.String(80), nullable=False),
        sa.Column("correo", sa.String(254), nullable=False),
        sa.Column("hash_clave", sa.String(255), nullable=False),
        sa.Column("rol", sa.String(20), nullable=False),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("fecha_solicitud", sa.DateTime(), nullable=False),
        sa.Column("aprobada_por_id", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_usuarios"),
        sa.ForeignKeyConstraint(["aprobada_por_id"], ["usuarios.id"],
                                name="fk_usuarios_aprobada_por_id_usuarios",
                                ondelete="SET NULL"),
        sa.UniqueConstraint("correo", name="uq_usuarios_correo"),
    )
    op.create_index("ix_usuarios_estado", "usuarios", ["estado"])

    op.create_table(
        "secciones",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nombre", sa.String(60), nullable=False),
        sa.Column("slug", sa.String(120), nullable=False),
        sa.Column("orden", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_secciones"),
        sa.UniqueConstraint("slug", name="uq_secciones_slug"),
    )

    op.create_table(
        "etiquetas",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nombre", sa.String(40), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_etiquetas"),
        sa.UniqueConstraint("nombre", name="uq_etiquetas_nombre"),
    )

    op.create_table(
        "noticias",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("titulo", sa.String(200), nullable=False),
        sa.Column("slug", sa.String(120), nullable=False),
        sa.Column("resumen", sa.String(400), nullable=False),
        sa.Column("cuerpo_html", TEXTO_LARGO, nullable=False),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("fecha_publicacion", sa.DateTime(), nullable=True),
        sa.Column("destacada", sa.Boolean(), nullable=False),
        sa.Column("portada", sa.String(255), nullable=True),
        sa.Column("motivo_devolucion", sa.String(400), nullable=True),
        sa.Column("video_plataforma", sa.String(20), nullable=True),
        sa.Column("video_id", sa.String(40), nullable=True),
        sa.Column("video_url", sa.String(500), nullable=True),
        sa.Column("autor_id", sa.Integer(), nullable=False),
        sa.Column("seccion_id", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_noticias"),
        sa.ForeignKeyConstraint(["autor_id"], ["usuarios.id"],
                                name="fk_noticias_autor_id_usuarios"),
        sa.ForeignKeyConstraint(["seccion_id"], ["secciones.id"],
                                name="fk_noticias_seccion_id_secciones"),
        sa.UniqueConstraint("slug", name="uq_noticias_slug"),
    )
    op.create_index("ix_noticias_autor_id", "noticias", ["autor_id"])
    op.create_index("ix_noticias_seccion_id", "noticias", ["seccion_id"])
    op.create_index("ix_noticias_estado_fecha_publicacion", "noticias",
                    ["estado", "fecha_publicacion"])

    op.create_table(
        "noticia_etiqueta",
        sa.Column("noticia_id", sa.Integer(), nullable=False),
        sa.Column("etiqueta_id", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("noticia_id", "etiqueta_id", name="pk_noticia_etiqueta"),
        sa.ForeignKeyConstraint(["noticia_id"], ["noticias.id"],
                                name="fk_noticia_etiqueta_noticia_id_noticias",
                                ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["etiqueta_id"], ["etiquetas.id"],
                                name="fk_noticia_etiqueta_etiqueta_id_etiquetas",
                                ondelete="CASCADE"),
    )

    op.create_table(
        "comentarios",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("noticia_id", sa.Integer(), nullable=False),
        sa.Column("autor_id", sa.Integer(), nullable=False),
        sa.Column("texto", sa.String(1000), nullable=False),
        sa.Column("aprobado", sa.Boolean(), nullable=False),
        sa.Column("fecha", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_comentarios"),
        sa.ForeignKeyConstraint(["noticia_id"], ["noticias.id"],
                                name="fk_comentarios_noticia_id_noticias",
                                ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["autor_id"], ["usuarios.id"],
                                name="fk_comentarios_autor_id_usuarios"),
    )
    op.create_index("ix_comentarios_noticia_id", "comentarios", ["noticia_id"])
    op.create_index("ix_comentarios_autor_id", "comentarios", ["autor_id"])


def downgrade() -> None:
    op.drop_table("comentarios")
    op.drop_table("noticia_etiqueta")
    op.drop_table("noticias")
    op.drop_table("etiquetas")
    op.drop_table("secciones")
    op.drop_table("usuarios")
