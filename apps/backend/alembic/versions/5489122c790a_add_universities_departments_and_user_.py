"""add_universities_departments_and_user_program

Revision ID: 5489122c790a
Revises: dac068f5b93c
Create Date: 2026-02-24 14:25:48.631936

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers
revision = "5489122c790a"
down_revision = "dac068f5b93c"
branch_labels = None
depends_on = None


def upgrade():
    # 1️⃣ Universities
    op.create_table(
        "universities",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(), nullable=False, unique=True),
        sa.Column("name", sa.String(), nullable=False),
    )

    # 2️⃣ Departments
    op.create_table(
        "departments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("university_id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(
            ["university_id"],
            ["universities.id"],
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("university_id", "code", name="uq_department_university_code"),
    )

    # 3️⃣ Add department_id to programs
    op.add_column(
        "programs",
        sa.Column("department_id", sa.Integer(), nullable=True),
    )

    op.create_foreign_key(
        "fk_programs_department_id",
        "programs",
        "departments",
        ["department_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # 4️⃣ Add program_id to users
    op.add_column(
        "users",
        sa.Column("program_id", sa.Integer(), nullable=True),
    )

    op.create_foreign_key(
        "fk_users_program_id",
        "users",
        "programs",
        ["program_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_index("ix_users_program_id", "users", ["program_id"])
    op.create_index("ix_programs_department_id", "programs", ["department_id"])


def downgrade():
    op.drop_index("ix_programs_department_id", table_name="programs")
    op.drop_index("ix_users_program_id", table_name="users")

    op.drop_constraint("fk_users_program_id", "users", type_="foreignkey")
    op.drop_column("users", "program_id")

    op.drop_constraint("fk_programs_department_id", "programs", type_="foreignkey")
    op.drop_column("programs", "department_id")

    op.drop_table("departments")
    op.drop_table("universities")
