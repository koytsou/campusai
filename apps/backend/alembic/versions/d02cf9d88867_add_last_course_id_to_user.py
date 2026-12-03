"""add last_course_id to user

Revision ID: d02cf9d88867
Revises: 4f53722e184a
Create Date: 2026-02-20 15:39:13.682255

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd02cf9d88867'
down_revision: Union[str, Sequence[str], None] = '4f53722e184a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "users",
        sa.Column("last_course_id", sa.Integer(), nullable=True)
    )
    op.create_foreign_key(
        "fk_users_last_course_id_courses",
        "users",
        "courses",
        ["last_course_id"],
        ["id"],
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        "fk_users_last_course_id_courses",
        "users",
        type_="foreignkey"
    )
    op.drop_column("users", "last_course_id")