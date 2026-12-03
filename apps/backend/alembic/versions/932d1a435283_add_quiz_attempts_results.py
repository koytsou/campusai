"""add quiz_attempts results

Revision ID: 932d1a435283
Revises: ab77a9602324
Create Date: 2026-02-09 20:08:33.118172
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "932d1a435283"
down_revision: Union[str, Sequence[str], None] = "ab77a9602324"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "quiz_attempts",
        sa.Column(
            "results",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )

    # Προαιρετικά: αφαιρούμε το server_default αφού γεμίσει η στήλη
    op.alter_column(
        "quiz_attempts",
        "results",
        server_default=None,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("quiz_attempts", "results")
