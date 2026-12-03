# app/services/skills/autofill.py
from __future__ import annotations

import re
from typing import Optional, List

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models.document import Document
from app.models.skill import Skill
from app.models.course_skill import CourseSkill


def _slugify(s: str) -> str:
    s = (s or "").strip().lower()
    s = re.sub(r"[^\w\s-]", "", s, flags=re.UNICODE)
    s = re.sub(r"[\s]+", "_", s)
    s = re.sub(r"[_-]+", "_", s)
    return s.strip("_")


def _doc_text(doc: Document) -> str:
    return (
        (getattr(doc, "extracted_text", None) or "")
        or (doc.content or "")
    ).strip()


def _select_syllabus_doc(db: Session, course_id: int) -> Optional[Document]:
    docs = (
        db.query(Document)
        .filter(Document.course_id == course_id)
        .all()
    )

    if not docs:
        return None

    keywords = [
        "syllabus",
        "ύλη",
        "course outline",
        "περιεχόμενα",
    ]

    # 1) title heuristic
    for d in docs:
        title = (d.title or "").lower()
        if any(k in title for k in keywords):
            return d

    # 2) week pattern on extracted text or content
    week_re = re.compile(r"(εβδομάδα\s*\d+|week\s*\d+)", re.IGNORECASE)
    for d in docs:
        text = _doc_text(d)
        if text and week_re.search(text):
            return d

    # 3) fallback -> longest usable text
    docs_sorted = sorted(
        docs,
        key=lambda x: len(_doc_text(x)),
        reverse=True,
    )
    return docs_sorted[0] if docs_sorted else None


def _extract_candidate_topics_from_syllabus(text: str, max_items: int = 24) -> List[str]:
    """
    Cheap extractor:
    1) Εβδομάδα X: Topic
    2) bullets
    3) numbered headings (1. Topic, 1) Topic)
    4) fallback: short heading-like lines
    """
    if not text:
        return []

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    topics: List[str] = []

    # 1) Εβδομάδα X: ...
    week_re = re.compile(r"^εβδομ(άδα|αδα)\s*\d+\s*:\s*(.+)$", re.IGNORECASE)
    for ln in lines:
        m = week_re.match(ln)
        if m:
            t = m.group(2).strip()
            if t and len(t) <= 120:
                topics.append(t)

    # 2) bullets
    for ln in lines:
        if ln.startswith(("-", "•", "*")):
            t = ln.lstrip("-•*").strip()
            if t and 3 <= len(t) <= 120:
                topics.append(t)

    # 3) numbered headings
    numbered_re = re.compile(r"^\d+[\.\)]\s+(.+)$")
    for ln in lines:
        m = numbered_re.match(ln)
        if m:
            t = m.group(1).strip()
            if t and 3 <= len(t) <= 120:
                topics.append(t)

    # 4) fallback: heading-like short lines
    if not topics:
        bad_words = {
            "πανεπιστήμιο",
            "τμήμα",
            "department",
            "university",
            "copyright",
            "chapter",
            "κεφάλαιο",
        }

        for ln in lines:
            low = ln.lower()

            if len(ln) < 4 or len(ln) > 80:
                continue

            if re.fullmatch(r"[\d\W_]+", ln):
                continue

            if any(w in low for w in bad_words):
                continue

            # heading-like:
            # - όχι πολλές τελείες
            # - όχι τεράστια πρόταση
            # - λίγες λέξεις
            if ln.count(".") > 1:
                continue

            words = ln.split()
            if 1 <= len(words) <= 10:
                topics.append(ln)

    # dedup preserving order
    seen = set()
    out: List[str] = []

    for t in topics:
        clean = t.strip(" :-–—")
        key = clean.lower()
        if not clean or key in seen:
            continue
        seen.add(key)
        out.append(clean)

    return out[:max_items]


def _get_or_create_skill(
    db: Session,
    *,
    name: str,
    slug: str,
    category: Optional[str],
    aliases: list[str],
) -> Optional[Skill]:
    """
    Safe get-or-create για Skill.slug με προστασία από race conditions.
    - Πρώτα query.
    - Μετά insert μέσα σε SAVEPOINT.
    - Αν σκάσει IntegrityError, rollback στο savepoint + re-query.
    """
    sk = db.query(Skill).filter(Skill.slug == slug).first()
    if sk:
        return sk

    sk = Skill(
        name=name,
        slug=slug,
        category=category,
        aliases=aliases or [name],
        description=None,
    )

    try:
        with db.begin_nested():
            db.add(sk)
            db.flush()
        return sk
    except IntegrityError:
        db.rollback()
        return db.query(Skill).filter(Skill.slug == slug).first()


def _get_or_create_course_skill(
    db: Session,
    *,
    course_id: int,
    skill_id: int,
    weight: float,
    level: str,
) -> Optional[CourseSkill]:
    """
    Safe get-or-create για (course_id, skill_id) με προστασία από race.
    """
    cs = (
        db.query(CourseSkill)
        .filter(CourseSkill.course_id == course_id, CourseSkill.skill_id == skill_id)
        .first()
    )
    if cs:
        return cs

    cs = CourseSkill(
        course_id=course_id,
        skill_id=skill_id,
        weight=float(weight),
        level=level,
    )

    try:
        with db.begin_nested():
            db.add(cs)
            db.flush()
        return cs
    except IntegrityError:
        db.rollback()
        return (
            db.query(CourseSkill)
            .filter(CourseSkill.course_id == course_id, CourseSkill.skill_id == skill_id)
            .first()
        )


def ensure_course_skills_from_syllabus(
    db: Session,
    course_id: int,
    *,
    default_category: Optional[str] = None,
    default_level: str = "intro",
    default_weight: float = 0.2,
) -> int:
    """
    Αν το course έχει ήδη course_skills -> δεν κάνει τίποτα.
    Αλλιώς:
      - βρίσκει 1 syllabus doc (με selector)
      - κάνει extract topics -> skills
      - κάνει safe upsert skills + course_skills
    """
    existing = (
        db.query(CourseSkill.id)
        .filter(CourseSkill.course_id == course_id)
        .limit(1)
        .all()
    )
    if existing:
        return 0

    doc = _select_syllabus_doc(db, course_id)
    text = _doc_text(doc) if doc else ""

    if not doc or not text:
        return 0

    topics = _extract_candidate_topics_from_syllabus(text, max_items=16)

    print("DEBUG autofill course_id =", course_id)
    print("DEBUG selected_doc =", doc.id if doc else None, doc.title if doc else None)
    print("DEBUG text_len =", len(text))
    print("DEBUG topics =", topics)

    if not topics:
        return 0

    created = 0

    weights: List[float] = []
    for i in range(len(topics)):
        w = max(0.10, float(default_weight) + (0.08 - 0.01 * i))
        weights.append(w)

    for t, w in zip(topics, weights):
        slug = _slugify(t)
        if not slug:
            continue

        sk = _get_or_create_skill(
            db,
            name=t,
            slug=slug,
            category=default_category,
            aliases=[t],
        )
        if not sk:
            continue

        cs_before = (
            db.query(CourseSkill.id)
            .filter(CourseSkill.course_id == course_id, CourseSkill.skill_id == sk.id)
            .first()
        )

        cs = _get_or_create_course_skill(
            db,
            course_id=course_id,
            skill_id=sk.id,
            weight=float(w),
            level=default_level,
        )

        if cs and not cs_before:
            created += 1

    return created