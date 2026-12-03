"""add roles and refresh tokens

Revision ID: 09cd35ef0f57
Revises: 5b8ab5d73533
Create Date: 2026-02-06 16:11:35.876885

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '09cd35ef0f57'
down_revision: Union[str, Sequence[str], None] = '5b8ab5d73533'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


from alembic import op
import sqlalchemy as sa


def upgrade() -> None:
    # 1) add role as nullable first
    op.add_column("users", sa.Column("role", sa.String(), nullable=True))

    # 2) backfill existing rows
    op.execute("UPDATE users SET role = 'student' WHERE role IS NULL")

    # 3) set NOT NULL
    op.alter_column("users", "role", nullable=False)

    # 4) index
    op.create_index("ix_users_role", "users", ["role"], unique=False)

    # --- Αν στο migration δεν σου έβγαλε refresh_tokens, θα το προσθέσουμε μετά ---



def downgrade() -> None:
    op.drop_index("ix_users_role", table_name="users")
    op.drop_column("users", "role")
