# app/services/career/align.py
from __future__ import annotations

from typing import Dict, List, Optional, Tuple
from collections import defaultdict

from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.skill import Skill
from app.models.quiz import QuizAttempt, QuizQuestion


def _norm(s: str) -> str:
    return (s or "").strip().lower()


def topic_to_skill_slug(db: Session, topic: str) -> Optional[str]:
    """
    Map quiz topic -> Skill.slug using:
    - exact slug
    - exact name
    - aliases jsonb
    """
    t = _norm(topic)
    if not t:
        return None

    # 1) slug exact
    sk = db.query(Skill).filter(func.lower(Skill.slug) == t).first()
    if sk:
        return sk.slug

    # 2) name exact
    sk = db.query(Skill).filter(func.lower(Skill.name) == t).first()
    if sk:
        return sk.slug

    # 3) aliases contains (simple scan; ok for MVP)
    # (αν μεγαλώσει, κάνουμε GIN index και query σε JSONB)
    all_skills = db.query(Skill).all()
    for s in all_skills:
        aliases = s.aliases or []
        for a in aliases:
            if _norm(str(a)) == t:
                return s.slug

    return None


def compute_user_topic_accuracy(db: Session, user_id: int, limit_attempts: int = 80) -> Dict[str, Tuple[float, int]]:
    """
    Returns: topic -> (accuracy 0..1, n_questions)
    """
    attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == user_id)
        .order_by(QuizAttempt.id.desc())
        .limit(limit_attempts)
        .all()
    )
    if not attempts:
        return {}

    quiz_ids = list({a.quiz_id for a in attempts})
    questions = db.query(QuizQuestion).filter(QuizQuestion.quiz_id.in_(quiz_ids)).all()

    # qid -> (correct_option, topic)
    qmap = {q.id: (q.correct_option, q.topic) for q in questions}

    correct = defaultdict(int)
    total = defaultdict(int)

    for a in attempts:
        answers = a.answers or {}
        for k, selected in answers.items():
            try:
                qid = int(k)
            except Exception:
                continue
            if qid not in qmap:
                continue

            corr, topic = qmap[qid]
            if not topic:
                continue
            t = str(topic).strip()
            if not t or t.lower() == "null":
                continue

            total[t] += 1
            if isinstance(selected, str) and selected.strip().upper() == str(corr).strip().upper():
                correct[t] += 1

    out: Dict[str, Tuple[float, int]] = {}
    for t, n in total.items():
        if n <= 0:
            continue
        out[t] = (correct[t] / n, n)
    return out


def career_alignment_report(
    db: Session,
    user_id: int,
    role_slug: str,
    required_skill_slugs: List[str],
    *,
    min_samples: int = 3,
) -> Dict[str, object]:
    """
    Returns a structured report you can render in deterministic answer.
    """
    topic_acc = compute_user_topic_accuracy(db, user_id=user_id, limit_attempts=80)

    # aggregate skill stats from topics
    skill_correct = defaultdict(float)
    skill_total = defaultdict(int)

    for topic, (acc, n) in topic_acc.items():
        sk_slug = topic_to_skill_slug(db, topic)
        if not sk_slug:
            continue
        # weighted by samples
        skill_correct[sk_slug] += acc * n
        skill_total[sk_slug] += n

    def skill_level(slug: str) -> Tuple[str, Optional[float], int]:
        n = skill_total.get(slug, 0)
        if n < min_samples:
            return ("no_data", None, n)
        a = skill_correct[slug] / n if n else None
        if a is None:
            return ("no_data", None, n)
        if a >= 0.65:
            return ("strong", a, n)
        if a >= 0.45:
            return ("ok", a, n)
        return ("weak", a, n)

    strengths = []
    weaknesses = []
    missing = []

    for slug in required_skill_slugs:
        lvl, a, n = skill_level(slug)
        if lvl == "strong":
            strengths.append((slug, a, n))
        elif lvl == "ok":
            weaknesses.append((slug, a, n))  # το βάζουμε “needs work”
        elif lvl == "weak":
            weaknesses.append((slug, a, n))
        else:
            missing.append((slug, None, n))

    # score: strong=1, ok=0.6, weak=0.2, no_data=0
    score = 0.0
    for slug in required_skill_slugs:
        lvl, a, n = skill_level(slug)
        if lvl == "strong":
            score += 1.0
        elif lvl == "ok":
            score += 0.6
        elif lvl == "weak":
            score += 0.2
        else:
            score += 0.0
    score = score / max(1, len(required_skill_slugs))

    return {
        "role": role_slug,
        "score": score,  # 0..1
        "strengths": strengths,
        "weaknesses": weaknesses,
        "missing": missing,
    }


def _tokenize_slugish(text: str) -> list[str]:
    if not text:
        return []
    s = (
        text.strip()
        .lower()
        .replace("-", "_")
        .replace(" ", "_")
    )
    parts = [p for p in s.split("_") if p]
    return parts


def _term_match_score(skill_slug: str, match_terms: list[str]) -> float:
    """
    Heuristic score 0..1 based on token overlap / substring matching.
    """
    slug_norm = (skill_slug or "").strip().lower()
    if not slug_norm:
        return 0.0

    slug_tokens = set(_tokenize_slugish(slug_norm))
    if not slug_tokens:
        return 0.0

    best = 0.0

    for term in match_terms or []:
        t = (term or "").strip().lower()
        if not t:
            continue

        term_tokens = set(_tokenize_slugish(t))

        # exact / substring boost
        if t == slug_norm or t in slug_norm or slug_norm in t:
            best = max(best, 1.0)
            continue

        # token overlap
        overlap = slug_tokens.intersection(term_tokens)
        if overlap:
            score = len(overlap) / max(1, len(term_tokens))
            best = max(best, score)

    return min(best, 1.0)


def explain_role_match_from_profile(
    student_profile: Dict[str, float],
    role_skill_weights: Dict[str, float],
    match_terms: list[str] | None = None,
) -> Dict[str, list]:
    """
    Explainability based on actual student skills, not only canonical role skill slugs.
    """
    strengths = []
    moderate = []
    gaps = []

    # 1) canonical exact matches
    for slug, weight in role_skill_weights.items():
        val = float(student_profile.get(slug, 0.0))
        row = {
            "skill": slug,
            "student_score": round(val, 3),
            "role_weight": round(float(weight), 3),
        }

        if val >= 0.65:
            strengths.append(row)
        elif val >= 0.4:
            moderate.append(row)
        else:
            gaps.append(row)

    # 2) fallback matches from actual student skill slugs
    extra_matches = []
    if match_terms:
        for student_skill_slug, student_val in student_profile.items():
            rel = _term_match_score(student_skill_slug, match_terms)
            if rel <= 0:
                continue

            extra_matches.append(
                {
                    "skill": student_skill_slug,
                    "student_score": round(float(student_val), 3),
                    "role_weight": round(float(rel), 3),
                }
            )

    # avoid duplicates with canonical skills
    canonical_names = {x["skill"] for x in strengths + moderate + gaps}
    extra_matches = [x for x in extra_matches if x["skill"] not in canonical_names]

    for row in extra_matches:
        val = row["student_score"]
        if val >= 0.65:
            strengths.append(row)
        elif val >= 0.4:
            moderate.append(row)
        else:
            gaps.append(row)

    strengths.sort(key=lambda x: (-x["student_score"], -x["role_weight"], x["skill"]))
    moderate.sort(key=lambda x: (-x["student_score"], -x["role_weight"], x["skill"]))
    gaps.sort(key=lambda x: (x["student_score"], -x["role_weight"], x["skill"]))

    return {
        "strengths": strengths[:6],
        "moderate": moderate[:6],
        "gaps": gaps[:6],
    }


def score_role_against_profile(
    student_profile: Dict[str, float],
    role_skill_weights: Dict[str, float],
    match_terms: list[str] | None = None,
) -> float:
    """
    Weighted average match score: 0..1
    Combines:
    - exact canonical skill match
    - fallback term/keyword similarity against student's real skill slugs
    """
    if not role_skill_weights and not match_terms:
        return 0.0

    total_weight = 0.0
    score = 0.0

    # 1) canonical exact matching
    for skill_slug, weight in role_skill_weights.items():
        total_weight += float(weight)
        score += student_profile.get(skill_slug, 0.0) * float(weight)

    base_score = (score / total_weight) if total_weight > 0 else 0.0

    # 2) fallback semantic-ish matching on actual student skill slugs
    fallback = 0.0
    fallback_weight = 0.0

    if match_terms:
        for student_skill_slug, student_val in student_profile.items():
            rel = _term_match_score(student_skill_slug, match_terms)
            if rel <= 0:
                continue
            fallback += float(student_val) * rel
            fallback_weight += rel

    fallback_score = (fallback / fallback_weight) if fallback_weight > 0 else 0.0

    # prefer exact if available, otherwise use blended fallback
    if base_score > 0 and fallback_score > 0:
        return (0.65 * base_score) + (0.35 * fallback_score)
    if base_score > 0:
        return base_score
    return fallback_score


def explain_role_match(
    student_profile: Dict[str, float],
    role_skill_weights: Dict[str, float],
) -> Dict[str, list]:
    """
    Returns strengths / gaps for explainability.
    """
    strengths = []
    moderate = []
    gaps = []

    for slug, weight in role_skill_weights.items():
        val = float(student_profile.get(slug, 0.0))

        row = {
            "skill": slug,
            "student_score": round(val, 3),
            "role_weight": round(float(weight), 3),
        }

        if val >= 0.65:
            strengths.append(row)
        elif val >= 0.4:
            moderate.append(row)
        else:
            gaps.append(row)

    strengths.sort(key=lambda x: (-x["student_score"], -x["role_weight"], x["skill"]))
    moderate.sort(key=lambda x: (-x["student_score"], -x["role_weight"], x["skill"]))
    gaps.sort(key=lambda x: (x["student_score"], -x["role_weight"], x["skill"]))

    return {
        "strengths": strengths[:5],
        "moderate": moderate[:5],
        "gaps": gaps[:5],
    }


def rank_roles_for_student(
    student_profile: Dict[str, float],
    roles: Dict[str, dict],
) -> list[dict]:
    out = []

    for role_slug, meta in roles.items():
        role_skills = meta.get("skills", {})
        match_terms = meta.get("match_terms", [])

        score = score_role_against_profile(
            student_profile,
            role_skills,
            match_terms=match_terms,
        )
        expl = explain_role_match_from_profile(
            student_profile,
            role_skills,
            match_terms=match_terms,
        )

        out.append(
            {
                "role_slug": role_slug,
                "label": meta.get("label", role_slug),
                "description": meta.get("description"),
                "score": round(score, 4),
                "strengths": expl["strengths"],
                "moderate": expl["moderate"],
                "gaps": expl["gaps"],
            }
        )

    out.sort(key=lambda x: (-x["score"], x["label"]))
    return out