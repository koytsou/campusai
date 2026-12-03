from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

# ✅ IMPORTANT: φορτώνει όλα τα SQLAlchemy models στο registry
import app.models  # noqa: F401

engine = create_engine(settings.database_url, pool_pre_ping=True)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)