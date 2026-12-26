"""add user permissions

Revision ID: 41cfe5cbc358
Revises: d3754df45a35
Create Date: 2026-12-19 09:44:01.074011

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '41cfe5cbc358'
down_revision: Union[str, Sequence[str], None] = 'd3754df45a35'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
