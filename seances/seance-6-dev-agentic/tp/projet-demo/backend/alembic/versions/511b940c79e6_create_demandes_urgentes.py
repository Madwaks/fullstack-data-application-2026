"""create_demandes_urgentes

Revision ID: 511b940c79e6
Revises: 8cdccf97b8ed
Create Date: 2026-12-18 23:00:28.593608

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '511b940c79e6'
down_revision: Union[str, Sequence[str], None] = '8cdccf97b8ed'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "demandes_urgentes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("demandeur_id", sa.Integer(), nullable=False),
        sa.Column("titre", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("date_debut", sa.Date(), nullable=False),
        sa.Column("date_fin", sa.Date(), nullable=False),
        sa.Column("budget_max_jour", sa.Numeric(8, 2), nullable=False),
        sa.Column(
            "statut",
            sa.String(length=20),
            server_default=sa.text("'ouverte'"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "date_fin > date_debut",
            name="ck_demandes_urgentes_dates_coherentes",
        ),
        sa.CheckConstraint(
            "budget_max_jour > 0",
            name="ck_demandes_urgentes_budget_positif",
        ),
        sa.CheckConstraint(
            "titre ~ '[^[:space:]]'",
            name="ck_demandes_urgentes_titre_non_vide",
        ),
        sa.CheckConstraint(
            "statut IN ('ouverte', 'satisfaite', 'annulee')",
            name="ck_demandes_urgentes_statut_valide",
        ),
        sa.ForeignKeyConstraint(
            ["demandeur_id"],
            ["users.id"],
            name="fk_demandes_urgentes_demandeur_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_demandes_urgentes_statut_date_debut",
        "demandes_urgentes",
        ["statut", "date_debut"],
        unique=False,
    )
    op.create_index(
        "ix_demandes_urgentes_demandeur_created_at",
        "demandes_urgentes",
        ["demandeur_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "propositions_pret",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("demande_id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("preteur_id", sa.Integer(), nullable=False),
        sa.Column("message", sa.Text(), nullable=True),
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
        sa.CheckConstraint(
            "statut IN ('en_attente', 'acceptee', 'declinee')",
            name="ck_propositions_pret_statut_valide",
        ),
        sa.ForeignKeyConstraint(
            ["demande_id"],
            ["demandes_urgentes.id"],
            name="fk_propositions_pret_demande_id_demandes_urgentes",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["items.id"],
            name="fk_propositions_pret_item_id_items",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["preteur_id"],
            ["users.id"],
            name="fk_propositions_pret_preteur_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "demande_id",
            "item_id",
            name="uq_propositions_pret_demande_item",
        ),
    )
    op.create_index(
        "ix_propositions_pret_demande_created_at",
        "propositions_pret",
        ["demande_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_propositions_pret_item_id",
        "propositions_pret",
        ["item_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_propositions_pret_item_id",
        table_name="propositions_pret",
    )
    op.drop_index(
        "ix_propositions_pret_demande_created_at",
        table_name="propositions_pret",
    )
    op.drop_table("propositions_pret")
    op.drop_index(
        "ix_demandes_urgentes_demandeur_created_at",
        table_name="demandes_urgentes",
    )
    op.drop_index(
        "ix_demandes_urgentes_statut_date_debut",
        table_name="demandes_urgentes",
    )
    op.drop_table("demandes_urgentes")
