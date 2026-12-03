# app/routers/quiz.py

import json
import re
from collections import Counter  # (A) NEW
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.db_session import get_db
from app.core.auth import get_current_user

from app.models.user import User
from app.models.course import Course
from app.models.prerequisite import Prerequisite
from app.models.enrollment import Enrollment
from app.models.quiz import Quiz, QuizQuestion, QuizAttempt

from app.schemas.quiz import (
    QuizGenerateIn, QuizOut, QuizQuestionOut,
    QuizSubmitIn, QuizSubmitOutWithDetails,
    QuizQuestionResultOut, QuizAttemptOut,
    QuizDetailOut,
)

from app.core.openai_chat import chat_answer

# ✅ NEW: skills bootstrap + allowed topics
from app.services.skills.autofill import ensure_course_skills_from_syllabus
from app.models.course_skill import CourseSkill
from app.models.skill import Skill


router = APIRouter(prefix="/quiz", tags=["quiz"])


# -------------------------
# Helpers
# -------------------------

def _normalize_topic_slug(topic: Optional[str]) -> Optional[str]:
    """
    Normalize topics to stable slugs:
    - strip
    - lower
    - spaces -> _
    - collapse multiple underscores
    """
    if not isinstance(topic, str):
        return None
    t = topic.strip().lower()
    if not t:
        return None
    t = t.replace(" ", "_")
    t = re.sub(r"_+", "_", t)
    return t


def _resolve_auto_difficulty(db: Session, user_id: int, course_id: int) -> Tuple[str, str]:
    """
    Returns: (difficulty, reason)
    """
    # 1) Αν υπάρχει τελευταίο attempt στο ίδιο course -> adaptive
    last_attempt = (
        db.query(QuizAttempt)
        .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .filter(QuizAttempt.user_id == user_id, Quiz.course_id == course_id)
        .order_by(QuizAttempt.id.desc())
        .first()
    )

    if last_attempt:
        s = float(last_attempt.score or 0.0)
        if s >= 80:
            return "hard", f"attempt_score={s:.0f} => hard"
        if s >= 50:
            return "medium", f"attempt_score={s:.0f} => medium"
        return "easy", f"attempt_score={s:.0f} => easy"

    # 2) Fallback στο prereq-based (το δικό σου)
    prereq_ids = db.query(Prerequisite.prereq_course_id).filter(Prerequisite.course_id == course_id).all()
    prereq_ids = [r[0] for r in prereq_ids]
    if not prereq_ids:
        return "medium", "no_prereqs => medium"

    passed = (
        db.query(Enrollment)
        .filter(Enrollment.user_id == user_id)
        .filter(Enrollment.course_id.in_(prereq_ids))
        .all()
    )

    passed_ids = {e.course_id for e in passed if getattr(e, "status", None) == "passed"}
    missing = [pid for pid in prereq_ids if pid not in passed_ids]
    if missing:
        return "easy", "missing_prereqs => easy"

    grades = [float(e.grade) for e in passed if getattr(e, "status", None) == "passed" and e.grade is not None]
    if not grades:
        return "medium", "passed_prereqs_no_grades => medium"

    avg = sum(grades) / len(grades)
    if avg >= 8.0:
        return "hard", f"avg_prereq_grade={avg:.2f} => hard"
    if avg >= 6.0:
        return "medium", f"avg_prereq_grade={avg:.2f} => medium"
    return "easy", f"avg_prereq_grade={avg:.2f} => easy"


def _get_last_attempt_wrong_topics(db: Session, user_id: int, course_id: int, limit: int = 6) -> list[str]:
    last_attempt = (
        db.query(QuizAttempt)
        .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .filter(QuizAttempt.user_id == user_id, Quiz.course_id == course_id)
        .order_by(QuizAttempt.id.desc())
        .first()
    )
    if not last_attempt:
        return []

    # quiz questions for that quiz
    questions = (
        db.query(QuizQuestion.id, QuizQuestion.correct_option, QuizQuestion.topic)
        .filter(QuizQuestion.quiz_id == last_attempt.quiz_id)
        .all()
    )

    qmap = {q.id: (q.correct_option, q.topic) for q in questions}
    answers = last_attempt.answers or {}

    wrong_topics: set[str] = set()

    for k, selected in answers.items():
        try:
            qid = int(k)
        except Exception:
            continue

        if qid not in qmap:
            continue

        correct, topic = qmap[qid]
        topic = _normalize_topic_slug(topic)
        if not topic:
            continue

        sel = str(selected).strip().upper()
        if sel in {"A", "B", "C", "D"} and sel != correct:
            wrong_topics.add(topic)

    return sorted(list(wrong_topics))[:limit]


def _get_focus_topics_for_course(db: Session, user_id: int, course_id: int, limit: int = 4) -> list[str]:
    """
    Παίρνει topics που ο χρήστης έκανε λάθος στο ΤΕΛΕΥΤΑΙΟ attempt αυτού του course.
    """
    last_attempt = (
        db.query(QuizAttempt)
        .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .filter(QuizAttempt.user_id == user_id, Quiz.course_id == course_id)
        .order_by(QuizAttempt.id.desc())
        .first()
    )
    if not last_attempt:
        return []

    quiz_id = last_attempt.quiz_id
    answers = last_attempt.answers or {}

    questions = (
        db.query(QuizQuestion.id, QuizQuestion.correct_option, QuizQuestion.topic)
        .filter(QuizQuestion.quiz_id == quiz_id)
        .all()
    )

    wrong_topics: list[str] = []
    for qid, correct, topic in questions:
        topic = _normalize_topic_slug(topic)
        if not topic:
            continue
        selected = answers.get(str(qid))
        if not selected:
            continue
        sel = str(selected).strip().upper()
        if sel in {"A", "B", "C", "D"} and sel != correct:
            wrong_topics.append(topic)

    c = Counter(wrong_topics)
    return [t for t, _ in c.most_common(limit)]


def _extract_json_block(text: str) -> str:
    """
    Πολλές φορές το LLM βάζει ```json ...```.
    Παίρνουμε το πρώτο JSON object/array που βρίσκουμε.
    """
    cleaned = re.sub(r"```(?:json)?", "", text, flags=re.IGNORECASE).replace("```", "").strip()

    m_obj = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    m_arr = re.search(r"\[.*\]", cleaned, flags=re.DOTALL)

    if m_obj and (not m_arr or m_obj.start() < m_arr.start()):
        return m_obj.group(0)
    if m_arr:
        return m_arr.group(0)

    return cleaned


def _validate_llm_quiz_payload(
    payload: Any,
    expected_n: int,
    include_explanations: bool,
    allowed_topic_slugs: Optional[set[str]] = None,
) -> List[Dict[str, Any]]:
    """
    Expected JSON format:
    {
      "questions": [
        {
          "question": "...",
          "options": {"A":"..","B":"..","C":"..","D":".."},
          "answer": "B",
          "explanation": "...",   (optional if include_explanations=false)
          "topic": "..."          (REQUIRED & MUST be allowed slug when allowed_topic_slugs provided)
        }
      ]
    }
    """
    if not isinstance(payload, dict) or "questions" not in payload:
        raise ValueError("LLM payload must be an object with 'questions' list")

    questions = payload["questions"]
    if not isinstance(questions, list) or len(questions) == 0:
        raise ValueError("'questions' must be a non-empty list")

    questions = questions[:expected_n]

    normalized: List[Dict[str, Any]] = []
    for q in questions:
        if not isinstance(q, dict):
            continue

        question_text = q.get("question") or q.get("question_text")
        options = q.get("options")
        answer = q.get("answer") or q.get("correct_option")
        explanation = q.get("explanation")

        # ✅ topic normalize + enforce allowed slugs
        topic_raw = q.get("topic")
        topic = _normalize_topic_slug(topic_raw)

        if allowed_topic_slugs is not None:
            # enforce topic exists and is in allowed list
            if not topic:
                continue
            if topic not in allowed_topic_slugs:
                continue
        else:
            # old behavior: allow None
            if not topic:
                topic = None

        if not question_text or not isinstance(question_text, str):
            continue
        if not isinstance(options, dict) or set(options.keys()) != {"A", "B", "C", "D"}:
            continue
        if answer not in {"A", "B", "C", "D"}:
            continue

        if include_explanations is False:
            explanation = None
        else:
            if explanation is not None and not isinstance(explanation, str):
                explanation = None

        normalized.append(
            {
                "question_text": question_text.strip(),
                "options": options,
                "correct_option": answer,
                "explanation": explanation.strip() if isinstance(explanation, str) else None,
                "topic": topic,
            }
        )

    if len(normalized) == 0:
        raise ValueError("No valid questions produced by LLM (topics/options/format invalid)")

    return normalized


def _build_quiz_prompt(
    course: Course,
    difficulty: str,
    n: int,
    include_explanations: bool,
    focus_topics: list[str],
    allowed_topics: list[dict],
) -> str:
    expl = "ΝΑΙ" if include_explanations else "ΟΧΙ"

    focus_line = ", ".join(focus_topics) if focus_topics else "κανένα"

    allowed_line = ", ".join([f"{t['slug']} ({t['name']})" for t in allowed_topics]) if allowed_topics else ""
    allowed_slugs_line = ", ".join([t["slug"] for t in allowed_topics]) if allowed_topics else ""

    if not allowed_topics:
        # πολύ καλύτερα να σκάσει νωρίς αν δεν έχουμε skills, για consistency
        raise ValueError("No allowed topics found for course (course_skills missing?)")

    if focus_topics:
        min_focus = int(round(n * 0.6))
        focus_rules = f"""
FOCUS TOPICS (αδύναμα σημεία χρήστη): {focus_line}

ΚΑΝΟΝΑΣ:
- Τουλάχιστον {min_focus} από τις {n} ερωτήσεις να έχουν topic ΕΝΑ από τα focus topics.
- Για αυτές τις ερωτήσεις, το πεδίο "topic" ΠΡΕΠΕΙ να είναι ακριβώς ένα από: {focus_line}
""".strip()
    else:
        focus_rules = "FOCUS TOPICS: κανένα (γενικό quiz ισορροπημένης κάλυψης ύλης)"

    return f"""
ΕΙΣΑΙ ΚΑΘΗΓΗΤΗΣ ΠΑΝΕΠΙΣΤΗΜΙΟΥ.
ΟΛΕΣ οι ερωτήσεις, επιλογές και επεξηγήσεις ΠΡΕΠΕΙ να είναι ΓΡΑΜΜΕΝΕΣ ΑΠΟΚΛΕΙΣΤΙΚΑ ΣΤΑ ΕΛΛΗΝΙΚΑ.

Φτιάξε quiz για μάθημα πανεπιστημίου.

ΜΑΘΗΜΑ:
- Κωδικός: {course.code}
- Τίτλος: {course.title}
- Περιγραφή: {course.description or ""}

ALLOWED TOPICS (MUST pick one as topic):
{allowed_line}

ΣΗΜΑΝΤΙΚΟ:
- Set "topic" EXACTLY equal to ONE of the slugs (no translation, no Greek, no extra text).
- Allowed slugs: {allowed_slugs_line}

ΑΠΑΙΤΗΣΕΙΣ:
- Δυσκολία: {difficulty}
- Αριθμός ερωτήσεων: {n}
- Κάθε ερώτηση έχει 4 επιλογές (A, B, C, D)
- ΜΟΝΟ multiple choice
- ΜΗΝ χρησιμοποιήσεις αγγλικά
- Να επιστρέψεις ΑΥΣΤΗΡΑ JSON (χωρίς extra κείμενο)
- include_explanations = {expl}

{focus_rules}

ΜΟΡΦΗ JSON:
{{
  "questions": [
    {{
      "question": "Κείμενο ερώτησης στα ελληνικά",
      "options": {{
        "A": "Επιλογή Α",
        "B": "Επιλογή Β",
        "C": "Επιλογή Γ",
        "D": "Επιλογή Δ"
      }},
      "answer": "A | B | C | D",
      "explanation": "Επεξήγηση στα ελληνικά ή null",
      "topic": "ONE_OF_ALLOWED_SLUGS"
    }}
  ]
}}

ΣΗΜΑΝΤΙΚΟ:
- Αν include_explanations = ΟΧΙ → explanation = null
- ΜΗΝ βάλεις topic στα ελληνικά. Topic = slug από τα allowed topics.

- ΜΟΙΡΑΣΕ τις σωστές απαντήσεις ισόρροπα στα A/B/C/D (όχι πολλές φορές ίδια επιλογή).
- ΜΗΝ βάλεις την ίδια σωστή επιλογή πάνω από 2 φορές μέσα στο ίδιο quiz.
""".strip()


def _build_revision_prompt(course: Course, difficulty: str, n: int, topics: list[str]) -> str:
    topics_str = ", ".join(topics) if topics else "γενική επανάληψη"

    return f"""
ΕΙΣΑΙ ΚΑΘΗΓΗΤΗΣ ΠΑΝΕΠΙΣΤΗΜΙΟΥ.
ΟΛΕΣ οι ερωτήσεις, επιλογές και επεξηγήσεις ΠΡΕΠΕΙ να είναι ΓΡΑΜΜΕΝΕΣ ΑΠΟΚΛΕΙΣΤΙΚΑ ΣΤΑ ΕΛΛΗΝΙΚΑ.

Θέλω QUIZ ΕΠΑΝΑΛΗΨΗΣ (revision) για το μάθημα:
- {course.code} — {course.title}

Εστίασε ΣΥΓΚΕΚΡΙΜΕΝΑ στα παρακάτω topics που ο φοιτητής έκανε λάθη:
{topics_str}

ΑΠΑΙΤΗΣΕΙΣ:
- Δυσκολία: {difficulty}
- Αριθμός ερωτήσεων: {n}
- 4 επιλογές (A, B, C, D)
- Μόνο multiple choice
- Επιστροφή ΑΥΣΤΗΡΑ JSON (χωρίς έξτρα κείμενο)

ΜΟΡΦΗ JSON:
{{
  "questions": [
    {{
      "question": "…",
      "options": {{"A":"…","B":"…","C":"…","D":"…"}},
      "answer": "A|B|C|D",
      "explanation": "Σύντομη επεξήγηση στα ελληνικά",
      "topic": "ένα από τα topics"
    }}
  ]
}}

- ΜΟΙΡΑΣΕ τις σωστές απαντήσεις ισόρροπα στα A/B/C/D (όχι πολλές φορές ίδια επιλογή).
- ΜΗΝ βάλεις την ίδια σωστή επιλογή πάνω από 2 φορές μέσα στο ίδιο quiz.
""".strip()


def _get_allowed_course_topics(db: Session, course_id: int, limit: int = 12) -> list[dict]:
    """
    Ensure course_skills exist (from syllabus), then fetch top weighted skills.
    Returns: [{"slug":..., "name":...}, ...]
    """
    # ✅ 1) bootstrap skills αν λείπουν
    ensure_course_skills_from_syllabus(db, course_id)

    # ✅ 2) πάρε skills list για prompt
    rows = (
        db.query(CourseSkill, Skill)
        .join(Skill, Skill.id == CourseSkill.skill_id)
        .filter(CourseSkill.course_id == course_id)
        .order_by(CourseSkill.weight.desc(), Skill.slug.asc())
        .limit(limit)
        .all()
    )

    allowed = [{"slug": sk.slug, "name": sk.name} for cs, sk in rows if sk and sk.slug]
    # normalize slugs just in case
    out: list[dict] = []
    seen: set[str] = set()
    for t in allowed:
        slug = _normalize_topic_slug(t["slug"])
        if not slug or slug in seen:
            continue
        seen.add(slug)
        out.append({"slug": slug, "name": t["name"]})
    return out


# -------------------------
# Endpoints
# -------------------------

@router.post("/generate", response_model=QuizOut, status_code=status.HTTP_201_CREATED)
def generate_quiz(
    payload: QuizGenerateIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    course = db.query(Course).filter(Course.id == payload.course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    # ✅ MUST: ensure course skills + get allowed topics for prompt/validation
    allowed_topics = _get_allowed_course_topics(db, payload.course_id, limit=12)
    allowed_slugs = {t["slug"] for t in allowed_topics}

    if not allowed_topics:
        raise HTTPException(
            status_code=400,
            detail="Course has no skills/topics (course_skills missing). Cannot generate consistent quiz.",
        )

    difficulty = payload.difficulty
    difficulty_reason = None

    if payload.mode == "revision":
        if not payload.revision_topics:
            payload.revision_topics = _get_last_attempt_wrong_topics(db, user.id, payload.course_id)

        payload.num_questions = min(payload.num_questions, 5)
        difficulty = "easy"
        difficulty_reason = "revision_mode => easy"
    else:
        if difficulty == "auto":
            difficulty, difficulty_reason = _resolve_auto_difficulty(db, user.id, payload.course_id)
        else:
            difficulty_reason = f"manual => {difficulty}"

    focus_topics: list[str] = []
    if payload.mode != "revision":
        focus_topics = _get_focus_topics_for_course(db, user.id, payload.course_id, limit=4)

    quiz = Quiz(
        user_id=user.id,
        course_id=payload.course_id,
        difficulty=difficulty,
        num_questions=payload.num_questions,
        difficulty_reason=difficulty_reason,
        mode=payload.mode,
        revision_topics=payload.revision_topics if payload.mode == "revision" else (focus_topics or []),
    )
    db.add(quiz)
    db.commit()
    db.refresh(quiz)

    if payload.mode == "revision":
        prompt = _build_revision_prompt(course, difficulty, payload.num_questions, payload.revision_topics or [])
    else:
        prompt = _build_quiz_prompt(
            course,
            difficulty,
            payload.num_questions,
            payload.include_explanations,
            focus_topics,
            allowed_topics=allowed_topics,
        )

        quiz.revision_topics = focus_topics
        db.commit()
        db.refresh(quiz)

    try:
        raw = chat_answer(
            question="Δημιούργησε quiz σύμφωνα με τις οδηγίες και επέστρεψε μόνο JSON.",
            context=prompt,
        )
        json_str = _extract_json_block(raw)
        llm_payload = json.loads(json_str)

        # ✅ enforce topic slug must be allowed for normal mode
        if payload.mode == "revision":
            questions_norm = _validate_llm_quiz_payload(llm_payload, payload.num_questions, payload.include_explanations)
        else:
            questions_norm = _validate_llm_quiz_payload(
                llm_payload,
                payload.num_questions,
                payload.include_explanations,
                allowed_topic_slugs=allowed_slugs,
            )
    except Exception as e:
        db.query(Quiz).filter(Quiz.id == quiz.id).delete()
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Quiz generation failed: {str(e)}",
        )

    q_rows: List[QuizQuestion] = []
    for q in questions_norm:
        # ✅ normalize topic before saving (critical for aggregates)
        topic_norm = _normalize_topic_slug(q.get("topic"))

        row = QuizQuestion(
            quiz_id=quiz.id,
            question_text=q["question_text"],
            options=q["options"],
            correct_option=q["correct_option"],
            explanation=q["explanation"],
            topic=topic_norm,
        )
        db.add(row)
        q_rows.append(row)

    db.commit()

    out_questions: List[QuizQuestionOut] = []
    for row in q_rows:
        out_questions.append(
            QuizQuestionOut(
                id=row.id,
                question_text=row.question_text,
                options=row.options,
                explanation=row.explanation,
                topic=row.topic,
            )
        )

    safe_topics = [t for t in (getattr(quiz, "revision_topics", []) or []) if t]

    return QuizOut(
        id=quiz.id,
        course_id=quiz.course_id,
        difficulty=quiz.difficulty,
        num_questions=quiz.num_questions,
        questions=out_questions,
        difficulty_reason=getattr(quiz, "difficulty_reason", None),
        mode=getattr(quiz, "mode", "normal"),
        revision_topics=safe_topics if getattr(quiz, "mode", "normal") == "revision" else [],
    )


@router.post("/revision/{course_id}", response_model=QuizOut, status_code=status.HTTP_201_CREATED)
def generate_revision_quiz(
    course_id: int,
    num_questions: int = 5,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    # ✅ keep skills consistent even in revision endpoint (bootstraps if needed)
    _ = _get_allowed_course_topics(db, course_id, limit=12)

    topics = _get_last_attempt_wrong_topics(db, user.id, course_id, limit=6)
    if not topics:
        topics = ["γενική_επανάληψη"]

    # ✅ 1) Κλείδωσε difficulty σε easy για revision
    difficulty = "easy"
    difficulty_reason = "revision_mode => easy"

    quiz = Quiz(
        user_id=user.id,
        course_id=course_id,
        difficulty=difficulty,
        num_questions=num_questions,
        difficulty_reason=difficulty_reason,
        mode="revision",
        revision_topics=topics,
    )
    db.add(quiz)
    db.commit()
    db.refresh(quiz)

    prompt = _build_revision_prompt(course, difficulty, num_questions, topics)

    try:
        raw = chat_answer(
            question="Δημιούργησε quiz επανάληψης και επέστρεψε μόνο JSON.",
            context=prompt,
        )
        json_str = _extract_json_block(raw)
        llm_payload = json.loads(json_str)
        questions_norm = _validate_llm_quiz_payload(llm_payload, num_questions, include_explanations=True)
    except Exception as e:
        db.query(Quiz).filter(Quiz.id == quiz.id).delete()
        db.commit()
        raise HTTPException(status_code=503, detail=f"Revision quiz generation failed: {str(e)}")

    q_rows: list[QuizQuestion] = []
    for q in questions_norm:
        row = QuizQuestion(
            quiz_id=quiz.id,
            question_text=q["question_text"],
            options=q["options"],
            correct_option=q["correct_option"],
            explanation=q["explanation"],
            topic=_normalize_topic_slug(q.get("topic")),
        )
        db.add(row)
        q_rows.append(row)

    db.commit()

    out_questions = [
        QuizQuestionOut(
            id=r.id,
            question_text=r.question_text,
            options=r.options,
            explanation=r.explanation,
            topic=r.topic,
        )
        for r in q_rows
    ]

    safe_topics = [t for t in (getattr(quiz, "revision_topics", []) or []) if t]

    return QuizOut(
        id=quiz.id,
        course_id=quiz.course_id,
        difficulty=quiz.difficulty,
        num_questions=quiz.num_questions,
        questions=out_questions,
        difficulty_reason=quiz.difficulty_reason,
        mode=getattr(quiz, "mode", None),
        revision_topics=safe_topics,
    )


# ✅ ΒΑΛΕ ΑΥΤΟ ΠΑΝΩ (πριν από /{quiz_id})
@router.get("/me", response_model=List[QuizAttemptOut])
def my_attempts(
    course_id: Optional[int] = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = (
        db.query(QuizAttempt)
        .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .filter(QuizAttempt.user_id == user.id)
        .order_by(QuizAttempt.id.desc())
    )
    if course_id:
        q = q.filter(Quiz.course_id == course_id)

    rows = q.limit(50).all()
    return [QuizAttemptOut(id=r.id, quiz_id=r.quiz_id, score=r.score) for r in rows]


# ⛔ ΚΡΑΤΑ ΑΥΤΟ ΚΑΤΩ (μετά το /me)
@router.get("/{quiz_id}", response_model=QuizDetailOut)
def get_quiz(
    quiz_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    quiz = (
        db.query(Quiz)
        .filter(Quiz.id == quiz_id, Quiz.user_id == user.id)
        .first()
    )

    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")

    questions = (
        db.query(QuizQuestion)
        .filter(QuizQuestion.quiz_id == quiz_id)
        .order_by(QuizQuestion.id.asc())
        .all()
    )

    safe_topics = [t for t in (quiz.revision_topics or []) if t]

    return QuizDetailOut(
        id=quiz.id,
        course_id=quiz.course_id,
        difficulty=quiz.difficulty,
        mode=quiz.mode,
        num_questions=quiz.num_questions,
        revision_topics=safe_topics if quiz.mode == "revision" else [],
        questions=[
            QuizQuestionOut(
                id=q.id,
                question_text=q.question_text,
                options=q.options,
                explanation=q.explanation,
                topic=q.topic,
            )
            for q in questions
        ],
    )


@router.post("/{quiz_id}/submit", response_model=QuizSubmitOutWithDetails)
def submit_quiz(
    quiz_id: int,
    payload: QuizSubmitIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id, Quiz.user_id == user.id).first()
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found")

    questions = (
        db.query(QuizQuestion)
        .filter(QuizQuestion.quiz_id == quiz_id)
        .order_by(QuizQuestion.id.asc())
        .all()
    )
    if not questions:
        raise HTTPException(status_code=400, detail="Quiz has no questions")

    q_by_id = {q.id: q for q in questions}
    total = len(questions)

    filtered_answers: Dict[int, str] = {}
    for qid, opt in payload.answers.items():
        if qid in q_by_id:
            if opt is None:
                continue
            opt_norm = opt.strip().upper()
            if opt_norm in {"A", "B", "C", "D"}:
                filtered_answers[qid] = opt_norm

    correct = 0
    results: List[QuizQuestionResultOut] = []

    for q in questions:
        selected = filtered_answers.get(q.id)
        is_correct = (selected is not None and selected == q.correct_option)

        if is_correct:
            correct += 1

        results.append(
            QuizQuestionResultOut(
                question_id=q.id,
                selected_option=selected,
                correct_option=q.correct_option,
                is_correct=is_correct,
                explanation=q.explanation,
                topic=q.topic,  # topic comes already normalized from question creation
            )
        )

    score = round((correct / total) * 100.0, 2)

    attempt = QuizAttempt(
        quiz_id=quiz_id,
        user_id=user.id,
        answers={str(k): v for k, v in filtered_answers.items()},
        score=score,
        results=[{"question_id": r.question_id, "correct": bool(r.is_correct)} for r in results],
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)

    # -------------------------
    # REVISION CLEAR LOGIC (debug + course signal)
    # -------------------------
    if quiz.mode == "revision" and score >= 60:
        # debug log
        print(f"User {user.id} cleared revision for course {quiz.course_id} (attempt_id={attempt.id}, score={score})")

        # Προαιρετικό: αν έχεις πεδίο στο Enrollment / CourseProgress κτλ, ενημέρωσέ το εδώ.
        # (Δεν το κάνω επειδή δεν ξέρω το μοντέλο σου—το σωστό fix είναι στο recommendations/dashboard aggregation.)

    return QuizSubmitOutWithDetails(
        quiz_id=quiz_id,
        score=score,
        total_questions=total,
        correct_count=correct,
        results=results,
    )