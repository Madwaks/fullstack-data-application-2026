"""create etats des lieux table and allow reservation disputes

Revision ID: c83f71a2d904
Revises: b54fd39e12ab
Create Date: 2026-12-11

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c83f71a2d904"
down_revision: Union[str, Sequence[str], None] = "b54fd39e12ab"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "etats_des_lieux",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("reservation_id", sa.Integer(), nullable=False),
        sa.Column("type_etape", sa.String(length=10), nullable=False),
        sa.Column("etat_general", sa.String(length=20), nullable=True),
        sa.Column("accessoires", sa.JSON(), nullable=True),
        sa.Column("observations", sa.String(length=500), nullable=True),
        sa.Column("conforme", sa.Boolean(), nullable=True),
        sa.Column("motif_litige", sa.String(length=500), nullable=True),
        sa.Column("reponse_emprunteur", sa.String(length=500), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "type_etape IN ('depart', 'retour')",
            name="ck_etats_des_lieux_type_etape",
        ),
        sa.CheckConstraint(
            "etat_general IS NULL OR etat_general IN "
            "('neuf', 'bon', 'usure_normale', 'endommage')",
            name="ck_etats_des_lieux_etat_general",
        ),
        sa.CheckConstraint(
            "observations IS NULL OR length(observations) <= 500",
            name="ck_etats_des_lieux_observations_length",
        ),
        sa.CheckConstraint(
            "motif_litige IS NULL OR length(motif_litige) <= 500",
            name="ck_etats_des_lieux_motif_litige_length",
        ),
        sa.CheckConstraint(
            "reponse_emprunteur IS NULL OR length(reponse_emprunteur) <= 500",
            name="ck_etats_des_lieux_reponse_emprunteur_length",
        ),
        sa.ForeignKeyConstraint(
            ["reservation_id"],
            ["reservations.id"],
            name="fk_etats_des_lieux_reservation_id_reservations",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "reservation_id",
            "type_etape",
            name="uq_etats_des_lieux_reservation_type_etape",
        ),
    )

    op.drop_constraint("statut_valide", "reservations", type_="check")
    op.create_check_constraint(
        "statut_valide",
        "reservations",
        "statut IN ('active', 'annulee', 'terminee', 'litige')",
    )


def downgrade() -> None:
    op.drop_table("etats_des_lieux")
    op.drop_constraint("statut_valide", "reservations", type_="check")
    op.create_check_constraint(
        "statut_valide",
        "reservations",
        "statut IN ('active', 'annulee', 'terminee')",
    )
