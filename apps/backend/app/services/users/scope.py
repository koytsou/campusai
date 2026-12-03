#app/services/users/scope.py

from typing import Optional
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.program import Program


def get_user_department_id(db: Session, user: User) -> Optional[int]:
    if not user.program_id:
        return None

    program = db.query(Program).filter(Program.id == user.program_id).first()
    if not program:
        return None

    return program.department_id