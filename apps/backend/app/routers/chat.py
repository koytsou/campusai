# app/routers/chat.py
import logging
import re
import unicodedata
from typing import Optional, List, Union

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session
from sqlalchemy import func, text

from app.core.db_session import get_db
from app.core.auth import get_current_user
from app.core.config import settings

from app.models.user import User
from app.models.chat_message import ChatMessage
from app.models.course import Course
from app.models.program import Program

from app.schemas.chat import (
    ChatAskIn,
    ChatAskOut,
    ChatSourceOut,
    ChatActionOut,
    ChatHistoryOut,
    ChatHistoryItemOut,
)

from app.services.users.scope import get_user_department_id

from app.services.chat.enrichment import (
    build_user_progress_block,
    build_eligibility_block,
    build_quiz_weakness_block,
    build_skill_profile_block,
    build_user_profile_signals,
)

from app.services.chat.skills import build_skill_graph_block
from app.services.chat.difficulty import build_course_difficulty_block

from app.services.chat.state import ChatIntent
from app.services.chat.intents import (
    detect_intent,
    _detect_course_grade,
    _detect_course_grade_explanation,
)
from app.services.chat.resolve import (
    extract_course_code,
    resolve_course_id,
    resolve_course_id_from_text,
    resolve_course_candidates_from_text,
    extract_program_code,
    resolve_program_id,
    looks_like_course_code,
    is_just_course_code,
)
from app.services.chat.deterministic import (
    render_program_courses,
    render_semester_courses,
    render_passed_courses,
    render_difficult_courses,
    render_next_course_recommendations,
    render_courses_by_topic,
    render_owed_courses,
    render_progress,
    render_my_department,
    render_list_departments,
    render_department_of_program,
    render_university,
    render_attempts_table,
    render_last_attempt,
    render_course_prereqs,
    render_missing_prereqs,
    render_eligibility_answer,
    render_course_syllabus,
    render_strengths,
    render_career_alignment,
    render_course_grade,
    render_course_grade_explanation,
    render_related_courses,
    render_course_overview,
    render_why_course,
    render_study_plan,
    render_academic_advice,
    render_course_difficulty,
)
from app.services.chat.rag import rag_search, make_snippet
from app.services.chat.llm import llm_answer, NO_INFO
from app.services.chat.actions import suggest_next_actions

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/chat", tags=["chat"])


def _normalize_greek_text(s: str) -> str:
    s = (s or "").strip().lower()
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return " ".join(s.split())


def _extract_raw_course_like_token(question: str) -> Optional[str]:
    m = re.search(r"\b([A-Za-z]{2,}\d{3,})\b", question or "")
    return m.group(1).upper() if m else None


def _unknown_course_answer(course_code: str) -> str:
    return f"Δεν βρέθηκε μάθημα με κωδικό {course_code}."


def _out_of_scope_answer() -> str:
    return (
        "Η ερώτησή σου φαίνεται να είναι εκτός του πεδίου του CampusAI. "
        "Μπορώ να βοηθήσω με μαθήματα, πρόγραμμα σπουδών, πρόοδο, βαθμούς, "
        "attempts, προαπαιτούμενα, materials και ακαδημαϊκή καθοδήγηση."
    )


def _wrong_department_answer(dept_name: str | None = None) -> str:
    if dept_name:
        return (
            f"Η ερώτησή σου φαίνεται να αφορά αντικείμενο εκτός του τμήματός σου ({dept_name}). "
            "Μπορώ να βοηθήσω με θέματα που σχετίζονται με το δικό σου πρόγραμμα σπουδών."
        )
    return (
        "Η ερώτησή σου φαίνεται να αφορά αντικείμενο εκτός του τμήματός σου. "
        "Μπορώ να βοηθήσω με θέματα που σχετίζονται με το δικό σου πρόγραμμα σπουδών."
    )


def _normalize_scope_text(s: str) -> str:
    return _normalize_greek_text(s or "")


def _build_program_department_block(db: Session, user: User) -> str:
    program_id = getattr(user, "program_id", None)
    if not program_id:
        return ""

    program = db.query(Program).filter(Program.id == program_id).first()
    if not program:
        return ""

    department_name = ""
    if getattr(program, "department_id", None):
        from app.models.department import Department
        dept = db.query(Department).filter(Department.id == program.department_id).first()
        if dept:
            department_name = dept.name or ""

    lines = ["PROGRAM_DEPARTMENT:"]
    lines.append(f"- Program: {program.code} - {program.title}")
    lines.append(f"- Department: {department_name or 'Unknown'}")
    return "\n".join(lines)


def _detect_academic_domain(question: str) -> str | None:
    q = _normalize_scope_text(question)

    law_markers = [
        "δικαιο",
        "νομικ",
        "συνταγμα",
        "συνταγματος",
        "συνταγματικ",
        "ποινικ",
        "αστικ",
        "διοικητικ",
        "δικονομ",
        "αρθρο",
        "νομος",
        "νομος",
        "δικαιωμα",
        "δικαιωματα",
        "εξουσια",
        "εξουσιων",
        "διακριση των εξουσιων",
        "βουλη",
        "κυβερνηση",
        "δικαστικη εξουσια",
        "εκτελεστικη εξουσια",
        "νομοθετικη εξουσια",
        "constitutional",
        "criminal law",
        "civil law",
        "law",
    ]

    cs_markers = [
        "αλγοριθ",
        "πολυπλοκοτ",
        "big o",
        "big-o",
        "δομες δεδομενων",
        "προγραμματισ",
        "sql",
        "react",
        "api",
        "δικτυ",
        "τεχνητη νοημοσυνη",
        "ai",
        "database",
        "databases",
        "computer",
        "λειτουργικ",
        "oop",
        "python",
        "java",
        "γράφος",
        "γραφος",
        "στοιβα",
        "ουρα",
    ]

    psych_markers = [
        "ψυχολογ",
        "γνωστικ",
        "αναπτυξιακ",
        "κλινικ",
        "συμπεριφορ",
        "ψυχομετρ",
        "θεραπ",
        "emotion",
        "behavior",
        "cognitive",
        "therapy",
        "anxiety",
        "depression",
    ]

    law_hits = sum(1 for m in law_markers if m in q)
    cs_hits = sum(1 for m in cs_markers if m in q)
    psych_hits = sum(1 for m in psych_markers if m in q)

    best = max(law_hits, cs_hits, psych_hits)
    if best == 0:
        return None

    # σε ισοβαθμία, κράτα το πιο "ειδικό" domain με βάση το strongest signal
    if law_hits == best:
        return "law"
    if cs_hits == best:
        return "cs"
    return "psych"


def _question_matches_user_department(question: str, dept_name: str | None) -> bool:
    if not dept_name:
        return False

    dept_q = _normalize_scope_text(dept_name)
    domain = _detect_academic_domain(question)

    if domain is None:
        return False

    if ("νομικ" in dept_q or "law" in dept_q) and domain == "law":
        return True

    if ("πληροφορ" in dept_q or "computer science" in dept_q or "informatics" in dept_q) and domain == "cs":
        return True

    if ("ψυχολογ" in dept_q or "psychology" in dept_q) and domain == "psych":
        return True

    return False


def _question_is_out_of_campus_scope(question: str) -> bool:
    q = _normalize_scope_text(question)

    general_off_topic_markers = [
        "γυμναστικ",
        "διατροφη",
        "προγραμμα γυμναστικης",
        "προγραμμα διατροφης",
        "ταινια",
        "σειρα",
        "netflix",
        "ποδοσφαιρ",
        "στοιχημα",
        "καιρος",
        "ταξιδ",
        "συνταγη",
        "μαγειρ",
        "γυμναστηριο",
        "fitness",
        "workout",
        "diet",
        "recipe",
    ]

    campus_markers = [
        "μαθημα",
        "μαθηματα",
        "course",
        "courses",
        "ects",
        "gpa",
        "βαθμο",
        "βαθμος",
        "προαπαιτ",
        "attempt",
        "attempts",
        "προσπαθει",
        "σπουδ",
        "προγραμμα",
        "εξαμηνο",
        "syllabus",
        "quiz",
        "career",
        "καριερ",
        "τμημα",
        "πανεπιστημ",
        "υλη",
        "document",
        "material",
        "αλγοριθ",
        "πολυπλοκοτ",
        "big o",
        "big-o",
        "sql",
        "δικτυ",
        "συνταγμα",
        "συνταγματος",
        "συνταγματικ",
        "δικαιο",
        "νομικ",
        "ποινικ",
        "αστικ",
        "διοικητικ",
        "αρθρο",
        "ψυχολογ",
        "γνωστικ",
        "κλινικ",
        "αναπτυξιακ",
        "διακριση των εξουσιων",
        "εξουσια",
    ]

    has_off_topic = any(m in q for m in general_off_topic_markers)
    has_campus_signal = any(m in q for m in campus_markers) or extract_course_code(question) is not None

    return has_off_topic and not has_campus_signal


def _question_is_out_of_department_scope(question: str, dept_name: str | None) -> bool:
    if not dept_name:
        return False

    domain = _detect_academic_domain(question)
    if domain is None:
        return False

    return not _question_matches_user_department(question, dept_name)


def _question_is_department_general_knowledge(question: str) -> bool:
    q = _normalize_scope_text(question)

    generic_academic_patterns = [
        "τι ειναι",
        "πες μου για",
        "τι λεει",
        "τι σημαινει",
        "ποια ειναι",
        "ποιες ειναι",
        "ορισε",
        "define",
        "explain",
        "τι αλλες εκφρασεις υπαρχουν",
        "τι αλλες εννοιες υπαρχουν",
        "τι αλλα υπαρχουν",
    ]

    if any(p in q for p in generic_academic_patterns):
        return _detect_academic_domain(question) is not None

    # fallback: αν είναι σύντομη ακαδημαϊκή ερώτηση domain-specific
    domain = _detect_academic_domain(question)
    if domain is not None and len(q.split()) <= 8:
        return True

    return False


def _question_looks_course_scoped(question: str) -> bool:
    q = _normalize_greek_text(question)

    course_markers = [
        "μαθημα",
        "course",
        "υλη",
        "ects",
        "προαπαιτ",
        "attempt",
        "attempts",
        "προσπαθει",
        "βαθμο",
        "βαθμος",
        "syllabus",
        "skills",
        "σε τι χρησιμευει",
        "τι μου λειπει",
        "μπορω να το δηλωσω",
        "μπορω να το παρω",
        "δυσκολο",
        "ευκολο",
        "βατο",
        "difficulty",
        "hard",
        "easy",
        "challenging",
    ]

    return extract_course_code(question) is not None or any(m in q for m in course_markers)


def _set_user_last_course(db: Session, user: User, course_id: int):
    user.last_course_id = course_id
    db.add(user)


def _get_user_last_course_id(user: User) -> Optional[int]:
    return getattr(user, "last_course_id", None)


def _set_user_last_intent(db: Session, user: User, intent: Union["ChatIntent", str, None]):
    if intent is None:
        user.last_intent = None
    elif isinstance(intent, ChatIntent):
        user.last_intent = intent.value
    else:
        user.last_intent = str(intent)
    db.add(user)


def _get_user_last_intent(user: User) -> Optional["ChatIntent"]:
    raw = getattr(user, "last_intent", None)
    if not raw:
        return None
    try:
        return ChatIntent(raw)
    except Exception:
        return None


def _set_user_last_entity(db: Session, user: User, entity_type: Optional[str], entity_id: Optional[int]):
    user.last_entity_type = entity_type
    user.last_entity_id = entity_id
    db.add(user)


def _get_user_last_entity(user: User):
    return (
        getattr(user, "last_entity_type", None),
        getattr(user, "last_entity_id", None),
    )


def _set_user_pending_state(db: Session, user: User, intent: Optional["ChatIntent"], entity_type: Optional[str]):
    if intent is None:
        user.pending_intent = None
    elif isinstance(intent, ChatIntent):
        user.pending_intent = intent.value
    else:
        user.pending_intent = str(intent)

    user.pending_entity_type = entity_type
    db.add(user)


def _get_user_pending_intent(user: User) -> Optional["ChatIntent"]:
    raw = getattr(user, "pending_intent", None)
    if not raw:
        return None
    try:
        return ChatIntent(raw)
    except Exception:
        return None


def _get_user_pending_entity_type(user: User) -> Optional[str]:
    return getattr(user, "pending_entity_type", None)


def _merge_actions(existing: Optional[List[ChatActionOut]], extra: Optional[List[ChatActionOut]]) -> List[ChatActionOut]:
    merged: List[ChatActionOut] = []
    seen = set()

    for group in [existing or [], extra or []]:
        for action in group:
            key = (
                getattr(action, "type", None),
                getattr(action, "url", None),
                getattr(action, "course_id", None),
                tuple(getattr(action, "topics", None) or []),
                getattr(action, "label", None),
                getattr(action, "payload", None),
            )
            if key in seen:
                continue
            seen.add(key)
            merged.append(action)

    return merged


def _commit_user_state(db: Session):
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise


def _save_chat_message(
    db: Session,
    user_id: int,
    role: str,
    content: str,
    mode: Optional[str],
):
    msg = ChatMessage(
        user_id=user_id,
        role=role,
        content=content,
        mode=mode,
    )
    db.add(msg)


def _load_recent_history(db: Session, user_id: int, limit: int = 8) -> list[tuple[str, str]]:
    rows = (
        db.query(ChatMessage.role, ChatMessage.content)
        .filter(ChatMessage.user_id == user_id)
        .order_by(ChatMessage.id.desc())
        .limit(limit)
        .all()
    )
    rows.reverse()
    return [(r[0], r[1]) for r in rows]


def _make_history_ctx(rows: list[tuple[str, str]], mode: str) -> str:
    if not rows:
        return ""
    max_lines = 4 if mode in ("campus", "hybrid") else 8
    lines = ["CHAT_HISTORY (latest):"]
    for role, content in rows[-max_lines:]:
        tag = "User" if role == "user" else "Assistant"
        lines.append(f"- {tag}: {content}")
    return "\n".join(lines)


class _UserStateView:
    def __init__(
        self,
        last_intent: Optional["ChatIntent"],
        last_entity_type: Optional[str],
        last_entity_id: Optional[int],
        last_course_id: Optional[int],
        pending_intent: Optional["ChatIntent"],
        pending_entity_type: Optional[str],
    ):
        self.last_intent = last_intent
        self.last_entity_type = last_entity_type
        self.last_entity_id = last_entity_id
        self.last_course_id = last_course_id
        self.pending_intent = pending_intent
        self.pending_entity_type = pending_entity_type


@router.get("/history", response_model=ChatHistoryOut)
def history(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    limit: int = Query(50, ge=1, le=500),
    mode: Optional[str] = Query(None),
):
    q = (
        db.query(ChatMessage.role, ChatMessage.content, ChatMessage.mode)
        .filter(ChatMessage.user_id == user.id)
        .order_by(ChatMessage.id.asc())
    )

    if mode in ("campus", "general", "hybrid"):
        q = q.filter(ChatMessage.mode == mode)

    rows = q.limit(limit).all()
    items = [ChatHistoryItemOut(role=r[0], content=r[1], mode=r[2]) for r in rows]
    return ChatHistoryOut(items=items)


@router.delete("/history", status_code=204)
def clear_history(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    db.query(ChatMessage).filter(ChatMessage.user_id == user.id).delete()
    db.commit()
    return Response(status_code=204)


@router.post("/ask", response_model=ChatAskOut)
def ask(
    payload: ChatAskIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    question = (payload.question or "").strip()
    if not question:
        raise HTTPException(status_code=400, detail="question is required")

    q_lower = _normalize_greek_text(question)
    explicit_course_code = extract_course_code(question)
    raw_course_like_token = _extract_raw_course_like_token(question)
    raw_course_like = bool(raw_course_like_token)
    unknown_course_token = explicit_course_code or raw_course_like_token

    asks_official_grade = _detect_course_grade(question)
    asks_grade_explanation = _detect_course_grade_explanation(question)

    explicit_not_quiz = (
        "δεν θελω να μου πεις σε quiz" in q_lower
        or "οχι σε quiz" in q_lower
    )

    mode = (payload.mode or "auto").lower()
    if mode not in ("auto", "campus", "general", "hybrid"):
        mode = "auto"

    top_k = max(1, min(int(payload.top_k or 5), 8))

    print("DEBUG settings.database_url =", settings.database_url)
    print("DEBUG current_database() =", db.execute(text("select current_database()")).scalar())
    print("DEBUG docs(course_id=1, has_emb) =", db.execute(text("""
        select count(*) from documents where course_id=1 and embedding_oa is not null
    """)).scalar())

    last_entity_type, last_entity_id = _get_user_last_entity(user)
    state = _UserStateView(
        last_intent=_get_user_last_intent(user),
        last_entity_type=last_entity_type,
        last_entity_id=last_entity_id,
        last_course_id=_get_user_last_course_id(user),
        pending_intent=_get_user_pending_intent(user),
        pending_entity_type=_get_user_pending_entity_type(user),
    )

    program_id_hint = payload.program_id or getattr(user, "program_id", None)
    course_id_hint = payload.course_id

    user_department_id = get_user_department_id(db, user)

    user_department_name = None
    if user_department_id is not None:
        from app.models.department import Department
        dept = db.query(Department).filter(Department.id == user_department_id).first()
        if dept:
            user_department_name = dept.name

    if user.role != "admin" and program_id_hint is not None:
        p = db.query(Program).filter(Program.id == program_id_hint).first()
        if not p or p.department_id != user_department_id:
            raise HTTPException(status_code=403, detail="Program not allowed")

    course_code = explicit_course_code
    final_course_id = resolve_course_id(db, course_id_hint, course_code, program_id_hint)
    explicit_course_not_found = bool(explicit_course_code) and final_course_id is None

    should_try_text_course_resolution = (
        not explicit_course_code
        and (
            "μαθημα" in q_lower
            or "course" in q_lower
            or "υλη" in q_lower
            or "προαπαιτ" in q_lower
            or "ects" in q_lower
            or "skills" in q_lower
            or "attempt" in q_lower
            or "βαθμο" in q_lower
        )
    )

    if not final_course_id and should_try_text_course_resolution:
        final_course_id = resolve_course_id_from_text(db, question, program_id_hint)

    course_candidates = []
    if not final_course_id:
        course_candidates = resolve_course_candidates_from_text(db, question, program_id_hint, limit=5)

    if course_code and not final_course_id:
        q = (
            db.query(Course)
            .join(Program, Program.id == Course.program_id)
            .filter(func.upper(Course.code) == course_code.upper())
        )

        if user.role != "admin":
            if user_department_id is None:
                q = q.filter(text("1=0"))
            else:
                q = q.filter(Program.department_id == user_department_id)

        c = q.first()
        if c:
            final_course_id = c.id

    raw_course_like_not_found = bool(raw_course_like_token) and final_course_id is None
    unknown_course_requested = bool(unknown_course_token) and final_course_id is None

    if user.role != "admin" and final_course_id is not None:
        scoped_course = (
            db.query(Course)
            .join(Program, Program.id == Course.program_id)
            .filter(Course.id == final_course_id, Program.department_id == user_department_id)
            .first()
        )
        if not scoped_course:
            raise HTTPException(status_code=403, detail="Course not allowed")

    # 1) Πρώτα reject μόνο για πραγματικό off-topic / lifestyle
    if _question_is_out_of_campus_scope(question):
        answer = _out_of_scope_answer()

        _save_chat_message(db, user.id, "user", question, mode)
        _save_chat_message(db, user.id, "assistant", answer, mode)
        _commit_user_state(db)
        return ChatAskOut(answer=answer, sources=[], actions=None)

    # 2) Μετά αξιολόγηση wrong-department
    is_probably_out_of_department = _question_is_out_of_department_scope(
        question,
        user_department_name,
    )

    detect_mode = "general" if mode == "general" else "campus"
    intent = detect_intent(question, state, detect_mode, course_id_hint)

    is_department_general_knowledge = _question_is_department_general_knowledge(question)
    if intent == ChatIntent.RAG and is_department_general_knowledge:
        intent = ChatIntent.DEPARTMENT_GENERAL_KNOWLEDGE

    print("DEBUG detected_intent =", intent)
    print("DEBUG question =", question)
    print("DEBUG is_department_general_knowledge =", is_department_general_knowledge)
    print("DEBUG is_probably_out_of_department =", is_probably_out_of_department)

    # 3) Αν είναι department general knowledge, δώσε σωστή διακλάδωση
    #    - same department -> department_general
    #    - other department -> wrong department answer
    if intent == ChatIntent.DEPARTMENT_GENERAL_KNOWLEDGE and is_probably_out_of_department:
        answer = _wrong_department_answer(user_department_name)

        _set_user_pending_state(db, user, None, None)
        _set_user_last_intent(db, user, ChatIntent.DEPARTMENT_GENERAL_KNOWLEDGE)

        _save_chat_message(db, user.id, "user", question, mode)
        _save_chat_message(db, user.id, "assistant", answer, mode)
        _commit_user_state(db)
        return ChatAskOut(answer=answer, sources=[], actions=None)

    course_based_intents = {
        ChatIntent.COURSE_GRADE,
        ChatIntent.COURSE_GRADE_EXPLANATION,
        ChatIntent.COURSE_DIFFICULTY,
        ChatIntent.PREREQS,
        ChatIntent.MISSING_PREREQS,
        ChatIntent.SYLLABUS,
        ChatIntent.COURSE_OVERVIEW,
        ChatIntent.WHY_COURSE,
        ChatIntent.STUDY_PLAN,
        ChatIntent.ELIGIBILITY,
    }

    if intent in course_based_intents and not final_course_id:
        should_use_last_course_memory = not (
            explicit_course_not_found
            or raw_course_like
            or (
                intent == ChatIntent.ELIGIBILITY
                and not explicit_course_code
                and not payload.course_id
            )
        )

        course_scoped_question = _question_looks_course_scoped(question)

        if should_use_last_course_memory:
            if (
                not final_course_id
                and not explicit_course_not_found
                and not raw_course_like_not_found
                and course_scoped_question
                and state.last_entity_type == "course"
                and state.last_entity_id
            ):
                final_course_id = state.last_entity_id

            if (
                not final_course_id
                and not explicit_course_not_found
                and not raw_course_like_not_found
                and course_scoped_question
                and state.last_course_id
            ):
                final_course_id = state.last_course_id

    if user.role != "admin" and final_course_id is not None:
        scoped_course = (
            db.query(Course)
            .join(Program, Program.id == Course.program_id)
            .filter(Course.id == final_course_id, Program.department_id == user_department_id)
            .first()
        )
        if not scoped_course:
            raise HTTPException(status_code=403, detail="Course not allowed")

    if intent in course_based_intents and not final_course_id and course_candidates and not unknown_course_requested:
        if len(course_candidates) == 1:
            only_id, _, _, score = course_candidates[0]
            if score >= 0.70:
                final_course_id = only_id
        else:
            top_id, _, _, top_score = course_candidates[0]
            _, _, _, second_score = course_candidates[1]

            if top_score >= 0.88 and (top_score - second_score) >= 0.15:
                final_course_id = top_id
            else:
                labels = [f"{code}: {title}" for _, code, title, _ in course_candidates[:3]]
                answer = (
                    "Βρήκα περισσότερα από ένα σχετικά μαθήματα:\n- "
                    + "\n- ".join(labels)
                    + "\nΠοιο εννοείς;"
                )

                _set_user_last_intent(db, user, intent)
                _set_user_pending_state(db, user, intent, "course")

                _save_chat_message(db, user.id, "user", question, mode)
                _save_chat_message(db, user.id, "assistant", answer, mode)
                _commit_user_state(db)
                return ChatAskOut(answer=answer, sources=[], actions=None)

    if intent == ChatIntent.COURSE_GRADE and not final_course_id:
        if unknown_course_requested and unknown_course_token:
            answer = _unknown_course_answer(unknown_course_token)
        else:
            answer = "Για ποιο μάθημα εννοείς; (π.χ. CS101)"
        _set_user_pending_state(db, user, None, None)
        _set_user_last_intent(db, user, ChatIntent.COURSE_GRADE)
        _save_chat_message(db, user.id, "user", question, mode)
        _save_chat_message(db, user.id, "assistant", answer, mode)
        _commit_user_state(db)
        return ChatAskOut(answer=answer, sources=[], actions=None)

    if explicit_not_quiz:
        if unknown_course_requested and unknown_course_token:
            answer = _unknown_course_answer(unknown_course_token)
        else:
            answer = render_course_grade(db, user.id, final_course_id)

        _set_user_pending_state(db, user, None, None)
        _set_user_last_intent(db, user, ChatIntent.COURSE_GRADE)
        if final_course_id:
            _set_user_last_entity(db, user, "course", final_course_id)
            _set_user_last_course(db, user, final_course_id)

        _save_chat_message(db, user.id, "user", question, mode)
        _save_chat_message(db, user.id, "assistant", answer, mode)
        _commit_user_state(db)
        return ChatAskOut(answer=answer, sources=[], actions=None)

    if asks_grade_explanation:
        if unknown_course_requested and unknown_course_token:
            answer = _unknown_course_answer(unknown_course_token)
        else:
            answer = render_course_grade_explanation(db, user.id, final_course_id)

        _set_user_pending_state(db, user, None, None)
        _set_user_last_intent(db, user, ChatIntent.COURSE_GRADE_EXPLANATION)
        if final_course_id:
            _set_user_last_entity(db, user, "course", final_course_id)
            _set_user_last_course(db, user, final_course_id)

        _save_chat_message(db, user.id, "user", question, mode)
        _save_chat_message(db, user.id, "assistant", answer, mode)
        _commit_user_state(db)
        return ChatAskOut(answer=answer, sources=[], actions=None)

    print("DEBUG asks_official_grade =", asks_official_grade)
    print("DEBUG extracted course_code =", course_code)
    print("DEBUG explicit_course_code =", explicit_course_code)
    print("DEBUG raw_course_like_token =", raw_course_like_token)
    print("DEBUG explicit_course_not_found =", explicit_course_not_found)
    print("DEBUG raw_course_like_not_found =", raw_course_like_not_found)
    print("DEBUG final_course_id =", final_course_id)
    print("DEBUG user.last_course_id =", getattr(user, "last_course_id", None))
    print("DEBUG user.last_entity_type =", getattr(user, "last_entity_type", None))
    print("DEBUG user.last_entity_id =", getattr(user, "last_entity_id", None))

    if asks_official_grade:
        if unknown_course_requested and unknown_course_token:
            answer = _unknown_course_answer(unknown_course_token)
        else:
            answer = render_course_grade(db, user.id, final_course_id)

        _set_user_pending_state(db, user, None, None)
        _set_user_last_intent(db, user, ChatIntent.COURSE_GRADE)

        if final_course_id:
            _set_user_last_entity(db, user, "course", final_course_id)
            _set_user_last_course(db, user, final_course_id)

        _save_chat_message(db, user.id, "user", question, mode)
        _save_chat_message(db, user.id, "assistant", answer, mode)
        _commit_user_state(db)
        return ChatAskOut(answer=answer, sources=[], actions=None)

    llm_mode = "hybrid" if mode == "auto" else mode

    actions: List[ChatActionOut] = []
    sources: List[ChatSourceOut] = []

    skill_graph_ctx = ""

    career_followup_phrases = [
        "αυτή την κατεύθυνση",
        "αυτο το επάγγελμα",
        "αυτή τη δουλειά",
        "γι αυτή την κατεύθυνση",
        "για αυτη την κατευθυνση",
        "τι μαθήματα να πάρω",
        "τι μαθηματα να παρω",
    ]

    from app.services.chat.deterministic import CAREER_ROLE_BY_ID

    career_role_from_memory: Optional[str] = None
    last_entity_type = getattr(user, "last_entity_type", None)
    last_entity_id = getattr(user, "last_entity_id", None)

    if last_entity_type == "career_role" and last_entity_id in CAREER_ROLE_BY_ID:
        career_role_from_memory = CAREER_ROLE_BY_ID[last_entity_id]

    is_career_followup = any(p in q_lower for p in career_followup_phrases)

    if is_career_followup and career_role_from_memory:
        intent = ChatIntent.CAREER_ALIGNMENT

    answer: Optional[str] = None

    if intent == ChatIntent.MY_DEPARTMENT:
        answer = render_my_department(db, user)

    elif intent == ChatIntent.LIST_DEPARTMENTS:
        answer = render_list_departments(db)

    elif intent == ChatIntent.UNIVERSITY:
        answer = render_university(db, user, question)

    elif intent == ChatIntent.COURSE_OVERVIEW:
        if not final_course_id:
            if unknown_course_requested and unknown_course_token:
                answer = _unknown_course_answer(unknown_course_token)
            else:
                answer = "Για ποιο μάθημα εννοείς; (π.χ. CS201)"
        else:
            answer = render_course_overview(db, user, final_course_id)

    elif intent == ChatIntent.WHY_COURSE:
        if not final_course_id:
            if unknown_course_requested and unknown_course_token:
                answer = _unknown_course_answer(unknown_course_token)
            else:
                answer = "Για ποιο μάθημα εννοείς; (π.χ. CS201)"
        else:
            answer = render_why_course(db, user, final_course_id)

    elif intent == ChatIntent.STUDY_PLAN:
        if not final_course_id:
            if unknown_course_requested and unknown_course_token:
                answer = _unknown_course_answer(unknown_course_token)
            else:
                answer = "Για ποιο μάθημα εννοείς; (π.χ. CS201)"
        else:
            answer = render_study_plan(db, user.id, final_course_id)

    elif intent == ChatIntent.ACADEMIC_ADVICE:
        answer = render_academic_advice(db, user.id)

    elif intent == ChatIntent.STRENGTHS:
        answer = render_strengths(db, user.id, final_course_id)

    elif intent == ChatIntent.CAREER_ALIGNMENT:
        print("DEBUG entered CAREER_ALIGNMENT branch")

        forced_role_slug = None

        from app.services.chat.deterministic import _extract_role_slug_or_none, _top_role_from_profile

        forced_role_slug = _extract_role_slug_or_none(question)

        if not forced_role_slug:
            from app.services.chat.deterministic import CAREER_ROLE_BY_ID
            if getattr(user, "last_entity_type", None) == "career_role":
                mem_id = getattr(user, "last_entity_id", None)
                forced_role_slug = CAREER_ROLE_BY_ID.get(mem_id)

        if not forced_role_slug and (
            "τι καριέρα" in question.lower()
            or "τι καριερα" in question.lower()
            or "τι επάγγελμα" in question.lower()
            or "τι επαγγελμα" in question.lower()
            or "μου ταιριάζει" in question.lower()
            or "μου ταιριαζει" in question.lower()
        ):
            forced_role_slug = None

        answer = render_career_alignment(
            db,
            user.id,
            question,
            forced_role_slug=forced_role_slug,
        )

        remembered_role = forced_role_slug
        if not remembered_role:
            remembered_role = _top_role_from_profile(db, user.id)

        from app.services.chat.deterministic import CAREER_ROLE_IDS

        _set_user_last_intent(db, user, ChatIntent.CAREER_ALIGNMENT)

        if remembered_role and remembered_role in CAREER_ROLE_IDS:
            _set_user_last_entity(db, user, "career_role", CAREER_ROLE_IDS[remembered_role])
        else:
            _set_user_last_entity(db, user, None, None)

    elif intent == ChatIntent.SYLLABUS:
        if not final_course_id:
            if unknown_course_requested and unknown_course_token:
                answer = _unknown_course_answer(unknown_course_token)
            else:
                answer = "Για ποιο μάθημα εννοείς; (π.χ. CS201)"
        else:
            answer = render_course_syllabus(db, final_course_id)

    elif intent == ChatIntent.PREREQS:
        if not final_course_id:
            if unknown_course_requested and unknown_course_token:
                answer = _unknown_course_answer(unknown_course_token)
            else:
                answer = "Για ποιο μάθημα εννοείς; (π.χ. CS201)"
        else:
            answer = render_course_prereqs(db, final_course_id)

    elif intent == ChatIntent.MISSING_PREREQS:
        if not final_course_id:
            if unknown_course_requested and unknown_course_token:
                answer = _unknown_course_answer(unknown_course_token)
            else:
                answer = "Για ποιο μάθημα εννοείς; (π.χ. CS201)"
        else:
            answer = render_missing_prereqs(db, user.id, final_course_id)

    elif intent == ChatIntent.COURSE_GRADE:
        if not final_course_id:
            if unknown_course_requested and unknown_course_token:
                answer = _unknown_course_answer(unknown_course_token)
            else:
                answer = "Για ποιο μάθημα εννοείς; (π.χ. CS101)"
        else:
            answer = render_course_grade(db, user.id, final_course_id)

    elif intent == ChatIntent.COURSE_GRADE_EXPLANATION:
        if not final_course_id:
            if unknown_course_requested and unknown_course_token:
                answer = _unknown_course_answer(unknown_course_token)
            else:
                answer = "Για ποιο μάθημα εννοείς; (π.χ. CS201)"
        else:
            answer = render_course_grade_explanation(db, user.id, final_course_id)

    elif intent == ChatIntent.COURSE_DIFFICULTY:
        if not final_course_id:
            if unknown_course_requested and unknown_course_token:
                answer = _unknown_course_answer(unknown_course_token)
            else:
                answer = "Για ποιο μάθημα εννοείς; (π.χ. CS101)"
        else:
            answer = render_course_difficulty(db, user.id, final_course_id)

    elif intent == ChatIntent.PROGRESS and program_id_hint:
        answer = render_progress(db, user.id, program_id_hint)

    elif intent == ChatIntent.PROGRAM_COURSES and program_id_hint:
        answer = render_program_courses(db, program_id_hint)

    elif intent == ChatIntent.SEMESTER_COURSES and program_id_hint:
        answer = render_semester_courses(db, program_id_hint, question)

    elif intent == ChatIntent.PASSED_COURSES:
        answer = render_passed_courses(db, user.id, program_id_hint)

    elif intent == ChatIntent.DIFFICULT_COURSES and program_id_hint:
        answer = render_difficult_courses(db, program_id_hint)

    elif intent == ChatIntent.COURSE_RECOMMENDATION and program_id_hint:
        answer = render_next_course_recommendations(
            db,
            user.id,
            program_id_hint,
            question=question,
            limit=5,
        )

    elif intent == ChatIntent.COURSES_BY_TOPIC and program_id_hint:
        answer = render_courses_by_topic(db, program_id_hint, question)

    elif intent == ChatIntent.RELATED_COURSES:
        answer = render_related_courses(db, user, question)

    elif intent == ChatIntent.OWED_COURSES and program_id_hint:
        answer = render_owed_courses(db, user.id, program_id_hint)

    elif intent == ChatIntent.DEPARTMENT_OF_PROGRAM:
        program_code = extract_program_code(question)
        pid = resolve_program_id(db, program_code) if program_code else None
        if not pid:
            answer = "Δεν βρέθηκε πρόγραμμα με αυτόν τον κωδικό."
        else:
            answer = render_department_of_program(db, pid)

    elif intent == ChatIntent.ELIGIBILITY:
        if not explicit_course_code and not payload.course_id:
            answer = render_next_course_recommendations(
                db,
                user.id,
                program_id_hint,
                question="τι μπορω να παρω",
                limit=5,
            )
        elif not final_course_id:
            if unknown_course_requested and unknown_course_token:
                answer = _unknown_course_answer(unknown_course_token)
            else:
                answer = "Για ποιο μάθημα εννοείς; (π.χ. CS201)"
        else:
            answer = render_eligibility_answer(db, user.id, final_course_id)

    elif intent in {ChatIntent.ATTEMPTS, ChatIntent.LAST_ATTEMPT}:
        resolved_course_id = final_course_id

        if unknown_course_requested and unknown_course_token:
            answer = _unknown_course_answer(unknown_course_token)
            _set_user_last_intent(db, user, intent)
            _save_chat_message(db, user.id, "user", question, mode)
            _save_chat_message(db, user.id, "assistant", answer, mode)
            _commit_user_state(db)
            return ChatAskOut(answer=answer, sources=[], actions=None)

        if not resolved_course_id and looks_like_course_code(question):
            code = extract_course_code(question) or question.strip().upper()

            q = (
                db.query(Course)
                .join(Program, Program.id == Course.program_id)
                .filter(func.upper(Course.code) == code.upper())
            )

            if user.role != "admin":
                if user_department_id is None:
                    q = q.filter(text("1=0"))
                else:
                    q = q.filter(Program.department_id == user_department_id)

            c = q.first()
            if c:
                resolved_course_id = c.id

        wants_last = ("τελευτα" in question.lower()) or ("last attempt" in question.lower())

        if not resolved_course_id and (is_just_course_code(question) or wants_last):
            answer = "Για ποιο μάθημα εννοείς; (π.χ. CS201)"
            intent = ChatIntent.ATTEMPTS
            _set_user_last_intent(db, user, ChatIntent.ATTEMPTS)
            _set_user_last_entity(db, user, "course", None)

        else:
            if wants_last:
                answer = render_last_attempt(db, user.id, resolved_course_id)
                intent = ChatIntent.LAST_ATTEMPT
                _set_user_last_intent(db, user, ChatIntent.LAST_ATTEMPT)
            else:
                answer = render_attempts_table(db, user.id, resolved_course_id, limit=8)
                intent = ChatIntent.ATTEMPTS
                _set_user_last_intent(db, user, ChatIntent.ATTEMPTS)

            if resolved_course_id:
                _set_user_last_entity(db, user, "course", resolved_course_id)
                _set_user_last_course(db, user, resolved_course_id)

            actions.append(ChatActionOut(type="open_attempts", url="/attempts"))

    if answer is not None:
        _set_user_pending_state(db, user, None, None)

        if intent not in {
            ChatIntent.ATTEMPTS,
            ChatIntent.LAST_ATTEMPT,
            ChatIntent.CAREER_ALIGNMENT,
        }:
            _set_user_last_intent(db, user, intent)

        if final_course_id:
            _set_user_last_entity(db, user, "course", final_course_id)
            _set_user_last_course(db, user, final_course_id)

        auto_actions = suggest_next_actions(
            intent=intent,
            course_id=final_course_id,
            has_weak_topics=bool(weak_topics) if "weak_topics" in locals() else False,
        )

        merged_actions = _merge_actions(actions, auto_actions)

        _save_chat_message(db, user.id, "user", question, mode)
        _save_chat_message(db, user.id, "assistant", answer, mode)

        _commit_user_state(db)
        return ChatAskOut(answer=answer, sources=[], actions=(merged_actions or None))

    history_pairs = _load_recent_history(db, user.id, limit=8)
    history_ctx = _make_history_ctx(history_pairs, mode)

    try:
        rag_rows, docs_ctx = rag_search(
            db,
            question,
            top_k=top_k,
            course_id=final_course_id,
            program_id=program_id_hint,
            department_id=user_department_id,
        )
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Embedding/RAG error: {str(e)}")

    print("DEBUG rag_rows_len =", len(rag_rows))
    print("DEBUG docs_ctx_len =", len(docs_ctx or ""))
    print("DEBUG docs used ids =", [d.id for (d, _) in rag_rows])
    print("DEBUG docs_ctx:", docs_ctx)

    progress_ctx = ""
    if getattr(payload, "include_progress", True):
        progress_ctx = build_user_progress_block(db, user.id, program_id_hint)

    eligibility_ctx = ""
    if intent == ChatIntent.ELIGIBILITY:
        if not explicit_course_code and not payload.course_id:
            answer = render_next_course_recommendations(
                db,
                user.id,
                program_id_hint,
                question="τι μπορω να παρω",
                limit=5,
            )
            _set_user_last_intent(db, user, ChatIntent.ELIGIBILITY)
            _save_chat_message(db, user.id, "user", question, mode)
            _save_chat_message(db, user.id, "assistant", answer, mode)
            _commit_user_state(db)
            return ChatAskOut(answer=answer, sources=[], actions=None)
        elif not final_course_id:
            if unknown_course_requested and unknown_course_token:
                answer = _unknown_course_answer(unknown_course_token)
            else:
                answer = "Για ποιο μάθημα εννοείς; (π.χ. CS201)"
            _set_user_last_intent(db, user, ChatIntent.ELIGIBILITY)
            _save_chat_message(db, user.id, "user", question, mode)
            _save_chat_message(db, user.id, "assistant", answer, mode)
            _commit_user_state(db)
            return ChatAskOut(answer=answer, sources=[], actions=None)
        else:
            eligibility_ctx = build_eligibility_block(db, user.id, final_course_id)

    weakness_ctx = build_quiz_weakness_block(db, user.id, limit=5)

    difficulty_ctx = build_course_difficulty_block(
        db,
        user_id=user.id,
        course_id=final_course_id,
        window=12,
    )

    skill_graph_ctx = build_skill_graph_block(
        db,
        course_id=final_course_id,
        program_id=program_id_hint,
    )
    print("DEBUG skill_graph_ctx:\n", skill_graph_ctx)

    skill_profile_ctx = build_skill_profile_block(db, user.id, limit=5)
    user_profile_signals_ctx = build_user_profile_signals(
        db=db,
        user_id=user.id,
        program_id=program_id_hint,
    )

    weak_topics = []
    if weakness_ctx.strip().startswith("QUIZ_WEAKNESS"):
        weak_topics = [ln[2:].strip() for ln in weakness_ctx.splitlines() if ln.strip().startswith("- ")]

    if weak_topics and final_course_id:
        actions.append(ChatActionOut(type="start_revision_quiz", course_id=final_course_id, topics=weak_topics[:5]))

    program_department_ctx = _build_program_department_block(db, user)

    campus_ctx = "\n\n---\n\n".join(
        [
            c
            for c in [
                program_department_ctx,
                history_ctx,
                progress_ctx,
                eligibility_ctx,
                weakness_ctx,
                difficulty_ctx,
                skill_graph_ctx,
                skill_profile_ctx,
                user_profile_signals_ctx,
                docs_ctx,
            ]
            if c
        ]
    ).strip()
    general_ctx = campus_ctx

    if not campus_ctx:
        if intent == ChatIntent.DEPARTMENT_GENERAL_KNOWLEDGE:
            if is_probably_out_of_department:
                answer = _wrong_department_answer(user_department_name)
            else:
                answer = llm_answer(
                    question=question,
                    campus_ctx="",
                    general_ctx=f"USER_DEPARTMENT:\n{user_department_name or ''}",
                    mode="department_general",
                    allow_general_fallback=True,
                )
        elif is_probably_out_of_department:
            answer = _wrong_department_answer(user_department_name)
        else:
            answer = NO_INFO

        _set_user_last_intent(db, user, ChatIntent.RAG)
        if final_course_id:
            _set_user_last_entity(db, user, "course", final_course_id)
            _set_user_last_course(db, user, final_course_id)

        _save_chat_message(db, user.id, "user", question, mode)
        _save_chat_message(db, user.id, "assistant", answer, mode)

        _commit_user_state(db)
        return ChatAskOut(answer=answer, sources=[], actions=None)

    try:
        facts_only_intents = {
            ChatIntent.PREREQS,
            ChatIntent.MISSING_PREREQS,
            ChatIntent.ELIGIBILITY,
            ChatIntent.PROGRESS,
            ChatIntent.PROGRAM_COURSES,
            ChatIntent.SEMESTER_COURSES,
            ChatIntent.PASSED_COURSES,
            ChatIntent.DIFFICULT_COURSES,
            ChatIntent.COURSE_RECOMMENDATION,
            ChatIntent.COURSES_BY_TOPIC,
            ChatIntent.OWED_COURSES,
            ChatIntent.ATTEMPTS,
            ChatIntent.LAST_ATTEMPT,
            ChatIntent.COURSE_GRADE,
            ChatIntent.COURSE_GRADE_EXPLANATION,
            ChatIntent.WHY_COURSE,
        }

        allow_fallback = True
        effective_llm_mode = llm_mode

        if intent == ChatIntent.DEPARTMENT_GENERAL_KNOWLEDGE and not is_probably_out_of_department:
            effective_llm_mode = "department_general"
            allow_fallback = True
        else:
            if llm_mode == "hybrid":
                allow_fallback = (intent not in facts_only_intents)
            elif llm_mode == "campus":
                allow_fallback = False

        answer = llm_answer(
            question=question,
            campus_ctx=campus_ctx,
            general_ctx=general_ctx,
            mode=effective_llm_mode,
            allow_general_fallback=allow_fallback,
        )
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Chat error: {str(e)}")

    sources = [
        ChatSourceOut(
            id=doc.id,
            title=doc.title,
            score=float(score),
            snippet=make_snippet(doc.content),
        )
        for (doc, score) in rag_rows
    ]

    _set_user_pending_state(db, user, None, None)
    _set_user_last_intent(db, user, ChatIntent.RAG)
    if final_course_id:
        _set_user_last_entity(db, user, "course", final_course_id)
        _set_user_last_course(db, user, final_course_id)

    _save_chat_message(db, user.id, "user", question, mode)
    _save_chat_message(db, user.id, "assistant", answer, mode)

    _commit_user_state(db)

    auto_actions = suggest_next_actions(
        intent=intent,
        course_id=final_course_id,
        has_weak_topics=bool(weak_topics),
    )
    merged_actions = _merge_actions(actions, auto_actions)

    return ChatAskOut(answer=answer, sources=sources, actions=(merged_actions or None))