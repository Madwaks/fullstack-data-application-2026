"""create prolongations_pret table

Revision ID: c8d3f0a2b761
Revises: b54fd39e12ab
Create Date: 2026-12-16

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c8d3f0a2b761"
down_revision: Union[str, Sequence[str], None] = "b54fd39e12ab"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "prolongations_pret",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("reservation_id", sa.Integer(), nullable=False),
        sa.Column("ancienne_date_fin", sa.Date(), nullable=False),
        sa.Column("nouvelle_date_fin", sa.Date(), nullable=False),
        sa.Column("motif", sa.String(length=500), nullable=False),
        sa.Column(
            "statut",
            sa.String(length=20),
            server_default=sa.text("'en_attente'"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("traitee_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "nouvelle_date_fin > ancienne_date_fin",
            name="ck_prolongations_pret_dates_coherentes",
        ),
        sa.CheckConstraint(
            "statut IN ('en_attente', 'acceptee', 'refusee')",
            name="ck_prolongations_pret_statut_valide",
        ),
        sa.CheckConstraint(
            "length(trim(motif)) > 0",
            name="ck_prolongations_pret_motif_non_vide",
        ),
        sa.ForeignKeyConstraint(
            ["reservation_id"],
            ["reservations.id"],
            name="fk_prolongations_pret_reservation_id_reservations",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_prolongations_pret_reservation_created_at",
        "prolongations_pret",
        ["reservation_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "uq_prolongations_pret_reservation_en_attente",
        "prolongations_pret",
        ["reservation_id"],
        unique=True,
        postgresql_where=sa.text("statut = 'en_attente'"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_prolongations_pret_reservation_en_attente",
        table_name="prolongations_pret",
    )
    op.drop_index(
        "ix_prolongations_pret_reservation_created_at",
        table_name="prolongations_pret",
    )
    op.drop_table("prolongations_pret")
