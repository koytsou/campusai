from app.core.db import SessionLocal
from app.models.skill import Skill

def slugify(x: str) -> str:
    return (x or "").strip().lower().replace(" ", "_")

SEED = [
    ("Loops", "programming", ["Βρόχοι", "loop", "for", "while"]),
    ("Lists", "programming", ["Λίστες", "arrays", "list"]),
    ("Functions", "programming", ["Συναρτήσεις", "function", "def"]),
    ("Logic", "programming", ["Λογική", "boolean logic"]),
]

db = SessionLocal()
try:
    for name, cat, aliases in SEED:
        slug = slugify(name)
        s = db.query(Skill).filter(Skill.slug == slug).first()
        if not s:
            s = Skill(name=name, slug=slug, category=cat, aliases=aliases)
            db.add(s)
    db.commit()
finally:
    db.close()

print("OK")