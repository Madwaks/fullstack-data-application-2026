"""merge heads

Revision ID: 8cdccf97b8ed
Revises: c8d3f0a2b761, d9e7c1a4b602, e17c9046a2bf
Create Date: 2026-12-18 21:09:19.198569

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8cdccf97b8ed'
down_revision: Union[str, Sequence[str], None] = ('c8d3f0a2b761', 'd9e7c1a4b602', 'e17c9046a2bf')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
