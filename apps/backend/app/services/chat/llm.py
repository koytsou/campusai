# app/services/chat/llm.py
from app.core.openai_chat import chat_answer

NO_INFO = "Δεν υπάρχει αρκετή πληροφορία στα διαθέσιμα δεδομένα."

FACTS_ONLY_KEYS = [
    "ύλη", "υλη", "syllabus",
    "εβδομάδ", "εβδομαδ", "week",
    "learning outcome", "outcomes", "στόχ", "στοχ",
    "ενότητ", "ενοτητ",
    "topics", "topic",
    "περιλαμβάνει", "περιλαμβαν",
    "προαπαι", "prereq", "prerequisite",
    "ects", "gpa", "πρόοδο", "προοδο",
    "δήλωσ", "δηλωσ", "μπορώ να πάρω", "μπορω να παρω",
    "attempt", "προσπάθει", "προσπαθει",
]

def _is_facts_only_question(q: str) -> bool:
    ql = (q or "").lower()
    return any(k in ql for k in FACTS_ONLY_KEYS)


def llm_answer(
    question: str,
    campus_ctx: str,
    general_ctx: str,
    mode: str,
    allow_general_fallback: bool = True,
) -> str:
    campus_ctx = (campus_ctx or "").strip()
    general_ctx = (general_ctx or "").strip()

    if mode == "general":
        return chat_answer(
            question=question,
            context=general_ctx or campus_ctx,
            mode="general",
        )

    if mode == "department_general":
        return chat_answer(
            question=question,
            context=general_ctx,
            mode="department_general",
        )

    if mode == "campus":
        return chat_answer(
            question=question,
            context=campus_ctx or general_ctx,
            mode="campus",
        )

    ans = chat_answer(
        question=question,
        context=campus_ctx or general_ctx,
        mode="campus",
    )

    if not allow_general_fallback:
        return ans

    if _is_facts_only_question(question):
        return ans

    if ans.strip() == NO_INFO:
        return chat_answer(
            question=question,
            context=general_ctx or campus_ctx,
            mode="general",
        )

    return ans