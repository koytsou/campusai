from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
import app.models  # noqa: F401

from app.core.db import engine

from app.routers.users import router as users_router
from app.routers.auth import router as auth_router
from app.routers.admin import router as admin_router
from app.routers.documents import router as documents_router
from app.routers.chat import router as chat_router
from app.routers.programs import router as programs_router
from app.routers.courses import router as courses_router
from app.routers.prerequisites import router as prereqs_router
from app.routers.progress import router as progress_router
from app.routers.recommendations import router as recommendations_router
from app.routers.quiz import router as quiz_router
from app.routers.analytics import router as analytics_router
from app.routers.admin_prereqs import router as admin_prereqs_router
from app.routers.admin_materials import router as admin_materials_router

app = FastAPI(title="CampusAI API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(users_router)
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(documents_router)
app.include_router(chat_router)
app.include_router(programs_router)
app.include_router(courses_router)
app.include_router(recommendations_router)
app.include_router(prereqs_router)
app.include_router(progress_router)
app.include_router(quiz_router)
app.include_router(analytics_router)
app.include_router(admin_prereqs_router)
app.include_router(admin_materials_router)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/db")
def db_check():
    with engine.connect() as conn:
        value = conn.execute(text("SELECT 1")).scalar()
    return {"db": value}