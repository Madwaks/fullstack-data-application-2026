"""enforce required etat des lieux fields and text constraints

Revision ID: e17c9046a2bf
Revises: c83f71a2d904
Create Date: 2026-12-11

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e17c9046a2bf"
down_revision: Union[str, Sequence[str], None] = "c83f71a2d904"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "etats_des_lieux",
        "etat_general",
        existing_type=sa.String(length=20),
        nullable=False,
    )
    op.alter_column(
        "etats_des_lieux",
        "accessoires",
        existing_type=sa.JSON(),
        nullable=False,
    )
    op.create_check_constraint(
        "ck_etats_des_lieux_motif_litige_non_vide",
        "etats_des_lieux",
        "conforme IS NOT FALSE OR "
        "(motif_litige IS NOT NULL AND length(trim(motif_litige)) > 0)",
    )
    op.create_check_constraint(
        "ck_etats_des_lieux_reponse_emprunteur_non_vide",
        "etats_des_lieux",
        "reponse_emprunteur IS NULL OR "
        "length(trim(reponse_emprunteur)) > 0",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_etats_des_lieux_reponse_emprunteur_non_vide",
        "etats_des_lieux",
        type_="check",
    )
    op.drop_constraint(
        "ck_etats_des_lieux_motif_litige_non_vide",
        "etats_des_lieux",
        type_="check",
    )
    op.alter_column(
        "etats_des_lieux",
        "accessoires",
        existing_type=sa.JSON(),
        nullable=True,
    )
    op.alter_column(
        "etats_des_lieux",
        "etat_general",
        existing_type=sa.String(length=20),
        nullable=True,
    )
