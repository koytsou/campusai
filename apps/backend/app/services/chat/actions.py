from typing import List, Optional

from app.schemas.chat import ChatActionOut
from app.services.chat.state import ChatIntent


def suggest_next_actions(
    intent: ChatIntent,
    course_id: Optional[int] = None,
    has_weak_topics: bool = False,
) -> List[ChatActionOut]:
    actions: List[ChatActionOut] = []

    if intent in {ChatIntent.COURSE_OVERVIEW, ChatIntent.WHY_COURSE} and course_id:
        actions.append(ChatActionOut(type="ask_followup", label="Δες ύλη", payload="τι ύλη έχει;"))
        actions.append(ChatActionOut(type="ask_followup", label="Δες προαπαιτούμενα", payload="τι προαπαιτούμενα έχει;"))
        actions.append(ChatActionOut(type="ask_followup", label="Μπορώ να το δηλώσω;", payload="μπορώ να το δηλώσω;"))

    elif intent == ChatIntent.SYLLABUS and course_id:
        actions.append(ChatActionOut(type="ask_followup", label="Σε τι χρησιμεύει;", payload="σε τι χρησιμεύει;"))
        actions.append(ChatActionOut(type="ask_followup", label="Δες προαπαιτούμενα", payload="τι προαπαιτούμενα έχει;"))
        actions.append(ChatActionOut(type="ask_followup", label="Μπορώ να το δηλώσω;", payload="μπορώ να το δηλώσω;"))

    elif intent == ChatIntent.PREREQS and course_id:
        actions.append(ChatActionOut(type="ask_followup", label="Τι μου λείπει;", payload="τι μου λείπει;"))
        actions.append(ChatActionOut(type="ask_followup", label="Μπορώ να το δηλώσω;", payload="μπορώ να το δηλώσω;"))
        actions.append(ChatActionOut(type="ask_followup", label="Σε τι χρησιμεύει;", payload="σε τι χρησιμεύει;"))

    elif intent == ChatIntent.MISSING_PREREQS and course_id:
        actions.append(ChatActionOut(type="ask_followup", label="Δες προαπαιτούμενα", payload="τι προαπαιτούμενα έχει;"))
        actions.append(ChatActionOut(type="ask_followup", label="Πες μου για το μάθημα", payload="πες μου για το μάθημα"))
        actions.append(ChatActionOut(type="ask_followup", label="Σε τι χρησιμεύει;", payload="σε τι χρησιμεύει;"))

    elif intent == ChatIntent.ELIGIBILITY and course_id:
        actions.append(ChatActionOut(type="ask_followup", label="Τι μου λείπει;", payload="τι μου λείπει;"))
        actions.append(ChatActionOut(type="ask_followup", label="Δες προαπαιτούμενα", payload="τι προαπαιτούμενα έχει;"))
        actions.append(ChatActionOut(type="ask_followup", label="Δες ύλη", payload="τι ύλη έχει;"))

    elif intent == ChatIntent.COURSE_GRADE and course_id:
        actions.append(ChatActionOut(type="ask_followup", label="Από πού βγαίνει ο βαθμός;", payload="από πού βγαίνει αυτός ο βαθμός;"))
        actions.append(ChatActionOut(type="ask_followup", label="Δες attempts", payload="πες μου τα attempts"))
        actions.append(ChatActionOut(type="ask_followup", label="Πες μου για το μάθημα", payload="πες μου για το μάθημα"))

    elif intent in {ChatIntent.ATTEMPTS, ChatIntent.LAST_ATTEMPT} and course_id:
        actions.append(ChatActionOut(type="ask_followup", label="Δες τελευταίο attempt", payload="last attempt"))
        actions.append(ChatActionOut(type="ask_followup", label="Πες μου πού υστερώ", payload="σε τι υστερώ;"))
        if has_weak_topics:
            actions.append(ChatActionOut(type="ask_followup", label="Φτιάξε study plan", payload="φτιάξε μου study plan"))

    elif intent == ChatIntent.STUDY_PLAN and course_id:
        actions.append(ChatActionOut(type="ask_followup", label="Δες attempts", payload="πες μου τα attempts"))
        actions.append(ChatActionOut(type="ask_followup", label="Δες ύλη", payload="τι ύλη έχει;"))

    elif intent == ChatIntent.COURSE_RECOMMENDATION:
        actions.append(ChatActionOut(type="ask_followup", label="Θέλω backend", payload="θέλω backend"))
        actions.append(ChatActionOut(type="ask_followup", label="Θέλω AI", payload="θέλω ai"))
        actions.append(ChatActionOut(type="ask_followup", label="Θέλω πιο εύκολα", payload="θέλω πιο εύκολα μαθήματα"))

    elif intent == ChatIntent.CAREER_ALIGNMENT:
        actions.append(ChatActionOut(type="ask_followup", label="Τι μαθήματα να πάρω;", payload="τι μαθήματα να πάρω;"))
        actions.append(ChatActionOut(type="ask_followup", label="Τι καριέρα μου ταιριάζει;", payload="τι καριέρα μου ταιριάζει;"))

    elif intent == ChatIntent.PROGRESS:
        actions.append(ChatActionOut(type="ask_followup", label="Τι μαθήματα χρωστάω;", payload="τι μαθήματα χρωστάω;"))
        actions.append(ChatActionOut(type="ask_followup", label="Τι να πάρω μετά;", payload="τι να πάρω μετά;"))
        actions.append(ChatActionOut(type="ask_followup", label="Ποια μαθήματα έχω περάσει;", payload="ποια μαθήματα έχω περάσει;"))

    return actions