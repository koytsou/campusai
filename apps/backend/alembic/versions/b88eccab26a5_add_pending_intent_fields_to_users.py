"""add pending intent fields to users

Revision ID: b88eccab26a5
Revises: dac068f5b93c
Create Date: 2026-03-16 16:57:09.300974
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "b88eccab26a5"
down_revision: Union[str, Sequence[str], None] = "dac068f5b93c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "users",
        sa.Column("pending_intent", sa.String(length=32), nullable=True)
    )
    op.add_column(
        "users",
        sa.Column("pending_entity_type", sa.String(length=32), nullable=True)
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("users", "pending_entity_type")
    op.drop_column("users", "pending_intent")