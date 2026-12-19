"""创建借用评价表。"""
import sqlalchemy as sa
from alembic import op

revision = "41ec7fbba9d2"
down_revision = "08f63883bba8"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "avis",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("reservation_id", sa.Integer(), nullable=False),
        sa.Column("note", sa.Integer(), nullable=False),
        sa.Column("commentaire", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["reservation_id"], ["reservations.id"], name="fk_avis_reservation", ondelete="CASCADE"
        ),
        sa.UniqueConstraint("reservation_id", name="uq_avis_reservation"),
        sa.CheckConstraint("note BETWEEN 1 AND 5", name="ck_avis_note"),
    )


def downgrade():
    op.drop_table("avis")
