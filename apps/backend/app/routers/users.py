from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.db_session import get_db
from app.core.security import hash_password
from app.core.auth import get_current_user
from app.models.user import User
from app.schemas.user import UserCreate, UserOut, UserMeOut

router = APIRouter(prefix="/users", tags=["users"])


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already exists",
        )

    user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role="student",  # default
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.get("/me", response_model=UserMeOut)
def read_me(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "email": current_user.email,
        "role": current_user.role,
        "program_id": current_user.program_id,
        "program_code": current_user.program.code if current_user.program else None,
        "program_title": current_user.program.title if current_user.program else None,
    }