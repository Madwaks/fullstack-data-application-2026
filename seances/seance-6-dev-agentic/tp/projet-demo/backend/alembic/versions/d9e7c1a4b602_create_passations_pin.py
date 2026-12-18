"""create passations_pin table

Revision ID: d9e7c1a4b602
Revises: b54fd39e12ab
Create Date: 2026-12-17

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d9e7c1a4b602"
down_revision: Union[str, Sequence[str], None] = "b54fd39e12ab"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "passations_pin",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("reservation_id", sa.Integer(), nullable=False),
        sa.Column("code_retrait", sa.String(length=6), nullable=False),
        sa.Column("code_restitution", sa.String(length=6), nullable=False),
        sa.Column(
            "tentatives_retrait",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
        sa.Column(
            "tentatives_restitution",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
        sa.Column("retrait_valide_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("restitution_valide_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "code_retrait ~ '^[0-9]{6}$'",
            name="ck_passations_pin_code_retrait_format",
        ),
        sa.CheckConstraint(
            "code_restitution ~ '^[0-9]{6}$'",
            name="ck_passations_pin_code_restitution_format",
        ),
        sa.CheckConstraint(
            "code_retrait <> code_restitution",
            name="ck_passations_pin_codes_distincts",
        ),
        sa.CheckConstraint(
            "tentatives_retrait >= 0 AND tentatives_retrait <= 3",
            name="ck_passations_pin_tentatives_retrait_range",
        ),
        sa.CheckConstraint(
            "tentatives_restitution >= 0 AND tentatives_restitution <= 3",
            name="ck_passations_pin_tentatives_restitution_range",
        ),
        sa.ForeignKeyConstraint(
            ["reservation_id"],
            ["reservations.id"],
            name="fk_passations_pin_reservation_id_reservations",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_passations_pin"),
        sa.UniqueConstraint(
            "reservation_id",
            name="uq_passations_pin_reservation_id",
        ),
    )


def downgrade() -> None:
    op.drop_table("passations_pin")
