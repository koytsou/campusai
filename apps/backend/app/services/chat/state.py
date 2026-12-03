from dataclasses import dataclass
from enum import Enum
from typing import Optional


class ChatIntent(str, Enum):
    DEPARTMENT_OF_PROGRAM = "department_of_program"
    PROGRAM_COURSES = "program_courses"
    SEMESTER_COURSES = "semester_courses"
    OWED_COURSES = "owed_courses"
    PROGRESS = "progress"
    ELIGIBILITY = "eligibility"
    RECOMMENDATION = "recommendation"
    PASSED_COURSES = "passed_courses"
    ATTEMPTS = "attempts"
    LAST_ATTEMPT = "last_attempt"
    WEAK_TOPICS = "weak_topics"
    WHY_COURSE = "why_course"
    RAG = "rag"
    GENERAL = "general"

    MY_DEPARTMENT = "my_department"
    LIST_DEPARTMENTS = "list_departments"
    UNIVERSITY = "university"

    CAREER_ALIGNMENT = "career_alignment"

    PREREQS = "prereqs"
    MISSING_PREREQS = "missing_prereqs"

    COURSE_RECOMMENDATION = "course_recommendation"
    CAREER_ADVICE = "career_advice"

    SYLLABUS = "syllabus"
    STRENGTHS = "strengths"
    CAREER_FIT = "career_fit"

    COURSE_GRADE = "course_grade"
    COURSE_GRADE_EXPLANATION = "course_grade_explanation"
    COURSE_DIFFICULTY = "course_difficulty"
    COURSE_OVERVIEW = "course_overview"
    STUDY_PLAN = "study_plan"
    ACADEMIC_ADVICE = "academic_advice"
    DIFFICULT_COURSES = "difficult_courses"
    COURSES_BY_TOPIC = "courses_by_topic"
    RELATED_COURSES = "related_courses"
    DEPARTMENT_GENERAL_KNOWLEDGE = "department_general_knowledge"


@dataclass
class ChatState:
    last_intent: Optional[ChatIntent] = None
    last_entity_type: Optional[str] = None
    last_entity_id: Optional[int] = None
    last_course_id: Optional[int] = None

    pending_intent: Optional[ChatIntent] = None
    pending_entity_type: Optional[str] = None