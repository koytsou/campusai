"""add last_intent to user

Revision ID: 86435259618a
Revises: d02cf9d88867
Create Date: 2026-02-20 15:58:44.975112

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '86435259618a'
down_revision: Union[str, Sequence[str], None] = 'd02cf9d88867'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "users",
        sa.Column("last_intent", sa.String(length=32), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("users", "last_intent")