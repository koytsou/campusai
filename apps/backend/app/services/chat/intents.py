from typing import Optional
import re
import unicodedata

from app.services.chat.state import ChatIntent, ChatState
from app.services.chat.resolve import looks_like_course_code, is_just_course_code, extract_course_code


def _normalize_text(text: str) -> str:
    text = (text or "").strip().lower()
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _detect_syllabus(question: str) -> bool:
    q = _normalize_text(question)
    keys = [
        "υλη", "syllabus",
        "ενοτητ",
        "εβδομαδ",
        "τι θα μαθω",
        "learning outcome", "outcomes",
    ]
    return any(k in q for k in keys)


def _detect_career_alignment(question: str) -> bool:
    q = _normalize_text(question)

    career_words = ["καριερ", "career", "δουλει", "job", "ρολο", "κατευθυνση", "ταιριαζ"]
    fit_words = [
        "μου ταιριαζει",
        "μου ταιριάζει",
        "τι μου ταιριαζει",
        "τι μου ταιριάζει",
        "με βαση",
        "based on",
        "προφιλ",
        "skills",
        "δεξιοτητ",
        "σε τι ειμαι καλος",
        "σε τι ειμαι καλη",
    ]

    has_career = any(k in q for k in career_words)
    has_fit_signal = any(k in q for k in fit_words)

    return has_career and has_fit_signal


def _detect_career_fit(question: str) -> bool:
    q = _normalize_text(question)
    has_career = any(
        k in q
        for k in ["κατευθυν", "καριερ", "career", "δουλει", "job", "ρολο"]
    )
    has_basis = any(k in q for k in ["με βαση", "based on"])
    has_signals = any(
        k in q
        for k in [
            "βαθμ", "gpa", "ects",
            "quiz", "κουιζ",
            "attempt", "προσπαθει",
            "weak", "αδυναμ",
        ]
    )
    return has_career and (has_basis or has_signals)


def _detect_strengths(question: str) -> bool:
    q = _normalize_text(question)
    keys = [
        "σε τι ειμαι καλος",
        "που ειμαι καλος",
        "δυνατα σημεια",
        "strength",
        "strengths",
        "με βαση τα quiz",
    ]
    return any(k in q for k in keys)


def _detect_attempts(question: str) -> bool:
    q = _normalize_text(question)

    keys = [
        "attempt",
        "attempts",
        "attemp",
        "attemps",
        "quiz attempt",
        "quiz attempts",
        "προσπαθεια",
        "προσπαθειες",
        "πες μου τα attempts",
        "δειξε μου τα attempts",
        "δειξε μου τις προσπαθειες",
        "ιστορικο attempts",
        "τελευταιο attempt",
        "last attempt",
        "score",
        "scores",
        "βαθμολογια quiz",
        "αποτελεσματα quiz",
    ]

    return any(k in q for k in keys)


def _detect_prereqs(question: str) -> bool:
    q = _normalize_text(question)
    keys = ["προαπαιτουμεν", "prereq", "prerequisite"]
    return any(k in q for k in keys) and any(x in q for x in ["εχει", "has", "τι", "ποια"])


def _detect_missing_prereqs(question: str) -> bool:
    q = _normalize_text(question)

    direct_patterns = [
        "τι μου λειπει για",
        "μου λειπει κατι για",
        "ποια μου λειπουν για",
        "τι μου λειπει ωστε να παρω",
        "τι μου λειπει ωστε να δηλωσω",
    ]

    if any(p in q for p in direct_patterns):
        return True

    prereq_keys = ["προαπαιτ", "prereq", "prerequisite"]
    keys = ["τι μου λειπει", "μου λειπει", "μου λειπουν", "λειπουν"]

    return any(k in q for k in keys) and (
        any(pk in q for pk in prereq_keys) or "για να" in q or extract_course_code(question) is not None
    )


def _detect_eligibility(question: str) -> bool:
    q = _normalize_text(question)

    recommendation_like_phrases = [
        "τι μπορω να παρω",
        "τι μπορω να δηλωσω",
        "τι να παρω μετα",
        "τι να δηλωσω",
    ]
    if any(p in q for p in recommendation_like_phrases):
        return False

    keys = [
        "μπορω να παρω",
        "μπορω να δηλωσω",
        "eligible",
    ]

    has_key = any(k in q for k in keys)
    has_course_signal = (
        extract_course_code(question) is not None
        or "το " in q
        or "το μαθημα" in q
        or "this course" in q
        or "this class" in q
    )

    if not has_course_signal and has_key:
        for k in keys:
            if k in q:
                remainder = q[q.index(k) + len(k):].strip()
                if len(remainder) > 2:
                    has_course_signal = True
                    break

    return has_key and has_course_signal


def _detect_progress(question: str) -> bool:
    q = _normalize_text(question)

    direct_phrases = [
        "η προοδος μου",
        "η πρόοδος μου",
        "τι προοδο εχω",
        "τι πρόοδο έχω",
        "ποσα ects εχω",
        "πόσα ects έχω",
        "τι gpa εχω",
        "τι gpa εχω βγαλει",
        "μεσος ορος μου",
        "μέσος όρος μου",
        "πως παω στις σπουδες",
        "πώς πάω στις σπουδές",
    ]

    if any(p in q for p in direct_phrases):
        return True

    has_progress_metric = any(k in q for k in ["gpa", "ects", "προοδο", "progress", "μεσος ορος"])
    has_personal_signal = any(k in q for k in ["μου", "εχω", "συνολικ", "μεχρι τωρα"])

    return has_progress_metric and has_personal_signal


def _detect_program_courses(question: str) -> bool:
    q = _normalize_text(question)
    keys = [
        "ολα τα μαθηματα",
        "curriculum",
        "program courses",
        "μαθηματα του προγραμματος",
        "ποια μαθηματα υπαρχουν στο προγραμμα",
        "ποια μαθηματα υπαρχουν",
        "τι μαθηματα υπαρχουν",
        "ποια μαθηματα εχει το προγραμμα",
        "προγραμμα σπουδων",
    ]
    return any(k in q for k in keys)


def _extract_semester_number(question: str) -> Optional[int]:
    q = _normalize_text(question)

    patterns = [
        (r"\b1ο\b|\b1ο εξαμηνο\b|πρωτο εξαμηνο", 1),
        (r"\b2ο\b|\b2ο εξαμηνο\b|δευτερο εξαμηνο", 2),
        (r"\b3ο\b|\b3ο εξαμηνο\b|τριτο εξαμηνο", 3),
        (r"\b4ο\b|\b4ο εξαμηνο\b|τεταρτο εξαμηνο", 4),
        (r"\b5ο\b|\b5ο εξαμηνο\b|πεμπτο εξαμηνο", 5),
        (r"\b6ο\b|\b6ο εξαμηνο\b|εκτο εξαμηνο", 6),
        (r"\b7ο\b|\b7ο εξαμηνο\b|εβδομο εξαμηνο", 7),
        (r"\b8ο\b|\b8ο εξαμηνο\b|ογδοο εξαμηνο", 8),
    ]

    for pattern, sem in patterns:
        if re.search(pattern, q):
            return sem

    m = re.search(r"semester\s+(\d+)", q)
    if m:
        try:
            return int(m.group(1))
        except Exception:
            return None

    return None


def _detect_semester_courses(question: str) -> bool:
    q = _normalize_text(question)
    has_course_part = any(k in q for k in ["μαθηματα", "courses"])
    sem = _extract_semester_number(question)
    return has_course_part and sem is not None


def _detect_owed_courses(question: str) -> bool:
    q = _normalize_text(question)
    keys = [
        "χρωσταω",
        "ποια χρωσταω",
        "τι μου λειπει",
        "για να τελειωσω",
    ]
    return any(k in q for k in keys)


def _detect_passed_courses(question: str) -> bool:
    q = _normalize_text(question)

    patterns = [
        "ποια μαθηματα εχω περασει",
        "τι μαθηματα εχω περασει",
        "περασμενα μαθηματα",
        "τι εχω περασει",
        "μαθηματα που εχω περασει",
        "πες μου τα μαθηματα που εχω περασει",
        "δειξε μου τα μαθηματα που εχω περασει",
        "which courses have i passed",
        "passed courses",
    ]

    return any(p in q for p in patterns)


def _detect_course_difficulty(question: str) -> bool:
    q = _normalize_text(question)

    negative_patterns = [
        "ποια μαθηματα ειναι πιο δυσκολα",
        "ποια ειναι τα δυσκολα μαθηματα",
        "δυσκολα μαθηματα",
        "πιο δυσκολα μαθηματα",
        "hardest courses",
        "hard courses",
        "difficult courses",
    ]
    if any(p in q for p in negative_patterns):
        return False

    difficulty_words = [
        "δυσκολο",
        "δυσκολη",
        "δυσκολο ειναι",
        "ειναι δυσκολο",
        "ποσο δυσκολο",
        "ποσο απαιτητικο",
        "απαιτητικο",
        "βατο",
        "ευκολο",
        "ειναι ευκολο",
        "ειναι βατο",
        "hard",
        "easy",
        "difficult",
        "difficulty",
        "challenging",
    ]

    has_difficulty_signal = any(k in q for k in difficulty_words)

    has_course_signal = (
        "μαθημα" in q
        or "course" in q
        or extract_course_code(question) is not None
    )

    return has_difficulty_signal and has_course_signal


def _detect_difficult_courses(question: str) -> bool:
    q = _normalize_text(question)
    keys = [
        "ποια μαθηματα ειναι πιο δυσκολα",
        "ποια ειναι τα δυσκολα μαθηματα",
        "δυσκολα μαθηματα",
        "πιο δυσκολα μαθηματα",
        "hardest courses",
        "hard courses",
        "difficult courses",
    ]
    return any(k in q for k in keys)


def _detect_course_grade(question: str) -> bool:
    q = _normalize_text(question)

    # ΜΗΝ πιάσεις λίστες περασμένων μαθημάτων
    negative_patterns = [
        "ποια μαθηματα εχω περασει",
        "τι μαθηματα εχω περασει",
        "τι εχω περασει",
        "περασμενα μαθηματα",
        "which courses have i passed",
        "passed courses",
    ]
    if any(p in q for p in negative_patterns):
        return False

    strong_phrases = [
        "ποιος ειναι ο βαθμος μου",
        "ποιο ειναι ο βαθμος μου",
        "τι βαθμο εχω",
        "τι βαθμο πηρα",
        "με τι βαθμο το περασα",
        "με τι βαθμο το εχω περασει",
        "τελικος βαθμος",
        "βαθμος μαθηματος",
        "ο δικος μου βαθμος",
        "βαθμολογια μου",
        "δειξε μου τον βαθμο",
        "δειξε μου τη βαθμολογια",
    ]

    if any(p in q for p in strong_phrases):
        return True

    has_grade_signal = any(k in q for k in [
        "βαθμος", "βαθμο", "βαθμολογια"
    ])

    has_personal_signal = any(k in q for k in [
        "μου", "εχω", "πηρα", "περασα"
    ])

    has_course_signal = (
        "στο " in q
        or "σε " in q
        or "μαθημα" in q
        or extract_course_code(question) is not None
    )

    return has_grade_signal and has_personal_signal and has_course_signal


def _detect_course_grade_explanation(question: str) -> bool:
    q = _normalize_text(question)
    keys = [
        "απο που βγαινει αυτος ο βαθμος",
        "πως βγαινει αυτος ο βαθμος",
    ]
    return any(k in q for k in keys)


def _detect_course_overview(question: str) -> bool:
    q = _normalize_text(question)

    patterns = [
        "πληροφοριες για",
        "θελω πληροφοριες για",
        "πες μου για το μαθημα",
        "πες μου για το",
        "τι ειναι το",
        "info about",
        "tell me about",
    ]

    has_overview_phrase = any(p in q for p in patterns)
    has_course_signal = (
        "μαθημα" in q
        or extract_course_code(question) is not None
    )

    return has_overview_phrase and has_course_signal


def _detect_why_course(question: str) -> bool:
    q = _normalize_text(question)

    patterns = [
        "ποιος ειναι ο ρολος",
        "τι ρολο παιζει",
        "σε τι χρησιμευει",
        "γιατι να παρω",
        "γιατι να το παρω",
        "τι προσφερει",
        "γιατι ειναι σημαντικο",
        "γιατι ειναι χρησιμο",
        "why take",
        "why this course",
        "what is the role of",
        "what is this course useful for",
    ]

    return any(p in q for p in patterns)


def _detect_study_plan(question: str) -> bool:
    q = _normalize_text(question)

    patterns = [
        "πως να βελτιωθω",
        "study plan",
        "πλανο μελετης",
        "πως να περασω",
        "how to improve",
        "how to pass",
    ]

    return any(p in q for p in patterns)


def _detect_academic_advice(question: str) -> bool:
    q = _normalize_text(question)

    keys = [
        "ακαδημαικη συμβουλη",
        "academic advice",
        "συμβουλη για σπουδες",
        "τι κατευθυνση",
        "career path",
        "τι επαγγελμα",
    ]

    return any(k in q for k in keys)


def _detect_my_department(question: str) -> bool:
    q = _normalize_text(question)
    return (
        ("σε ποιο τμημα ειμαι" in q)
        or ("ποιο τμημα ειμαι" in q)
    )


def _detect_list_departments(question: str) -> bool:
    q = _normalize_text(question)
    return any(
        k in q
        for k in ["τι τμηματα", "ποια τμηματα", "λιστα τμηματων"]
    )


def _detect_department_of_program(question: str) -> bool:
    q = _normalize_text(question)
    keys = ["σε ποιο τμημα ανηκει", "ποιο τμημα ειναι", "department"]
    return any(k in q for k in keys)


def _detect_university(question: str) -> bool:
    q = _normalize_text(question)
    keys = ["πανεπιστημιο", "σε ποιο πανεπισ", "ποια πανεπισ", "τι πανεπισ"]
    return any(k in q for k in keys)


def _detect_department_general_knowledge(question: str) -> bool:
    q = _normalize_text(question)

    starters = [
        "τι ειναι",
        "πες μου για",
        "τι λεει",
        "τι σημαινει",
        "explain",
        "define",
    ]

    domain_words = [
        "πολυπλοκοτ", "αλγοριθ", "sql", "δικτυ",
        "δικαιο", "νομικ", "συνταγμα", "ποινικ", "αρθρο",
        "ψυχολογ", "γνωστικ", "κλινικ", "αναπτυξιακ"
    ]

    return any(s in q for s in starters) and any(w in q for w in domain_words)


def _detect_course_recommendation(question: str) -> bool:
    q = _normalize_text(question)

    direct_keys = [
        "προτεινε",
        "τι μαθημα να παρω",
        "τι μαθηματα να παρω",
        "ποια μαθηματα μου προτεινεις",
        "ποια μαθηματα να παρω",
        "τι να δηλωσω",
        "ποια να δηλωσω",
        "τι να διαλεξω",
        "τι να παρω μετα",
        "τι να παρω τωρα",
        "τι προτεινεις να παρω",
        "ποιο μαθημα να παρω μετα",
        "ποια μαθηματα προτεινεις",
        "τι μπορω να παρω",
        "τι μπορω να δηλωσω",
        "recommend course",
        "recommend",
        "suggest course",
        "what should i take next",
        "next course",
        "επομενο εξαμηνο",
    ]

    preference_keys = [
        "θελω backend",
        "θελω web",
        "θελω react",
        "θελω ai",
        "θελω τεχνητη νοημοσυνη",
        "θελω database",
        "θελω databases",
        "θελω sql",
        "θελω δικτυα",
        "θελω network",
        "θελω security",
        "θελω λειτουργικα",
        "θελω systems",
        "θελω algorithms",
        "θελω αλγοριθμ",
        "θελω oop",
        "θελω πιο ευκολα",
        "θελω ευκολα μαθηματα",
        "θελω πιο δυσκολα",
        "θελω challenging",
        "κατι σχετικο με",
        "μαθηματα για",
        "μαθηματα σχετικα με",
        "οχι κατι δυσκολο",
        "οχι δυσκολο",
        "κατι ευκολο",
        "κατι πιο ευκολο",
        "θελω κατι ευκολο",
        "θελω κατι πιο ευκολο",
        "θελω κατι βατο",
        "πιο βατα μαθηματα",
    ]

    if any(k in q for k in ["προαπαι", "prereq", "μπορω να δηλωσω το", "μπορω να παρω το", "eligible for"]):
        return False

    return any(k in q for k in direct_keys) or any(k in q for k in preference_keys)


def _detect_courses_by_topic(question: str) -> bool:
    q = _normalize_text(question)

    topic_markers = [
        "σχετικα με",
        "πανω σε",
        "που εχουν σχεση με",
        "που εχουν",
        "courses about",
        "related to",
        "which courses cover",
    ]

    has_courses_word = any(k in q for k in ["μαθηματα", "courses"])
    has_topic_marker = any(k in q for k in topic_markers)

    return has_courses_word and has_topic_marker


def _detect_related_courses(question: str) -> bool:
    q = _normalize_text(question)

    return (
        any(k in q for k in ["σχετικα μαθηματα", "related courses", "παρομοια μαθηματα"])
        or (
            "σχετικο" in q
            and any(k in q for k in ["μαθημα", "course"])
        )
    )


def _detect_career_advice(question: str) -> bool:
    q = _normalize_text(question)
    keys = [
        "καριερα", "δουλεια", "job", "career",
        "τι επαγγελμα", "ρολος",
        "πιστοποιηση", "cert", "certification",
        "cv", "βιογραφικο",
    ]
    return any(k in q for k in keys)


def _is_course_followup(question: str) -> bool:
    q = _normalize_text(question)

    followup_markers = [
        "και τι υλη εχει",
        "και τι ects εχει",
        "και τι προαπαιτουμενα εχει",
        "και τι μου λειπει",
        "και μπορω να το δηλωσω",
        "και μπορω να το παρω",
        "και τι βαθμο εχω",
        "και πες μου την υλη",
        "και syllabus",
        "και overview",
        "και περιγραφη",
        "και σε τι χρησιμευει",
        "και γιατι να το παρω",
        "και τι ρολο παιζει",
        "και τι προσφερει",
        "και ειναι δυσκολο",
        "και ποσο δυσκολο ειναι",
        "και ειναι βατο",
        "και ειναι ευκολο",
    ]
    return any(k in q for k in followup_markers)


def detect_intent(question: str, state: ChatState, mode: str, course_id_hint: Optional[int]) -> ChatIntent:
    if mode == "general":
        return ChatIntent.GENERAL

    ql = _normalize_text(question)
    prev = state.last_intent
    extracted_code = extract_course_code(question)

    if (
        getattr(state, "pending_intent", None) is not None
        and getattr(state, "pending_entity_type", None) == "course"
        and (extracted_code or is_just_course_code(question) or looks_like_course_code(question))
    ):
        return state.pending_intent

    # ΠΡΩΤΑ τα highly specific intents
    if _detect_why_course(question):
        return ChatIntent.WHY_COURSE

    if _detect_syllabus(question):
        return ChatIntent.SYLLABUS

    if _detect_prereqs(question):
        return ChatIntent.PREREQS

    if _detect_missing_prereqs(question):
        return ChatIntent.MISSING_PREREQS

    if _detect_course_grade_explanation(question):
        return ChatIntent.COURSE_GRADE_EXPLANATION

    if _detect_passed_courses(question):
        return ChatIntent.PASSED_COURSES

    if _detect_course_grade(question):
        return ChatIntent.COURSE_GRADE

    if _detect_course_difficulty(question):
        return ChatIntent.COURSE_DIFFICULTY

    if _detect_career_alignment(question):
        return ChatIntent.CAREER_ALIGNMENT

    # μετά τα follow-up reuse
    if state.last_entity_type == "course" and state.last_entity_id and _is_course_followup(question):
        if "υλη" in ql or "syllabus" in ql:
            return ChatIntent.SYLLABUS
        if "προαπαιτ" in ql:
            return ChatIntent.PREREQS
        if "λειπει" in ql:
            return ChatIntent.MISSING_PREREQS
        if "μπορω" in ql or "eligible" in ql or "δηλωσω" in ql or "παρω" in ql:
            return ChatIntent.ELIGIBILITY
        if "βαθμο" in ql or "grade" in ql:
            return ChatIntent.COURSE_GRADE
        if (
            "δυσκολ" in ql
            or "βατο" in ql
            or "ευκολο" in ql
            or "difficulty" in ql
            or "hard" in ql
            or "easy" in ql
            or "challenging" in ql
        ):
            return ChatIntent.COURSE_DIFFICULTY
        if "ρολο" in ql or "χρησιμευ" in ql or "γιατι" in ql or "προσφερει" in ql:
            return ChatIntent.WHY_COURSE
        return ChatIntent.COURSE_OVERVIEW

    if prev in {ChatIntent.ATTEMPTS, ChatIntent.LAST_ATTEMPT} and (
        extracted_code or is_just_course_code(question) or looks_like_course_code(question)
    ):
        return prev

    if prev in {ChatIntent.COURSE_GRADE, ChatIntent.COURSE_GRADE_EXPLANATION} and (
        extracted_code or is_just_course_code(question) or looks_like_course_code(question)
    ):
        return prev

    if _detect_attempts(question):
        if "τελευται" in ql or "last attempt" in ql:
            return ChatIntent.LAST_ATTEMPT
        return ChatIntent.ATTEMPTS

    if _detect_course_overview(question):
        return ChatIntent.COURSE_OVERVIEW

    if _detect_study_plan(question):
        return ChatIntent.STUDY_PLAN

    if _detect_academic_advice(question):
        return ChatIntent.ACADEMIC_ADVICE

    if _detect_career_fit(question):
        return ChatIntent.CAREER_FIT

    if _detect_strengths(question):
        return ChatIntent.STRENGTHS

    if _detect_my_department(question):
        return ChatIntent.MY_DEPARTMENT

    if _detect_list_departments(question):
        return ChatIntent.LIST_DEPARTMENTS

    if _detect_department_of_program(question):
        return ChatIntent.DEPARTMENT_OF_PROGRAM

    if _detect_university(question):
        return ChatIntent.UNIVERSITY

    if _detect_eligibility(question):
        return ChatIntent.ELIGIBILITY

    if _detect_progress(question):
        return ChatIntent.PROGRESS

    if _detect_program_courses(question):
        return ChatIntent.PROGRAM_COURSES

    if _detect_semester_courses(question):
        return ChatIntent.SEMESTER_COURSES

    if _detect_difficult_courses(question):
        return ChatIntent.DIFFICULT_COURSES

    if _detect_courses_by_topic(question):
        return ChatIntent.COURSES_BY_TOPIC

    if _detect_course_recommendation(question):
        return ChatIntent.COURSE_RECOMMENDATION

    if _detect_career_advice(question):
        return ChatIntent.CAREER_ADVICE

    if _detect_owed_courses(question):
        return ChatIntent.OWED_COURSES

    if _detect_related_courses(question):
        return ChatIntent.RELATED_COURSES

    if "χρωσταω" in ql or "ποια χρωσταω" in ql:
        return ChatIntent.OWED_COURSES

    if _detect_department_general_knowledge(question):
        return ChatIntent.DEPARTMENT_GENERAL_KNOWLEDGE

    return ChatIntent.RAG