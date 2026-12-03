from datetime import datetime, timedelta, timezone
import hashlib
import secrets

from passlib.context import CryptContext
from jose import jwt

from app.core.config import settings


pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")


# -------------------------
# Password helpers
# -------------------------

def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return pwd_context.verify(password, hashed_password)


# -------------------------
# Access token (JWT)
# -------------------------

def create_access_token(subject: str, extra_claims: dict | None = None) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.jwt_expires_minutes
    )
    payload = {
        "sub": subject,
        "exp": expire,
    }

    if extra_claims:
        payload.update(extra_claims)

    return jwt.encode(
        payload,
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )


# -------------------------
# Refresh token helpers
# -------------------------

def generate_refresh_token() -> str:
    # μεγάλος, τυχαίος, URL-safe
    return secrets.token_urlsafe(48)


def hash_refresh_token(token: str) -> str:
    # SHA256 hash για αποθήκευση στη DB
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def get_refresh_token_expiry() -> datetime:
    # default 7 ημέρες αν δεν υπάρχει setting
    days = getattr(settings, "refresh_expires_days", 7)
    return datetime.now(timezone.utc) + timedelta(days=days)
