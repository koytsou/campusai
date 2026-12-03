# app/services/chat/skill_mapping.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple, List

from sqlalchemy.orm import Session
from app.models.skill import Skill


def _strip_accents(s: str) -> str:
    # minimal + safe: καλύπτει τα πιο συχνά ελληνικά (ά -> α κλπ)
    repl = {
        "ά": "α", "έ": "ε", "ή": "η", "ί": "ι", "ό": "ο", "ύ": "υ", "ώ": "ω",
        "Ά": "α", "Έ": "ε", "Ή": "η", "Ί": "ι", "Ό": "ο", "Ύ": "υ", "Ώ": "ω",
        "ϊ": "ι", "ΐ": "ι", "ϋ": "υ", "ΰ": "υ",
    }
    return "".join(repl.get(ch, ch) for ch in s)


def norm(s: Optional[str]) -> str:
    if not s:
        return ""
    x = s.strip().lower()
    x = _strip_accents(x)
    # ενοποίηση separators
    x = x.replace("_", " ").replace("-", " ")
    x = " ".join(x.split())
    return x


@dataclass(frozen=True)
class SkillHit:
    skill_id: int
    slug: str
    name: str


def build_skill_lookup(db: Session) -> Dict[str, SkillHit]:
    """
    key: normalized token (slug/name/alias)
    value: SkillHit
    """
    rows: List[Skill] = db.query(Skill).all()
    lookup: Dict[str, SkillHit] = {}

    for sk in rows:
        hit = SkillHit(skill_id=sk.id, slug=sk.slug, name=sk.name)

        # slug
        k = norm(sk.slug)
        if k:
            lookup.setdefault(k, hit)

        # name
        k = norm(sk.name)
        if k:
            lookup.setdefault(k, hit)

        # aliases jsonb list
        aliases = sk.aliases or []
        if isinstance(aliases, list):
            for a in aliases:
                if isinstance(a, str):
                    k = norm(a)
                    if k:
                        lookup.setdefault(k, hit)

    return lookup


def map_topic_to_skill(db: Session, topic: Optional[str], lookup: Optional[Dict[str, SkillHit]] = None) -> Optional[SkillHit]:
    """
    Επιστρέφει canonical skill αν μπορεί να το κάνει match.
    """
    t = norm(topic)
    if not t:
        return None

    if lookup is None:
        lookup = build_skill_lookup(db)

    # direct
    if t in lookup:
        return lookup[t]

    # light heuristics (πολύ safe):
    # π.χ. "βρόχοι for", "for loops" -> δοκίμασε κάθε token
    tokens = t.split()
    for tok in tokens:
        if tok in lookup:
            return lookup[tok]

    return None