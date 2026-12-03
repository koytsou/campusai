"""add_course_id_to_documents

Revision ID: e4af3a15f90b
Revises: 5489122c790a
Create Date: 2026-02-24 14:36:11.931953

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e4af3a15f90b'
down_revision: Union[str, Sequence[str], None] = '5489122c790a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "documents",
        sa.Column("course_id", sa.Integer(), nullable=True)
    )

    op.create_foreign_key(
        "fk_documents_course_id",
        "documents",
        "courses",
        ["course_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_index(
        "ix_documents_course_id",
        "documents",
        ["course_id"]
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_documents_course_id", table_name="documents")
    op.drop_constraint("fk_documents_course_id", "documents", type_="foreignkey")
    op.drop_column("documents", "course_id")