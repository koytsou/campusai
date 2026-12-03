# app/services/chat/deterministic.py
from typing import Optional, List
from collections import defaultdict

from sqlalchemy.orm import Session
from sqlalchemy import func, or_

from app.models.user import User
from app.models.program import Program
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.department import Department
from app.models.university import University
from app.models.prerequisite import Prerequisite
from app.models.quiz import Quiz, QuizAttempt, QuizQuestion
from app.models.document import Document
from app.models.course_skill import CourseSkill
from app.models.skill import Skill

from app.services.chat.state import ChatIntent

from app.services.career.roles import CAREER_ROLES, ROLE_ALIASES
from app.services.career.profile import build_student_skill_profile
from app.services.career.align import rank_roles_for_student

import re
import unicodedata

CAREER_ROLE_IDS = {
    "backend_developer": 1,
    "network_engineer": 2,
    "data_analyst": 3,
}

CAREER_ROLE_BY_ID = {v: k for k, v in CAREER_ROLE_IDS.items()}

NO_INFO = "Δεν υπάρχει αρκετή πληροφορία στα διαθέσιμα δεδομένα."

SKILL_LABELS = {
    "programming_fundamentals": "βασικό προγραμματισμό",
    "data_structures": "δομές δεδομένων",
    "databases_sql": "βάσεις δεδομένων και SQL",
    "apis_http": "APIs και HTTP",
    "networking_basics": "δίκτυα",
    "tcp_ip": "TCP/IP",
    "routing_switching": "δρομολόγηση και switching",
    "statistics_basics": "στατιστική",
    "data_visualization": "οπτικοποίηση δεδομένων",
    "computer_architecture": "αρχιτεκτονική υπολογιστών",
    "operating_systems": "λειτουργικά συστήματα",
    "web_development": "ανάπτυξη web εφαρμογών",
    "frontend_react": "React και frontend ανάπτυξη",
    "software_engineering": "μηχανική λογισμικού",
    "algorithms": "αλγορίθμους",
    "object_oriented_programming": "αντικειμενοστραφή προγραμματισμό",
    "artificial_intelligence": "τεχνητή νοημοσύνη",
    "information_security": "ασφάλεια πληροφοριών",
}


def _humanize_skill_slug(skill_slug: str) -> str:
    return SKILL_LABELS.get(skill_slug, skill_slug.replace("_", " "))


def _is_recommendation_worthy_skill(skill_slug: str) -> bool:
    if not skill_slug:
        return False

    bad_prefixes = [
        "μαθημα_",
        "καλως_ηρθατε",
        "στοχοι_",
        "παρουσιαση_",
        "τι_ειναι_",
        "παραδειγμα_",
    ]

    bad_exact = {
        "college_profile",
    }

    if skill_slug in bad_exact:
        return False

    if any(skill_slug.startswith(p) for p in bad_prefixes):
        return False

    if skill_slug.count("_") >= 5:
        return False

    return True


def _normalize_pref_text(text: str) -> str:
    text = (text or "").strip().lower()
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    text = " ".join(text.split())
    return text


def _extract_recommendation_preferences(question: str) -> dict:
    q = _normalize_pref_text(question)

    topic_skill_map = {
        "backend": [
            "software_engineering",
            "databases_sql",
            "object_oriented_programming",
            "operating_systems",
        ],
        "web": ["web_development", "frontend_react", "apis_http"],
        "react": ["frontend_react", "web_development"],
        "database": ["databases_sql"],
        "databases": ["databases_sql"],
        "sql": ["databases_sql"],
        "ai": ["artificial_intelligence", "algorithms", "statistics_basics"],
        "τεχνητη νοημοσυνη": ["artificial_intelligence", "algorithms", "statistics_basics"],
        "network": ["networking_basics", "tcp_ip", "routing_switching"],
        "networks": ["networking_basics", "tcp_ip", "routing_switching"],
        "δικτυ": ["networking_basics", "tcp_ip", "routing_switching"],
        "security": ["information_security", "networking_basics"],
        "ασφαλ": ["information_security"],
        "systems": ["operating_systems", "computer_architecture"],
        "λειτουργικ": ["operating_systems"],
        "algorithms": ["algorithms"],
        "αλγοριθ": ["algorithms"],
        "oop": ["object_oriented_programming"],
        "object oriented": ["object_oriented_programming"],
    }

    preferred_skills = []
    for key, skills in topic_skill_map.items():
        if key in q:
            preferred_skills.extend(skills)

    preferred_skills = list(dict.fromkeys(preferred_skills))

    wants_easy = any(k in q for k in [
        "ευκολ",
        "πιο ευκολ",
        "easy",
        "ευκολα μαθηματα",
        "οχι κατι δυσκολο",
        "οχι δυσκολο",
    ])

    wants_hard = any(k in q for k in [
        "δυσκολ",
        "πιο δυσκολ",
        "challenging",
        "hard",
        "πιο απαιτητικ",
    ])

    excluded_skills: list[str] = []

    negative_map = {
        "οχι web": ["web_development", "frontend_react"],
        "οχι react": ["frontend_react"],
        "οχι frontend": ["frontend_react", "web_development"],
        "χωρις react": ["frontend_react"],
        "χωρις web": ["web_development", "frontend_react"],
        "οχι backend": ["software_engineering", "databases_sql", "object_oriented_programming", "operating_systems"],
        "οχι δικτυα": ["networking_basics", "tcp_ip", "routing_switching"],
        "χωρις δικτυα": ["networking_basics", "tcp_ip", "routing_switching"],
        "οχι ασφαλ": ["information_security"],
        "χωρις ασφαλ": ["information_security"],
        "οχι ai": ["artificial_intelligence", "algorithms", "statistics_basics"],
        "χωρις ai": ["artificial_intelligence", "algorithms", "statistics_basics"],
        "χωρις μαθηματικ": ["statistics_basics"],
        "οχι πολλα μαθηματικ": ["statistics_basics"],
        "χωρις πολλα μαθηματικα": ["statistics_basics"],
        "χωρις πολλα μαθηματικ": ["statistics_basics"],
        "χωρις πολλα maths": ["statistics_basics"],
        "χωρις πολλα math": ["statistics_basics"],
        "οχι πολλα μαθηματικα": ["statistics_basics"],
    }

    for key, skills in negative_map.items():
        if key in q:
            excluded_skills.extend(skills)

    excluded_skills = list(dict.fromkeys(excluded_skills))

    return {
        "preferred_skills": preferred_skills,
        "excluded_skills": excluded_skills,
        "wants_easy": wants_easy,
        "wants_hard": wants_hard,
    }


def _get_program_courses(db: Session, program_id: int) -> List[Course]:
    return (
        db.query(Course)
        .filter(Course.program_id == program_id)
        .order_by(Course.semester.asc(), Course.code.asc())
        .all()
    )


def _get_passed_course_ids(db: Session, user_id: int) -> set[int]:
    rows = (
        db.query(Enrollment.course_id)
        .filter(Enrollment.user_id == user_id, Enrollment.status == "passed")
        .all()
    )
    return {r[0] for r in rows}


def _get_latest_enrollment(db: Session, user_id: int, course_id: int) -> Optional[Enrollment]:
    return (
        db.query(Enrollment)
        .filter(
            Enrollment.user_id == user_id,
            Enrollment.course_id == course_id,
        )
        .order_by(Enrollment.id.desc())
        .first()
    )


def _extract_semester_from_question(question: str) -> Optional[int]:
    q = (question or "").lower()

    mapping = [
        (["1ο εξάμηνο", "1ο εξαμηνο", "πρώτο εξάμηνο", "πρωτο εξαμηνο"], 1),
        (["2ο εξάμηνο", "2ο εξαμηνο", "δεύτερο εξάμηνο", "δευτερο εξαμηνο"], 2),
        (["3ο εξάμηνο", "3ο εξαμηνο", "τρίτο εξάμηνο", "τριτο εξαμηνο"], 3),
        (["4ο εξάμηνο", "4ο εξαμηνο", "τέταρτο εξάμηνο", "τεταρτο εξαμηνο"], 4),
        (["5ο εξάμηνο", "5ο εξαμηνο", "πέμπτο εξάμηνο", "πεμπτο εξαμηνο"], 5),
        (["6ο εξάμηνο", "6ο εξαμηνο", "έκτο εξάμηνο", "εκτο εξαμηνο"], 6),
        (["7ο εξάμηνο", "7ο εξαμηνο", "έβδομο εξάμηνο", "εβδομο εξαμηνο"], 7),
        (["8ο εξάμηνο", "8ο εξαμηνο", "όγδοο εξάμηνο", "ογδοο εξαμηνο"], 8),
    ]

    for keys, value in mapping:
        if any(k in q for k in keys):
            return value

    m = re.search(r"semester\s+(\d+)", q)
    if m:
        try:
            return int(m.group(1))
        except Exception:
            return None

    return None


def _avg_official_grade_by_course(db: Session, course_id: int) -> Optional[float]:
    rows = (
        db.query(Enrollment.grade)
        .filter(
            Enrollment.course_id == course_id,
            Enrollment.status == "passed",
            Enrollment.grade.isnot(None),
        )
        .all()
    )
    vals = [float(r[0]) for r in rows if r[0] is not None]
    if not vals:
        return None
    return sum(vals) / len(vals)


def _course_official_stats(db: Session, course_id: int) -> tuple[Optional[float], Optional[float], int]:
    rows = (
        db.query(Enrollment.status, Enrollment.grade)
        .filter(Enrollment.course_id == course_id)
        .all()
    )

    if not rows:
        return None, None, 0

    relevant = []
    failed = 0

    for status, grade in rows:
        s = (status or "").strip().lower()
        if s in {"passed", "failed"}:
            relevant.append((s, grade))
            if s == "failed":
                failed += 1

    if not relevant:
        return None, None, 0

    fail_rate = failed / len(relevant)

    grades = [float(g) for s, g in relevant if s == "passed" and g is not None]
    avg_grade = (sum(grades) / len(grades)) if grades else None

    return fail_rate, avg_grade, len(relevant)


def _avg_quiz_score_by_course(db: Session, course_id: int) -> Optional[float]:
    rows = (
        db.query(QuizAttempt.score)
        .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .filter(Quiz.course_id == course_id)
        .all()
    )
    vals = [float(r[0]) for r in rows if r[0] is not None]
    if not vals:
        return None
    return sum(vals) / len(vals)


def _normalize_topic_query(text: str) -> str:
    q = (text or "").strip().lower()

    replacements = {
        "σχετικά με": "",
        "σχετικα με": "",
        "που έχουν σχέση με": "",
        "που εχουν σχεση με": "",
        "που έχουν": "",
        "που εχουν": "",
        "ποια είναι": "",
        "ποια ειναι": "",
        "τι είναι": "",
        "τι ειναι": "",
        "ποια μαθηματα": "",
        "μαθήματα": "",
        "μαθηματα": "",
        "courses": "",
        "course": "",
        ";": "",
        "?": "",
    }

    for k, v in replacements.items():
        q = q.replace(k, v)

    q = " ".join(q.split())
    return q


def render_program_courses(db: Session, program_id: int) -> str:
    program = db.query(Program).filter(Program.id == program_id).first()
    if not program:
        return NO_INFO

    courses = _get_program_courses(db, program_id)
    if not courses:
        return NO_INFO

    lines = [f"### {program.code} — {program.title}"]
    for c in courses:
        lines.append(f"* **{c.code}** — {c.title} *(Εξ. {c.semester}, {c.ects} ECTS)*")
    return "\n".join(lines)


def render_semester_courses(db: Session, program_id: int, question: str) -> str:
    program = db.query(Program).filter(Program.id == program_id).first()
    if not program:
        return NO_INFO

    semester = _extract_semester_from_question(question)
    if semester is None:
        return "Για ποιο εξάμηνο εννοείς; (π.χ. 1ο εξάμηνο)"

    courses = (
        db.query(Course)
        .filter(Course.program_id == program_id, Course.semester == semester)
        .order_by(Course.code.asc())
        .all()
    )

    if not courses:
        return f"Δεν βρέθηκαν μαθήματα για το εξάμηνο {semester}."

    lines = [f"### Μαθήματα {semester}ου Εξαμήνου — {program.code}"]
    for c in courses:
        lines.append(f"* **{c.code}** — {c.title} *({c.ects} ECTS)*")
    return "\n".join(lines)


def render_passed_courses(db: Session, user_id: int, program_id: Optional[int] = None) -> str:
    q = (
        db.query(Enrollment, Course)
        .join(Course, Course.id == Enrollment.course_id)
        .filter(Enrollment.user_id == user_id)
        .order_by(Enrollment.course_id.asc(), Enrollment.id.desc())
    )

    if program_id is not None:
        q = q.filter(Course.program_id == program_id)

    rows = q.all()
    if not rows:
        return "Δεν έχεις περάσει κανένα μάθημα ακόμη."

    latest_by_course: dict[int, tuple[Enrollment, Course]] = {}
    for enr, course in rows:
        if course.id not in latest_by_course:
            latest_by_course[course.id] = (enr, course)

    passed = [
        (enr, course)
        for enr, course in latest_by_course.values()
        if (enr.status or "").strip().lower() == "passed"
    ]

    passed.sort(key=lambda x: (x[1].semester, x[1].code))

    if not passed:
        return "Δεν έχεις περάσει κανένα μάθημα ακόμη."

    lines = ["### Περασμένα Μαθήματα"]
    for enr, course in passed:
        if enr.grade is not None:
            lines.append(f"* **{course.code}** — {course.title} *(βαθμός {float(enr.grade):.1f}/10)*")
        else:
            lines.append(f"* **{course.code}** — {course.title}")

    return "\n".join(lines)


def render_difficult_courses(db: Session, program_id: int, limit: int = 5) -> str:
    program = db.query(Program).filter(Program.id == program_id).first()
    if not program:
        return NO_INFO

    courses = (
        db.query(Course)
        .filter(Course.program_id == program_id)
        .order_by(Course.semester.asc(), Course.code.asc())
        .all()
    )
    if not courses:
        return NO_INFO

    official_rows = []
    quiz_rows = []

    for c in courses:
        fail_rate, avg_grade, n = _course_official_stats(db, c.id)

        if fail_rate is not None:
            difficulty_score = (fail_rate * 10.0) + (10.0 - (avg_grade or 5.0))
            official_rows.append((difficulty_score, c, fail_rate, avg_grade, n))
            continue

        quiz_avg = _avg_quiz_score_by_course(db, c.id)
        if quiz_avg is not None and quiz_avg < 50:
            difficulty_score = 50.0 - quiz_avg
            quiz_rows.append((difficulty_score, c, quiz_avg))

    official_rows.sort(key=lambda x: (-x[0], x[1].semester, x[1].code))
    quiz_rows.sort(key=lambda x: (-x[0], x[1].semester, x[1].code))

    lines = ["Τα πιο απαιτητικά μαθήματα φαίνονται να είναι:"]

    count = 0
    for _, c, fail_rate, avg_grade, _ in official_rows:
        if count >= limit:
            break
        if avg_grade is not None:
            lines.append(
                f"- {c.code}: {c.title} (ποσοστό αποτυχίας ~ {int(round((fail_rate or 0) * 100))}%, "
                f"μέσος τελικός βαθμός ~ {avg_grade:.1f}/10)"
            )
        else:
            lines.append(
                f"- {c.code}: {c.title} (ποσοστό αποτυχίας ~ {int(round((fail_rate or 0) * 100))}%)"
            )
        count += 1

    for _, c, quiz_avg in quiz_rows:
        if count >= limit:
            break
        lines.append(
            f"- {c.code}: {c.title} (χαμηλό μέσο quiz score ~ {quiz_avg:.0f}%)"
        )
        count += 1

    if count == 0:
        return "Δεν υπάρχουν ακόμη αρκετά δεδομένα για να εκτιμήσω ποια μαθήματα είναι πιο δύσκολα."

    return "\n".join(lines)


def _explain_course_fit(
    student_profile: dict[str, float],
    course_skills: list[tuple[str, float]],
    preferred_skills: list[str] | None = None,
    excluded_skills: list[str] | None = None,
    wants_easy: bool = False,
    wants_hard: bool = False,
    fail_rate: float | None = None,
) -> str:
    preferred_skills = preferred_skills or []
    excluded_skills = excluded_skills or []

    filtered_skills = [
        (slug, weight)
        for slug, weight in course_skills
        if _is_recommendation_worthy_skill(slug)
    ]

    matched_preferences = [slug for slug, _ in filtered_skills if slug in preferred_skills]
    avoided_constraints = [slug for slug, _ in filtered_skills if slug in excluded_skills]

    if excluded_skills and not avoided_constraints and matched_preferences:
        return (
            f"επειδή σχετίζεται με "
            f"{', '.join(_humanize_skill_slug(s) for s in matched_preferences[:2])} "
            f"και δεν συγκρούεται με αυτό που θέλεις να αποφύγεις"
        )

    if matched_preferences:
        return (
            f"επειδή σχετίζεται με "
            f"{', '.join(_humanize_skill_slug(s) for s in matched_preferences[:2])}"
        )

    strong = []
    weak = []

    for skill_slug, weight in filtered_skills:
        val = student_profile.get(skill_slug, 0.0)

        if val >= 0.6:
            strong.append(skill_slug)
        elif val <= 0.3:
            weak.append(skill_slug)

    if wants_easy and fail_rate is not None and fail_rate < 0.35:
        return "επειδή φαίνεται σχετικά πιο βατό σε σχέση με άλλα διαθέσιμα μαθήματα"

    if wants_hard and fail_rate is not None and fail_rate >= 0.35:
        return "επειδή είναι πιο απαιτητικό και μπορεί να σε εξελίξει περισσότερο"

    if strong:
        return (
            f"επειδή έχεις ήδη καλή βάση σε "
            f"{', '.join(_humanize_skill_slug(s) for s in strong[:2])}"
        )

    if weak:
        return (
            f"για να ενισχύσεις "
            f"{', '.join(_humanize_skill_slug(s) for s in weak[:2])}"
        )

    return "ταιριάζει με το γενικό σου προφίλ"


def render_next_course_recommendations(
    db: Session,
    user_id: int,
    program_id: int,
    question: str = "",
    limit: int = 5,
) -> str:
    courses = _get_program_courses(db, program_id)
    if not courses:
        return NO_INFO

    prefs = _extract_recommendation_preferences(question)
    preferred_skills = prefs["preferred_skills"]
    excluded_skills = prefs["excluded_skills"]
    wants_easy = prefs["wants_easy"]
    wants_hard = prefs["wants_hard"]

    student_profile = build_student_skill_profile(db, user_id, include_quiz_bonus=True)

    passed_ids = {
        r[0]
        for r in db.query(Enrollment.course_id)
        .filter(Enrollment.user_id == user_id, Enrollment.status == "passed")
        .all()
    }

    active_ids = {
        r[0]
        for r in db.query(Enrollment.course_id)
        .filter(Enrollment.user_id == user_id, Enrollment.status.in_(["enrolled", "in_progress"]))
        .all()
    }

    passed_courses = (
        db.query(Course)
        .join(Enrollment, Enrollment.course_id == Course.id)
        .filter(Enrollment.user_id == user_id, Enrollment.status == "passed")
        .all()
    )

    if passed_courses:
        current_semester = int(sum(c.semester or 1 for c in passed_courses) / len(passed_courses))
    else:
        current_semester = 1

    scored = []

    for c in courses:
        if c.id in passed_ids or c.id in active_ids:
            continue

        prereq_ids = [
            r[0]
            for r in db.query(Prerequisite.prereq_course_id)
            .filter(Prerequisite.course_id == c.id)
            .all()
        ]

        if any(pid not in passed_ids for pid in prereq_ids):
            continue

        score = 0.0

        if c.semester is not None:
            score += max(0, 10 - abs(c.semester - current_semester) * 2)

        fail_rate, avg_grade, _ = _course_official_stats(db, c.id)
        if fail_rate is not None:
            score -= fail_rate * 10

        quiz_avg = _avg_quiz_score_by_course(db, c.id)
        if quiz_avg is not None:
            score += quiz_avg / 10

        if c.semester == current_semester:
            score += 3

        skill_rows = (
            db.query(Skill.slug, CourseSkill.weight)
            .join(CourseSkill, CourseSkill.skill_id == Skill.id)
            .filter(CourseSkill.course_id == c.id)
            .all()
        )

        course_skills = [
            (r[0], float(r[1] or 0.0))
            for r in skill_rows
            if _is_recommendation_worthy_skill(r[0])
        ]

        excluded_overlap = [skill_slug for skill_slug, _ in course_skills if skill_slug in excluded_skills]

        # Αν ο χρήστης έδωσε ρητό "όχι/χωρίς", κόψε τελείως μαθήματα που συγκρούονται
        if excluded_skills and excluded_overlap:
            continue

        q_lower = _normalize_pref_text(question)

        if preferred_skills and course_skills:
            backend_core = {
                "software_engineering",
                "databases_sql",
                "object_oriented_programming",
                "operating_systems",
            }
            web_core = {
                "web_development",
                "frontend_react",
            }
            ai_core = {
                "artificial_intelligence",
                "algorithms",
                "statistics_basics",
            }

            pref_bonus = 0.0

            for skill_slug, weight in course_skills:
                if skill_slug in preferred_skills:
                    bonus = 6.0 * weight

                    if "backend" in q_lower and skill_slug in backend_core:
                        bonus += 4.0
                    if "web" in q_lower and skill_slug in web_core:
                        bonus += 3.0
                    if ("ai" in q_lower or "τεχνητη νοημοσυνη" in q_lower) and skill_slug in ai_core:
                        bonus += 4.0

                    pref_bonus += bonus

            score += pref_bonus

            has_preferred_overlap = any(skill_slug in preferred_skills for skill_slug, _ in course_skills)
            if not has_preferred_overlap:
                score -= 8.0

        if fail_rate is not None:
            if wants_easy:
                score -= fail_rate * 24
            elif wants_hard:
                score += fail_rate * 10

        if wants_easy and avg_grade is not None:
            score += avg_grade * 1.2

        if wants_hard and avg_grade is not None:
            score -= avg_grade * 0.3

        explanation = _explain_course_fit(
            student_profile=student_profile,
            course_skills=course_skills,
            preferred_skills=preferred_skills,
            excluded_skills=excluded_skills,
            wants_easy=wants_easy,
            wants_hard=wants_hard,
            fail_rate=fail_rate,
        )

        scored.append((score, c, explanation))

    if not scored:
        return "Δεν βρήκα διαθέσιμα επόμενα μαθήματα που να μπορείς να πάρεις."

    scored.sort(key=lambda x: (-x[0], x[1].semester, x[1].code))

    if preferred_skills and excluded_skills:
        lines = ["### Προτεινόμενα Μαθήματα", "Βάσει αυτού που θέλεις να ακολουθήσεις και να αποφύγεις:"]
    elif preferred_skills:
        lines = ["### Προτεινόμενα Μαθήματα", "Βάσει του ενδιαφέροντος που έδειξες:"]
    elif wants_easy:
        lines = ["### Προτεινόμενα Μαθήματα", "Πιο βατές επιλογές που μπορείς να πάρεις:"]
    elif wants_hard:
        lines = ["### Προτεινόμενα Μαθήματα", "Πιο απαιτητικές επιλογές που μπορείς να πάρεις:"]
    else:
        lines = ["### Προτεινόμενα Μαθήματα", "Βάσει της προόδου σου:"]

    for score, c, explanation in scored[:limit]:
        lines.append(
            f"* **{c.code}** — {c.title} *(Εξ. {c.semester}, {c.ects} ECTS)*\n  {explanation}"
        )

    return "\n".join(lines)


def render_courses_by_topic(db: Session, program_id: int, question: str, limit: int = 8) -> str:
    program = db.query(Program).filter(Program.id == program_id).first()
    if not program:
        return NO_INFO

    topic_q = _normalize_topic_query(question)
    if not topic_q:
        return "Για ποιο θέμα εννοείς;"

    matched_courses = []

    skill_rows = (
        db.query(Course, Skill, CourseSkill)
        .join(CourseSkill, CourseSkill.course_id == Course.id)
        .join(Skill, Skill.id == CourseSkill.skill_id)
        .filter(Course.program_id == program_id)
        .all()
    )

    seen = set()
    for course, skill, cs in skill_rows:
        blob = " ".join([
            (skill.slug or ""),
            (skill.name or ""),
            " ".join(skill.aliases or []) if isinstance(skill.aliases, list) else "",
        ]).lower()

        if topic_q in blob and course.id not in seen:
            seen.add(course.id)
            matched_courses.append((course, float(cs.weight or 0.0), "skill"))

    if not matched_courses:
        rows = (
            db.query(Course)
            .filter(
                Course.program_id == program_id,
                or_(
                    Course.title.ilike(f"%{topic_q}%"),
                    Course.description.ilike(f"%{topic_q}%"),
                    Course.code.ilike(f"%{topic_q}%"),
                )
            )
            .order_by(Course.semester.asc(), Course.code.asc())
            .all()
        )
        for c in rows:
            matched_courses.append((c, 0.0, "text"))

    if not matched_courses:
        return f"Δεν βρήκα μαθήματα σχετικά με «{topic_q}»."

    matched_courses.sort(key=lambda x: (-x[1], x[0].semester, x[0].code))

    lines = [f"### Μαθήματα για «{topic_q}»"]
    for c, _, _ in matched_courses[:limit]:
        lines.append(f"* **{c.code}** — {c.title} *(Εξ. {c.semester}, {c.ects} ECTS)*")
    return "\n".join(lines)


def render_related_courses(db: Session, user: User, question: str) -> str:
    q = (question or "").lower()

    topic = None
    markers = ["σχετικά με", "σχετικα με", "related to", "πάνω σε", "πανω σε"]
    for m in markers:
        if m in q:
            topic = q.split(m, 1)[1].strip(" ;:.?!")
            break

    if not topic:
        return "Για ποιο θέμα εννοείς;"

    if not getattr(user, "program_id", None):
        return "Δεν έχεις συνδεδεμένο πρόγραμμα."

    courses = (
        db.query(Course)
        .filter(Course.program_id == user.program_id)
        .order_by(Course.semester.asc(), Course.code.asc())
        .all()
    )

    if not courses:
        return NO_INFO

    topic_norm = topic.lower()
    matched = []

    for c in courses:
        hay = " ".join([
            c.code or "",
            c.title or "",
            c.description or "",
        ]).lower()

        if topic_norm in hay:
            matched.append(c)

    if not matched:
        return f"Δεν βρήκα μαθήματα σχετικά με «{topic}»."

    lines = [f"Μαθήματα σχετικά με «{topic}»:"]

    for c in matched[:8]:
        lines.append(f"- {c.code}: {c.title} (εξάμηνο {c.semester}, ECTS {c.ects})")

    return "\n".join(lines)


def render_course_overview(db: Session, user: User, course_id: int) -> str:
    course = db.query(Course).filter(Course.id == course_id).first()

    if not course:
        return "Δεν βρέθηκε το μάθημα."

    lines = [f"### {course.code} — {course.title}"]

    if course.semester is not None:
        lines.append(f"* **Εξάμηνο:** {course.semester}")

    if course.ects is not None:
        lines.append(f"* **ECTS:** {course.ects}")

    if course.description:
        lines.append(f"* **Περιγραφή:** {course.description}")

    prereqs = (
        db.query(Course)
        .join(Prerequisite, Prerequisite.prereq_course_id == Course.id)
        .filter(Prerequisite.course_id == course_id)
        .all()
    )

    if prereqs:
        lines.append("**Προαπαιτούμενα:**")
        for p in prereqs:
            lines.append(f"* **{p.code}** — {p.title}")

    enr = _get_latest_enrollment(db, user.id, course_id)

    if enr and enr.grade is not None:
        lines.append(f"* **Ο βαθμός σου:** {float(enr.grade):.1f}/10")

    avg = _avg_official_grade_by_course(db, course_id)
    if avg is not None:
        lines.append(f"* **Μέσος βαθμός:** {avg:.1f}/10")

    skills = (
        db.query(Skill, CourseSkill)
        .join(CourseSkill, CourseSkill.skill_id == Skill.id)
        .filter(CourseSkill.course_id == course_id)
        .order_by(CourseSkill.weight.desc())
        .limit(5)
        .all()
    )

    if skills:
        lines.append("**Skills που καλύπτει:**")
        for s, cs in skills:
            lines.append(f"* {s.name}")

    return "\n".join(lines)

def render_why_course(db: Session, user: User, course_id: int) -> str:
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        return "Δεν βρέθηκε το μάθημα."

    lines = [f"### Ρόλος του **{course.code}** — {course.title}"]

    if course.description:
        lines.append(f"* **Καλύπτει:** {course.description}")

    if course.semester is not None:
        lines.append(f"* Τοποθετείται στο **εξάμηνο {course.semester}** του προγράμματος.")

    prereqs = (
        db.query(Course)
        .join(Prerequisite, Prerequisite.prereq_course_id == Course.id)
        .filter(Prerequisite.course_id == course_id)
        .all()
    )

    if prereqs:
        prereq_labels = ", ".join(f"**{p.code}**" for p in prereqs)
        lines.append(f"* Βασίζεται σε προαπαιτούμενα: {prereq_labels}.")
    else:
        lines.append("* Δεν απαιτεί προαπαιτούμενα — λειτουργεί ως βασικό/εισαγωγικό μάθημα.")

    dependent_courses = (
        db.query(Course)
        .join(Prerequisite, Prerequisite.course_id == Course.id)
        .filter(Prerequisite.prereq_course_id == course_id)
        .order_by(Course.semester.asc(), Course.code.asc())
        .all()
    )

    if dependent_courses:
        dep_labels = ", ".join(f"**{c.code}**" for c in dependent_courses[:5])
        lines.append(f"* Υποστηρίζει επόμενα μαθήματα: {dep_labels}.")

    skills = (
        db.query(Skill, CourseSkill)
        .join(CourseSkill, CourseSkill.skill_id == Skill.id)
        .filter(CourseSkill.course_id == course_id)
        .order_by(CourseSkill.weight.desc())
        .limit(5)
        .all()
    )

    if skills:
        skill_names = ", ".join(s.name for s, _ in skills[:4])
        lines.append(f"* Αναπτύσσει δεξιότητες: {skill_names}.")

    lines.append("* Συμβάλλει στην ακαδημαϊκή βάση και στην προετοιμασία για επόμενα σχετικά αντικείμενα.")

    return "\n".join(lines)



def render_owed_courses(db: Session, user_id: int, program_id: int) -> str:
    courses = _get_program_courses(db, program_id)
    if not courses:
        return NO_INFO

    passed_ids = _get_passed_course_ids(db, user_id)
    missing = [c for c in courses if c.id not in passed_ids]

    if not missing:
        return "Δεν χρωστάς κανένα μάθημα στο πρόγραμμα σου."

    lines = ["### Μαθήματα που Χρωστάς"]
    for c in missing:
        lines.append(f"* **{c.code}** — {c.title} *(Εξ. {c.semester}, {c.ects} ECTS)*")
    return "\n".join(lines)


def _compute_progress_metrics(db: Session, user_id: int, program_id: int):
    program_courses = db.query(Course).filter(Course.program_id == program_id).all()
    total_ects = sum(int(c.ects or 0) for c in program_courses)

    passed = (
        db.query(Enrollment, Course)
        .join(Course, Course.id == Enrollment.course_id)
        .filter(Enrollment.user_id == user_id, Enrollment.status == "passed")
        .all()
    )
    passed_ects = sum(int(c.ects or 0) for _, c in passed)

    grades = [float(e.grade) for e, _ in passed if e.grade is not None]
    gpa = (sum(grades) / len(grades)) if grades else None

    passed_ids = {c.id for _, c in passed}
    remaining = [c for c in program_courses if c.id not in passed_ids]
    pct = (passed_ects / total_ects * 100.0) if total_ects > 0 else 0.0

    return {
        "total_ects": total_ects,
        "passed_ects": passed_ects,
        "pct": pct,
        "gpa": gpa,
        "remaining_count": len(remaining),
    }


def render_progress(db: Session, user_id: int, program_id: int) -> str:
    program = db.query(Program).filter(Program.id == program_id).first()
    if not program:
        return NO_INFO

    m = _compute_progress_metrics(db, user_id, program_id)
    gpa_str = "-" if m["gpa"] is None else f"{m['gpa']:.2f}"
    return (
        f"### Πρόοδος στο {program.code} — {program.title}\n"
        f"* **ECTS:** {m['passed_ects']}/{m['total_ects']} ({m['pct']:.0f}%)\n"
        f"* **GPA:** {gpa_str}\n"
        f"* **Μαθήματα που απομένουν:** {m['remaining_count']}"
    )


def render_my_department(db: Session, user: User) -> str:
    program_id = getattr(user, "program_id", None)
    if not program_id:
        return "Δεν έχεις συνδεδεμένο πρόγραμμα."

    prog = db.query(Program).filter(Program.id == program_id).first()
    if not prog or not getattr(prog, "department_id", None):
        return "Το πρόγραμμά σου δεν έχει συνδεδεμένο τμήμα."

    dept = db.query(Department).filter(Department.id == prog.department_id).first()
    if not dept:
        return "Δεν βρέθηκε το τμήμα του προγράμματός σου."

    return f"Ανήκεις στο τμήμα {dept.name}."


def render_list_departments(db: Session) -> str:
    departments = db.query(Department).order_by(Department.name.asc()).all()
    if not departments:
        return "Δεν υπάρχουν καταχωρημένα τμήματα."
    names = "\n".join([f"- {d.name}" for d in departments])
    return f"Τα διαθέσιμα τμήματα είναι:\n{names}"


def render_department_of_program(db: Session, program_id: int) -> str:
    prog = db.query(Program).filter(Program.id == program_id).first()
    if not prog:
        return "Δεν βρέθηκε πρόγραμμα."

    if not getattr(prog, "department_id", None):
        return "Το πρόγραμμα δεν έχει συνδεδεμένο τμήμα."

    dept = db.query(Department).filter(Department.id == prog.department_id).first()
    if not dept:
        return "Δεν βρέθηκε το τμήμα του προγράμματος."

    return f"Το {prog.code} ανήκει στο τμήμα {dept.name}."


def render_university(db: Session, user: User, question: str) -> str:
    q = (question or "").lower()

    if "σε ποιο" in q:
        program_id = getattr(user, "program_id", None)
        if not program_id:
            return "Δεν έχεις συνδεδεμένο πρόγραμμα."

        program = db.query(Program).filter(Program.id == program_id).first()
        if not program or not getattr(program, "department_id", None):
            return "Το πρόγραμμά σου δεν έχει συνδεδεμένο τμήμα."

        dept = db.query(Department).filter(Department.id == program.department_id).first()
        if not dept:
            return "Το πρόγραμμά σου δεν έχει συνδεδεμένο τμήμα."

        uni = db.query(University).filter(University.id == dept.university_id).first()
        if not uni:
            return f"Ανήκεις στο τμήμα {dept.name}, αλλά δεν βρέθηκε πανεπιστήμιο για αυτό το τμήμα."

        return f"Ανήκεις στο {uni.name}, στο τμήμα {dept.name}."

    universities = db.query(University).order_by(University.name.asc()).all()
    if not universities:
        return "Δεν υπάρχουν καταχωρημένα πανεπιστήμια."
    names = "\n".join([f"- {u.name}" for u in universities])
    return f"Τα διαθέσιμα πανεπιστήμια είναι:\n{names}"


def render_course_grade(db: Session, user_id: int, course_id: Optional[int]) -> str:
    if not course_id:
        return "Για ποιο μάθημα εννοείς; (π.χ. CS101)"

    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        return NO_INFO

    enr = _get_latest_enrollment(db, user_id, course_id)

    if not enr:
        return f"Δεν υπάρχει καταχωρημένη εγγραφή σου για το {course.code}."

    status = (enr.status or "").strip().lower()

    if enr.grade is None:
        if status == "passed":
            return f"Έχεις περάσει το {course.code}, αλλά δεν υπάρχει καταχωρημένος τελικός βαθμός."
        if status in {"enrolled", "in_progress"}:
            return f"Δεν υπάρχει ακόμη τελικός βαθμός για το {course.code}."
        return f"Δεν υπάρχει καταχωρημένος τελικός βαθμός για το {course.code}."

    grade = float(enr.grade)

    if status == "passed":
        return f"Ο τελικός βαθμός σου στο **{course.code}** είναι **{grade:.1f}/10**."
    return f"Ο καταχωρημένος βαθμός σου στο **{course.code}** είναι **{grade:.1f}/10**."


def render_course_grade_explanation(db: Session, user_id: int, course_id: Optional[int]) -> str:
    if not course_id:
        return "Για ποιο μάθημα εννοείς; (π.χ. CS101)"

    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        return NO_INFO

    enr = _get_latest_enrollment(db, user_id, course_id)

    if not enr or enr.grade is None:
        return f"Δεν υπάρχει καταχωρημένος τελικός βαθμός για το {course.code}."

    return (
        "Ο βαθμός αυτός προέρχεται από την καταχώρηση του μαθήματος στο προφίλ σου "
        "(τελικός βαθμός μαθήματος) και όχι από quiz ή εκτίμηση δεξιοτήτων."
    )
def render_course_difficulty(db: Session, user_id: int, course_id: Optional[int]) -> str:
    if not course_id:
        return "Για ποιο μάθημα εννοείς; (π.χ. CS101)"

    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        return NO_INFO

    fail_rate, avg_grade, n = _course_official_stats(db, course_id)
    quiz_avg = _avg_quiz_score_by_course(db, course_id)

    user_attempts = (
        db.query(QuizAttempt.score)
        .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .filter(
            QuizAttempt.user_id == user_id,
            Quiz.course_id == course_id,
        )
        .order_by(QuizAttempt.id.desc())
        .limit(12)
        .all()
    )
    user_scores = [float(r[0]) for r in user_attempts if r[0] is not None]
    user_avg = (sum(user_scores) / len(user_scores)) if user_scores else None

    lines = [f"### Δυσκολία — **{course.code}** {course.title}"]

    if fail_rate is not None:
        if fail_rate >= 0.50:
            label = "δύσκολο"
        elif fail_rate >= 0.25:
            label = "μέτριας δυσκολίας"
        else:
            label = "σχετικά βατό"

        lines.append(f"* **Συνολική εικόνα:** {label}")
        lines.append(f"* **Ποσοστό αποτυχίας:** ~{int(round(fail_rate * 100))}%")

        if avg_grade is not None:
            lines.append(f"* **Μέσος τελικός βαθμός:** ~{avg_grade:.1f}/10")

        if n:
            lines.append(f"* **Δείγμα εγγραφών:** {n}")

    elif quiz_avg is not None:
        if quiz_avg >= 70:
            label = "σχετικά εύκολο"
        elif quiz_avg >= 40:
            label = "μέτριας δυσκολίας"
        else:
            label = "δύσκολο"

        lines.append(f"* **Συνολική εικόνα:** {label} *(από quiz δεδομένα)*")
        lines.append(f"* **Μέσο quiz score:** ~{quiz_avg:.0f}%")

    else:
        return f"Δεν υπάρχουν ακόμη αρκετά δεδομένα για να εκτιμήσω τη δυσκολία του **{course.code}**."

    if user_avg is not None:
        if user_avg >= 70:
            user_view = "φαίνεται διαχειρίσιμο μέχρι τώρα"
        elif user_avg >= 40:
            user_view = "φαίνεται μέτριας δυσκολίας μέχρι τώρα"
        else:
            user_view = "φαίνεται αρκετά απαιτητικό μέχρι τώρα"

        lines.append(f"* **Η δική σου επίδοση:** ~{user_avg:.0f}% — {user_view}.")

    return "\n".join(lines)

def render_study_plan(db: Session, user_id: int, course_id: int) -> str:
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        return NO_INFO

    attempts = (
        db.query(QuizAttempt)
        .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .filter(
            QuizAttempt.user_id == user_id,
            Quiz.course_id == course_id,
        )
        .order_by(QuizAttempt.id.desc())
        .limit(10)
        .all()
    )

    if not attempts:
        return (
            f"Δεν υπάρχουν ακόμη αρκετά δεδομένα για study plan στο {course.code}.\n"
            "Πρώτο βήμα: κάνε ένα quiz για να εντοπίσουμε πού χρειάζεσαι περισσότερη εξάσκηση."
        )

    quiz_ids = list({a.quiz_id for a in attempts})
    questions = (
        db.query(QuizQuestion)
        .filter(QuizQuestion.quiz_id.in_(quiz_ids))
        .all()
    )

    qmap = {q.id: q for q in questions}
    weak_counter = defaultdict(int)

    for attempt in attempts:
        answers = attempt.answers or {}
        for qid_raw, selected in answers.items():
            try:
                qid = int(qid_raw)
            except Exception:
                continue

            q = qmap.get(qid)
            if not q:
                continue

            topic = (q.topic or "").strip()
            if not topic:
                continue

            if str(selected).strip().upper() != str(q.correct_option).strip().upper():
                weak_counter[topic] += 1

    weak_topics = sorted(weak_counter.items(), key=lambda x: (-x[1], x[0]))[:5]

    lines = [f"### Study Plan — **{course.code}**"]

    if weak_topics:
        lines.append("**Topics που χρειάζονται δουλειά:**")
        for topic, n in weak_topics:
            lines.append(f"* **{topic}** *({n} λάθη)*")
    else:
        lines.append("Δεν εντοπίστηκαν σαφή weak topics από τα πρόσφατα attempts.")

    lines.append("**Προτεινόμενο πλάνο:**")
    lines.append("1. Διάβασε ξανά τη θεωρία στα topics όπου κάνεις τα περισσότερα λάθη.")
    lines.append("2. Κάνε πρακτικές ασκήσεις στα ίδια topics.")
    lines.append("3. Κάνε revision quiz για να δεις αν βελτιώθηκες.")

    return "\n".join(lines)


def render_academic_advice(db: Session, user_id: int) -> str:
    rows = (
        db.query(Enrollment, Course)
        .join(Course, Course.id == Enrollment.course_id)
        .filter(
            Enrollment.user_id == user_id,
            Enrollment.status == "passed",
            Enrollment.grade.isnot(None),
        )
        .order_by(Enrollment.grade.desc())
        .limit(5)
        .all()
    )

    lines = ["### Ακαδημαϊκή Συμβουλή"]

    if rows:
        lines.append("**Τα καλύτερα μαθήματά σου:**")
        for enr, course in rows:
            lines.append(f"* **{course.code}** — {course.title} *({float(enr.grade):.1f}/10)*")

    lines.append("**Πιθανές κατευθύνσεις:**")
    lines.append("1. Backend Development")
    lines.append("2. Data / Analytics")
    lines.append("3. Software Engineering")

    return "\n".join(lines)


# -------------------
# Career alignment (DB-only + deterministic formatting)
# -------------------

def _find_role_slug_from_question(q: str) -> str | None:
    ql = (q or "").lower()
    for role, aliases in ROLE_ALIASES.items():
        if any(a in ql for a in aliases):
            return role
    return None


def _extract_role_slug_or_none(question: str) -> str | None:
    return _find_role_slug_from_question(question)


def _top_role_from_profile(db: Session, user_id: int) -> str | None:
    student_profile = build_student_skill_profile(db, user_id, include_quiz_bonus=True)
    if not student_profile:
        return None

    ranked = rank_roles_for_student(student_profile, CAREER_ROLES)
    if not ranked:
        return None

    return ranked[0]["role_slug"]


def _recommend_courses_for_best_role_chat(
    db: Session,
    user_id: int,
    program_id: Optional[int],
    student_profile: dict[str, float],
    role_skills: dict[str, float],
    limit: int = 3,
) -> list[tuple[str, str, float]]:
    """
    Returns [(course_code, course_title, score), ...]
    μόνο για eligible / not-passed courses με course_skills.
    """
    if not program_id:
        return []

    passed_or_active_ids = {
        r[0]
        for r in db.query(Enrollment.course_id)
        .filter(
            Enrollment.user_id == user_id,
            Enrollment.status.in_(["passed", "enrolled", "in_progress"]),
        )
        .all()
    }

    candidate_courses = (
        db.query(Course)
        .filter(Course.program_id == program_id)
        .order_by(Course.semester.asc(), Course.code.asc())
        .all()
    )

    passed_ids = {
        r[0]
        for r in db.query(Enrollment.course_id)
        .filter(Enrollment.user_id == user_id, Enrollment.status == "passed")
        .all()
    }

    out: list[tuple[str, str, float]] = []

    for course in candidate_courses:
        if course.id in passed_or_active_ids:
            continue

        prereq_ids = [
            r[0]
            for r in db.query(Prerequisite.prereq_course_id)
            .filter(Prerequisite.course_id == course.id)
            .all()
        ]
        if any(pid not in passed_ids for pid in prereq_ids):
            continue

        rows = (
            db.query(CourseSkill, Skill)
            .join(Skill, Skill.id == CourseSkill.skill_id)
            .filter(CourseSkill.course_id == course.id)
            .all()
        )
        if not rows:
            continue

        total_weight = 0.0
        total_score = 0.0

        for cs, sk in rows:
            w = float(cs.weight or 0.0)
            if w <= 0:
                continue

            student_val = float(student_profile.get(sk.slug, 0.0))
            role_val = float(role_skills.get(sk.slug, 0.0))
            combined = 0.55 * student_val + 0.45 * role_val

            total_weight += w
            total_score += combined * w

        if total_weight <= 0:
            continue

        score = total_score / total_weight
        out.append((course.code, course.title, score))

    out.sort(key=lambda x: (-x[2], x[0]))
    return out[:limit]


def render_career_alignment(
    db: Session,
    user_id: int,
    question: str,
    forced_role_slug: str | None = None,
) -> str:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        return NO_INFO

    student_profile = build_student_skill_profile(db, user_id, include_quiz_bonus=True)
    if not student_profile:
        return "Δεν υπάρχουν ακόμη αρκετά δεδομένα για να εκτιμήσω ποια κατεύθυνση σου ταιριάζει."

    ranked = rank_roles_for_student(student_profile, CAREER_ROLES)
    if not ranked:
        return "Δεν βρέθηκαν διαθέσιμες επαγγελματικές κατευθύνσεις."

    asked_role = forced_role_slug or _find_role_slug_from_question(question)

    if asked_role:
        selected = next((r for r in ranked if r["role_slug"] == asked_role), None)
        if not selected:
            return "Δεν βρήκα στοιχεία για αυτή την κατεύθυνση."
        role_rows = [selected]
    else:
        role_rows = ranked[:3]

    best_role_slug = role_rows[0]["role_slug"]
    best_role_meta = CAREER_ROLES[best_role_slug]

    suggested_courses = _recommend_courses_for_best_role_chat(
        db=db,
        user_id=user_id,
        program_id=getattr(user, "program_id", None),
        student_profile=student_profile,
        role_skills=best_role_meta.get("skills", {}),
        limit=3,
    )

    lines = []

    if asked_role:
        r = role_rows[0]
        score_pct = int(round(float(r["score"]) * 100))
        lines.append(f"### {r['label']}")
        lines.append(f"Ταιριάζει στο προφίλ σου σε ποσοστό **{score_pct}%**.")

        strong = [x["skill"] for x in r.get("strengths", [])[:3]]
        gaps = [x["skill"] for x in r.get("gaps", [])[:2]]

        if strong:
            lines.append(f"* **Δυνατά σημεία:** {', '.join(strong)}.")
        if gaps:
            lines.append(f"* **Χρειάζεται ενίσχυση:** {', '.join(gaps)}.")
    else:
        lines.append("### Επαγγελματικές Κατευθύνσεις")
        for r in role_rows:
            score_pct = int(round(float(r["score"]) * 100))
            strong = [x["skill"] for x in r.get("strengths", [])[:2]]
            if strong:
                lines.append(f"* **{r['label']}** ({score_pct}%): ξεχωρίζεις σε {', '.join(strong)}.")
            else:
                lines.append(f"* **{r['label']}** ({score_pct}%).")

    if suggested_courses:
        lines.append(f"### Προτεινόμενα Μαθήματα για {best_role_meta['label']}")
        for code, title, score in suggested_courses:
            lines.append(f"* **{code}** — {title} *(συνάφεια {int(round(score * 100))}%)*")
    else:
        lines.append("Δεν βρέθηκαν ακόμη μαθήματα με χαρτογραφημένες δεξιότητες για αυτή την κατεύθυνση.")

    return "\n".join(lines)


# -------------------
# Syllabus (DB-only)
# -------------------

def render_course_syllabus(db: Session, course_id: Optional[int]) -> str:
    if not course_id:
        return "Για ποιο μάθημα εννοείς; (π.χ. CS101)"

    doc = (
        db.query(Document)
        .filter(Document.course_id == course_id)
        .order_by(
            (func.lower(Document.title).like("%syllabus%")).desc(),
            Document.id.desc(),
        )
        .first()
    )

    if not doc or not (doc.content or "").strip():
        return NO_INFO

    return f"{doc.content.strip()}\nDOC[{doc.id}]"


# -------------------
# Attempts (DB-only)
# -------------------

def get_last_attempt_row(db: Session, user_id: int, course_id: Optional[int]):
    q = (
        db.query(
            QuizAttempt.id.label("attempt_id"),
            QuizAttempt.score.label("score"),
            QuizAttempt.quiz_id.label("quiz_id"),
            Quiz.mode.label("quiz_mode"),
            Quiz.difficulty.label("difficulty"),
            Quiz.course_id.label("course_id"),
            Course.code.label("course_code"),
            Course.title.label("course_title"),
        )
        .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .join(Course, Course.id == Quiz.course_id)
        .filter(QuizAttempt.user_id == user_id)
        .order_by(QuizAttempt.id.desc())
    )
    if course_id:
        q = q.filter(Quiz.course_id == course_id)
    return q.first()


def render_last_attempt(db: Session, user_id: int, course_id: Optional[int]) -> str:
    row = get_last_attempt_row(db, user_id, course_id)
    if not row:
        return "Δεν υπάρχουν attempts ακόμη."

    score = "-" if row.score is None else f"{float(row.score):.0f}%"
    course_label = f"{row.course_code} — {row.course_title}"
    mode = row.quiz_mode or "-"
    diff = row.difficulty or "-"
    return (
        f"Το τελευταίο attempt στο **{course_label}**: score **{score}**, "
        f"mode **{mode}**, difficulty **{diff}**."
    )


def render_attempts_table(db: Session, user_id: int, course_id: Optional[int], limit: int = 8) -> str:
    q = (
        db.query(
            QuizAttempt.id.label("attempt_id"),
            QuizAttempt.score.label("score"),
            QuizAttempt.quiz_id.label("quiz_id"),
            Quiz.mode.label("quiz_mode"),
            Quiz.difficulty.label("difficulty"),
            Quiz.course_id.label("course_id"),
            Course.code.label("course_code"),
            Course.title.label("course_title"),
        )
        .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .join(Course, Course.id == Quiz.course_id)
        .filter(QuizAttempt.user_id == user_id)
        .order_by(QuizAttempt.id.desc())
    )
    if course_id:
        q = q.filter(Quiz.course_id == course_id)
    rows = q.limit(limit).all()

    if not rows:
        return "ATTEMPTS:\n- Δεν υπάρχουν attempts ακόμη."

    lines = [
        "ATTEMPTS (latest):",
        "",
        "| Attempt | Course | Score | Mode | Difficulty | Quiz |",
        "|---:|---|---:|---|---|---:|",
    ]
    for r in rows:
        score = "-" if r.score is None else f"{float(r.score):.0f}%"
        course = f"{r.course_code} — {r.course_title}"
        mode = r.quiz_mode or "-"
        diff = r.difficulty or "-"
        lines.append(f"| {r.attempt_id} | {course} | {score} | {mode} | {diff} | {r.quiz_id} |")
    return "\n".join(lines)


def render_strengths(db: Session, user_id: int, course_id: Optional[int] = None, limit: int = 20) -> str:
    """
    Βγάζει strengths από attempts (scores) — DB-only, χωρίς LLM.
    Αν δεν υπάρχουν attempts: NO_INFO.
    """
    q = (
        db.query(
            QuizAttempt.score.label("score"),
            Quiz.course_id.label("course_id"),
            Course.code.label("course_code"),
            Course.title.label("course_title"),
        )
        .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .join(Course, Course.id == Quiz.course_id)
        .filter(QuizAttempt.user_id == user_id)
        .order_by(QuizAttempt.id.desc())
    )
    if course_id:
        q = q.filter(Quiz.course_id == course_id)

    rows = q.limit(limit).all()
    if not rows:
        return NO_INFO

    agg = defaultdict(list)
    for r in rows:
        if r.score is not None:
            agg[(r.course_code, r.course_title)].append(float(r.score))

    if not agg:
        return NO_INFO

    items = []
    for (code, title), scores in agg.items():
        avg = sum(scores) / len(scores)
        items.append((avg, code, title, len(scores)))

    items.sort(reverse=True)

    lines = ["### Δυνατά Σου Σημεία"]
    for avg, code, title, n in items[:3]:
        lines.append(f"* **{code}** — {title}: μ.ό. **{avg:.0f}%** *({n} quiz)*")

    lines.append("Αν θέλεις, μπορώ να σου πω και πού υστερείς περισσότερο και τι να διαβάσεις.")
    return "\n".join(lines)


# -------------------
# Prerequisites (DB-only)
# -------------------

def render_course_prereqs(db: Session, course_id: Optional[int]) -> str:
    if not course_id:
        return "Για ποιο μάθημα εννοείς; (π.χ. CS201)"

    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        return NO_INFO

    prereq_ids = [
        r[0]
        for r in db.query(Prerequisite.prereq_course_id)
        .filter(Prerequisite.course_id == course_id)
        .all()
    ]

    if not prereq_ids:
        return f"Το {course.code} δεν έχει προαπαιτούμενα."

    prereqs = (
        db.query(Course)
        .filter(Course.id.in_(prereq_ids))
        .order_by(Course.code.asc())
        .all()
    )

    lines = [f"### Προαπαιτούμενα για **{course.code}**"]
    for p in prereqs:
        lines.append(f"* **{p.code}** — {p.title}")
    return "\n".join(lines)


def render_missing_prereqs(db: Session, user_id: int, course_id: Optional[int]) -> str:
    if not course_id:
        return "Για ποιο μάθημα εννοείς; (π.χ. CS201)"

    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        return NO_INFO

    prereq_ids = [
        r[0]
        for r in db.query(Prerequisite.prereq_course_id)
        .filter(Prerequisite.course_id == course_id)
        .all()
    ]

    if not prereq_ids:
        return f"Το {course.code} δεν έχει προαπαιτούμενα, άρα δεν σου λείπει κάτι."

    passed_ids = {
        r[0]
        for r in db.query(Enrollment.course_id)
        .filter(Enrollment.user_id == user_id, Enrollment.status == "passed")
        .all()
    }

    missing_ids = [pid for pid in prereq_ids if pid not in passed_ids]
    if not missing_ids:
        return f"Δεν σου λείπει κανένα προαπαιτούμενο για το {course.code}."

    missing = (
        db.query(Course)
        .filter(Course.id.in_(missing_ids))
        .order_by(Course.code.asc())
        .all()
    )

    lines = [f"### Λείπουν Προαπαιτούμενα για **{course.code}**"]
    for m in missing:
        lines.append(f"* **{m.code}** — {m.title}")
    return "\n".join(lines)


def render_eligibility_answer(db: Session, user_id: int, course_id: int) -> str:
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        return NO_INFO

    prereq_ids = [
        r[0]
        for r in db.query(Prerequisite.prereq_course_id)
        .filter(Prerequisite.course_id == course_id)
        .all()
    ]

    if not prereq_ids:
        return (
            f"**Ναι**, μπορείς να δηλώσεις το **{course.code} — {course.title}**. "
            f"Δεν έχει προαπαιτούμενα."
        )

    passed_ids = {
        r[0]
        for r in db.query(Enrollment.course_id)
        .filter(Enrollment.user_id == user_id, Enrollment.status == "passed")
        .all()
    }

    all_prereqs = (
        db.query(Course)
        .filter(Course.id.in_(prereq_ids))
        .order_by(Course.code.asc())
        .all()
    )
    prereq_map = {c.id: c for c in all_prereqs}

    passed_prereqs = [prereq_map[pid] for pid in prereq_ids if pid in passed_ids and pid in prereq_map]
    missing_prereqs = [prereq_map[pid] for pid in prereq_ids if pid not in passed_ids and pid in prereq_map]

    def _fmt(courses):
        names = [f"**{c.code} - {c.title}**" for c in courses]
        if len(names) == 1:
            return names[0]
        return ", ".join(names[:-1]) + " και " + names[-1]

    course_str = f"**{course.code} — {course.title}**"

    if not missing_prereqs:
        if passed_prereqs:
            return (
                f"**Ναι**, μπορείς να δηλώσεις το {course_str}. "
                f"Επειδή έχεις περάσει το {_fmt(passed_prereqs)}, "
                f"πληροίς όλες τις προϋποθέσεις."
            )
        return f"**Ναι**, μπορείς να δηλώσεις το {course_str}."
    else:
        missing_str = _fmt(missing_prereqs)
        if passed_prereqs:
            passed_str = _fmt(passed_prereqs)
            return (
                f"**Όχι**, δεν μπορείς να δηλώσεις το {course_str}. "
                f"Έχεις περάσει το {passed_str}, αλλά σου λείπει το {missing_str}."
            )
        return (
            f"**Όχι**, δεν μπορείς να δηλώσεις το {course_str}. "
            f"Σου λείπουν τα εξής προαπαιτούμενα: {missing_str}."
        )