import re
import unicodedata
from typing import Optional
from difflib import SequenceMatcher
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.course import Course
from app.models.program import Program


COURSE_CODE_RE = re.compile(r"\b([A-Za-z]{2,}\d{3,})\b")


def _normalize_text(text: str) -> str:
    text = (text or "").strip().lower()
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _tokenize(text: str) -> list[str]:
    return [t for t in _normalize_text(text).split() if t]


def _token_overlap_score(a: str, b: str) -> float:
    ta = set(_tokenize(a))
    tb = set(_tokenize(b))

    if not ta or not tb:
        return 0.0

    common = ta & tb
    if not common:
        return 0.0

    return len(common) / max(len(ta), len(tb))


def _best_contains_score(title_norm: str, target_norm: str) -> float:
    if not title_norm or not target_norm:
        return 0.0

    if title_norm == target_norm:
        return 1.0

    if title_norm in target_norm:
        return 0.95

    if target_norm in title_norm:
        return 0.90

    return 0.0


def extract_course_code(text: str) -> Optional[str]:
    m = COURSE_CODE_RE.search(text or "")
    return m.group(1).upper() if m else None


def looks_like_course_code(text: str) -> bool:
    t = (text or "").strip().upper()
    return bool(re.fullmatch(r"[A-Z]{2,}\d{3,}", t))


def is_just_course_code(text: str) -> bool:
    t = (text or "").strip()
    return bool(re.fullmatch(r"[A-Za-z]{2,}\d{3,}", t))


def extract_program_code(text: str) -> Optional[str]:
    if not text:
        return None
    m = re.search(r"\b([a-zA-Z]{2,6}\-[a-zA-Z]{2,6})\b", text)
    if not m:
        return None
    return m.group(1).strip().upper()


def extract_course_reference_phrase(text: str) -> str:
    q = _normalize_text(text)

    markers = [
        "στο μαθημα",
        "στο",
        "στη",
        "για το μαθημα",
        "για το",
        "για τη",
        "για την",
    ]

    out = q
    for marker in markers:
        if marker in q:
            out = q.split(marker, 1)[1].strip()
            break

    noise_words = {
        "μαθημα",
        "το",
        "τη",
        "την",
        "μου",
        "εχω",
        "πηρα",
        "βαθμο",
        "βαθμος",
        "προαπαιτουμενα",
        "υλη",
        "δηλωσω",
        "μπορω",
        "τι",
        "ποια",
        "ειναι",
        "εχει",
    }

    tokens = [t for t in out.split() if t not in noise_words]
    cleaned = " ".join(tokens).strip()

    return cleaned or q


def resolve_program_id(db: Session, program_code: Optional[str]) -> Optional[int]:
    if not program_code:
        return None
    normalized = program_code.replace(" ", "").upper()
    p = db.query(Program).filter(func.upper(Program.code) == normalized).first()
    return p.id if p else None


def resolve_course_id(
    db: Session,
    course_id: Optional[int],
    course_code: Optional[str],
    program_id: Optional[int],
) -> Optional[int]:
    if course_id:
        return course_id
    if not course_code:
        return None

    normalized = course_code.replace("-", "").replace(" ", "").strip().upper()

    q = db.query(Course)
    if program_id:
        q = q.filter(Course.program_id == program_id)

    courses = q.all()
    if not courses:
        return None

    for c in courses:
        db_code = (c.code or "").replace("-", "").replace(" ", "").upper()
        if db_code == normalized:
            return c.id

    best_id: Optional[int] = None
    best_score = 0.0
    for c in courses:
        db_code = (c.code or "").replace("-", "").replace(" ", "").upper()
        score = SequenceMatcher(None, db_code, normalized).ratio()
        if score > best_score:
            best_score = score
            best_id = c.id

    if best_id and best_score >= 0.75:
        return best_id
    return None


def resolve_course_candidates_from_text(
    db: Session,
    text: str,
    program_id: Optional[int],
    limit: int = 5,
) -> list[tuple[int, str, str, float]]:
    """
    Επιστρέφει candidate courses ως:
    [(course_id, code, title, score), ...]
    """
    if not text:
        return []

    q = db.query(Course)
    if program_id:
        q = q.filter(Course.program_id == program_id)

    courses = q.all()
    if not courses:
        return []

    question_norm = _normalize_text(text)
    target_norm = extract_course_reference_phrase(text) or question_norm
    results: list[tuple[int, str, str, float]] = []

    for c in courses:
        title_norm = _normalize_text(c.title or "")
        code_norm = _normalize_text(c.code or "")

        score = 0.0

        # 1. Exact / high confidence code match
        if code_norm and code_norm in target_norm:
            score = 1.0

        else:
            # 2. Strong contains-based score
            contains_score = _best_contains_score(title_norm, target_norm)

            # 3. Token overlap
            overlap_score = _token_overlap_score(title_norm, target_norm)

            # 4. Fuzzy fallback
            fuzzy_title = SequenceMatcher(None, title_norm, target_norm).ratio() if title_norm else 0.0
            fuzzy_code = SequenceMatcher(None, code_norm, target_norm).ratio() if code_norm else 0.0
            fuzzy_score = max(fuzzy_title, fuzzy_code)

            # Weighted final score
            score = max(
                contains_score,
                0.75 * overlap_score + 0.25 * fuzzy_score,
                fuzzy_score,
            )

        if score >= 0.55:
            results.append((c.id, c.code or "", c.title or "", float(score)))

    results.sort(key=lambda x: (-x[3], x[1], x[2]))
    return results[:limit]


def resolve_course_id_from_text(
    db: Session,
    text: str,
    program_id: Optional[int],
) -> Optional[int]:
    candidates = resolve_course_candidates_from_text(db, text, program_id, limit=5)
    if not candidates:
        return None

    best_id, _, _, best_score = candidates[0]

    if best_score >= 0.85:
        return best_id

    return None