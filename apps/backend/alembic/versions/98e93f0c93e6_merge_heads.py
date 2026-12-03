"""merge heads

Revision ID: 98e93f0c93e6
Revises: b88eccab26a5, a7f3c1d92e4b
Create Date: 2026-03-16 17:01:16.476005

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '98e93f0c93e6'
down_revision: Union[str, Sequence[str], None] = ('b88eccab26a5', 'a7f3c1d92e4b')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
