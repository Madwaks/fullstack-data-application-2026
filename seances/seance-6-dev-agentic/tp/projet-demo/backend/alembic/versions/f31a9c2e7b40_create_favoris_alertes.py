"""create favorites and availability alerts

Revision ID: f31a9c2e7b40
Revises: 8cdccf97b8ed
Create Date: 2026-12-19

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f31a9c2e7b40"
down_revision: Union[str, Sequence[str], None] = (
    "8cdccf97b8ed",
    "511b940c79e6",
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "favoris",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column(
            "alerte_active",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_favoris_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["items.id"],
            name="fk_favoris_item_id_items",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_favoris"),
        sa.UniqueConstraint(
            "user_id",
            "item_id",
            name="uq_favoris_user_id_item_id",
        ),
    )
    op.create_index("ix_favoris_item_id", "favoris", ["item_id"], unique=False)

    op.create_table(
        "alertes_disponibilite",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("favori_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "lue",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["favori_id"],
            ["favoris.id"],
            name="fk_alertes_disponibilite_favori_id_favoris",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_alertes_disponibilite"),
    )
    op.create_index(
        "ix_alertes_disponibilite_favori_id_created_at",
        "alertes_disponibilite",
        ["favori_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_alertes_disponibilite_favori_id_created_at",
        table_name="alertes_disponibilite",
    )
    op.drop_table("alertes_disponibilite")
    op.drop_index("ix_favoris_item_id", table_name="favoris")
    op.drop_table("favoris")
