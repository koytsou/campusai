"""create skills and course_skills

Revision ID: b41ed73dd2a9
Revises: e4af3a15f90b
Create Date: 2026-03-04 18:01:26.258903

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'b41ed73dd2a9'
down_revision: Union[str, Sequence[str], None] = 'e4af3a15f90b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # -----------------------
    # skills
    # -----------------------
    op.create_table(
        "skills",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("slug", sa.String(), nullable=False),
        sa.Column("category", sa.String(), nullable=True),
        sa.Column(
            "aliases",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("description", sa.Text(), nullable=True),
    )

    op.create_index("ix_skills_id", "skills", ["id"])
    op.create_index("ix_skills_slug", "skills", ["slug"])
    op.create_unique_constraint("uq_skills_slug", "skills", ["slug"])  # slug unique

    # -----------------------
    # course_skills
    # -----------------------
    op.create_table(
        "course_skills",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "course_id",
            sa.Integer(),
            sa.ForeignKey("courses.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "skill_id",
            sa.Integer(),
            sa.ForeignKey("skills.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("weight", sa.Float(), nullable=False, server_default=sa.text("0.2")),
        sa.Column("level", sa.String(), nullable=True),
    )

    op.create_index("ix_course_skills_id", "course_skills", ["id"])
    op.create_index("ix_course_skills_course_id", "course_skills", ["course_id"])
    op.create_index("ix_course_skills_skill_id", "course_skills", ["skill_id"])
    op.create_unique_constraint(
        "uq_course_skills_course_id_skill_id",
        "course_skills",
        ["course_id", "skill_id"],
    )  # (course_id, skill_id) unique


def downgrade() -> None:
    op.drop_constraint(
        "uq_course_skills_course_id_skill_id",
        "course_skills",
        type_="unique",
    )
    op.drop_index("ix_course_skills_skill_id", table_name="course_skills")
    op.drop_index("ix_course_skills_course_id", table_name="course_skills")
    op.drop_index("ix_course_skills_id", table_name="course_skills")
    op.drop_table("course_skills")

    op.drop_constraint("uq_skills_slug", "skills", type_="unique")
    op.drop_index("ix_skills_slug", table_name="skills")
    op.drop_index("ix_skills_id", table_name="skills")
    op.drop_table("skills")