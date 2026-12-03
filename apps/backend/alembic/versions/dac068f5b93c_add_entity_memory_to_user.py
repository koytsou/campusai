"""add entity memory to user

Revision ID: dac068f5b93c
Revises: 86435259618a
Create Date: 2026-02-20 16:12:18.617661
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'dac068f5b93c'
down_revision: Union[str, Sequence[str], None] = '86435259618a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "users",
        sa.Column("last_entity_type", sa.String(length=32), nullable=True)
    )
    op.add_column(
        "users",
        sa.Column("last_entity_id", sa.Integer(), nullable=True)
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("users", "last_entity_type")
    op.drop_column("users", "last_entity_id")