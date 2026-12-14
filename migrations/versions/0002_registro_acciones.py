"""Registro de acciones administrativas.

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "registro_acciones",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=True),
        sa.Column("accion", sa.String(80), nullable=False),
        sa.Column("entidad", sa.String(40), nullable=False),
        sa.Column("entidad_id", sa.Integer(), nullable=True),
        sa.Column("detalle", sa.String(500), nullable=False, server_default=""),
        sa.Column("fecha", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_registro_acciones"),
        sa.ForeignKeyConstraint(["usuario_id"], ["usuarios.id"],
                                name="fk_registro_acciones_usuario_id_usuarios",
                                ondelete="SET NULL"),
    )
    op.create_index("ix_registro_acciones_usuario_id", "registro_acciones", ["usuario_id"])
    op.create_index("ix_registro_acciones_fecha", "registro_acciones", ["fecha"])


def downgrade() -> None:
    op.drop_table("registro_acciones")
