# app/models/__init__.py

from app.models.user import User
from app.models.chat_message import ChatMessage

from app.models.university import University
from app.models.department import Department
from app.models.program import Program

from app.models.course import Course
from app.models.document import Document
from app.models.enrollment import Enrollment
from app.models.prerequisite import Prerequisite

from app.models.quiz import Quiz, QuizAttempt