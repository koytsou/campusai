# app/services/chat/skills.py
from __future__ import annotations

from typing import Optional, List, Tuple

from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.models.course import Course
from app.models.skill import Skill
from app.models.course_skill import CourseSkill


def build_skill_graph_block(
    db: Session,
    course_id: Optional[int],
    program_id: Optional[int],
    *,
    max_course_skills: int = 12,
    max_program_skills: int = 16,
) -> str:
    """
    Επιστρέφει block τύπου:

    SKILL_GRAPH:
    - Course CS101:
      - loops (Loops) weight=0.60 level=intro
      - variables (Variables) weight=0.40 level=intro
    - Program top skills:
      - programming_fundamentals (...) total_weight=...

    Αν δεν υπάρχει τίποτα, επιστρέφει "".
    """

    parts: List[str] = ["SKILL_GRAPH:"]

    # -----------------------
    # A) Course-level skills
    # -----------------------
    if course_id:
        course = db.query(Course).filter(Course.id == course_id).first()
        course_label = course.code if course else f"COURSE#{course_id}"

        rows: List[Tuple[CourseSkill, Skill]] = (
            db.query(CourseSkill, Skill)
            .join(Skill, Skill.id == CourseSkill.skill_id)
            .filter(CourseSkill.course_id == course_id)
            .order_by(CourseSkill.weight.desc(), Skill.slug.asc())
            .limit(max_course_skills)
            .all()
        )

        if rows:
            parts.append(f"- Course {course_label}:")
            for cs, sk in rows:
                lvl = cs.level or "-"
                parts.append(f"  - {sk.slug} ({sk.name}) weight={float(cs.weight):.2f} level={lvl}")

    # -----------------------
    # B) Program-level skills
    # (aggregate weights across program courses)
    # -----------------------
    if program_id:
        # aggregate: sum weights per skill across all courses in program
        agg = (
            db.query(
                Skill.slug,
                Skill.name,
                func.sum(CourseSkill.weight).label("w_sum"),
            )
            .join(CourseSkill, CourseSkill.skill_id == Skill.id)
            .join(Course, Course.id == CourseSkill.course_id)
            .filter(Course.program_id == program_id)
            .group_by(Skill.slug, Skill.name)
            .order_by(text("w_sum DESC"), Skill.slug.asc())
            .limit(max_program_skills)
            .all()
        )

        if agg:
            parts.append("- Program top skills:")
            for slug, name, w_sum in agg:
                parts.append(f"  - {slug} ({name}) total_weight={float(w_sum or 0.0):.2f}")

    # αν δεν πρόσθεσε τίποτα πέρα από τον τίτλο, γύρνα ""
    if len(parts) == 1:
        return ""

    return "\n".join(parts) + "\n"