from typing import Optional
from pydantic import BaseModel, EmailStr


class UserCreate(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    email: EmailStr
    role: str

    class Config:
        from_attributes = True


class UserMeOut(BaseModel):
    id: int
    email: EmailStr
    role: str
    program_id: Optional[int] = None

    # optional debug fields
    last_intent: Optional[str] = None
    last_entity_type: Optional[str] = None
    last_entity_id: Optional[int] = None
    last_course_id: Optional[int] = None
    pending_intent: Optional[str] = None
    pending_entity_type: Optional[str] = None

    class Config:
        from_attributes = True