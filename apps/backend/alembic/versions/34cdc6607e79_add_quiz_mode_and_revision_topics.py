"""add quiz mode and revision_topics

Revision ID: 34cdc6607e79
Revises: 2f4c23bb26a8
Create Date: 2026-02-11 22:16:57.420695
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "34cdc6607e79"
down_revision = "2f4c23bb26a8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1) Add columns with server_default so existing rows won't violate NOT NULL
    op.add_column(
        "quizzes",
        sa.Column(
            "mode",
            sa.String(),
            nullable=False,
            server_default="normal",
        ),
    )

    op.add_column(
        "quizzes",
        sa.Column(
            "revision_topics",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )

    # 2) Backfill any NULLs explicitly (defensive)
    op.execute("UPDATE quizzes SET mode = 'normal' WHERE mode IS NULL;")
    op.execute(
        "UPDATE quizzes SET revision_topics = '[]'::jsonb WHERE revision_topics IS NULL;"
    )

    # 3) Remove defaults if you don't want them permanently in DB schema
    op.alter_column("quizzes", "mode", server_default=None)
    op.alter_column("quizzes", "revision_topics", server_default=None)


def downgrade() -> None:
    op.drop_column("quizzes", "revision_topics")
    op.drop_column("quizzes", "mode")
