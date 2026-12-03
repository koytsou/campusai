from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.db_session import get_db
from app.core.security import (
    verify_password,
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
    get_refresh_token_expiry,
)
from app.models.user import User
from app.models.refresh_token import RefreshToken
from app.schemas.auth import TokenOut, RefreshIn

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenOut)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    # Access token (βάζουμε role μέσα)
    access = create_access_token(
        subject=str(user.id),
        extra_claims={"role": user.role},
    )

    # Refresh token: επιστρέφουμε plain στον client, αποθηκεύουμε hash στη DB
    refresh_value = generate_refresh_token()
    refresh_hash = hash_refresh_token(refresh_value)

    now = datetime.now(timezone.utc)
    expires_at = get_refresh_token_expiry()

    rt = RefreshToken(
        user_id=user.id,
        token_hash=refresh_hash,
        expires_at=expires_at,
        revoked=False,
        created_at=now,
        revoked_at=None,
    )
    db.add(rt)
    db.commit()

    return TokenOut(access_token=access, refresh_token=refresh_value)


@router.post("/refresh", response_model=TokenOut)
def refresh(payload: RefreshIn, db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    token_hash = hash_refresh_token(payload.refresh_token)

    rt = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()

    if not rt or rt.revoked or rt.expires_at <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )

    user = db.query(User).filter(User.id == rt.user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )

    # ROTATION: revoke old refresh, create new one
    rt.revoked = True
    rt.revoked_at = now

    new_refresh_value = generate_refresh_token()
    new_refresh_hash = hash_refresh_token(new_refresh_value)
    new_expires_at = get_refresh_token_expiry()

    new_rt = RefreshToken(
        user_id=user.id,
        token_hash=new_refresh_hash,
        expires_at=new_expires_at,
        revoked=False,
        created_at=now,
        revoked_at=None,
    )
    db.add(new_rt)

    access = create_access_token(
        subject=str(user.id),
        extra_claims={"role": user.role},
    )

    db.commit()

    return TokenOut(access_token=access, refresh_token=new_refresh_value)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(payload: RefreshIn, db: Session = Depends(get_db)):
    token_hash = hash_refresh_token(payload.refresh_token)

    rt = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()
    if rt and not rt.revoked:
        rt.revoked = True
        rt.revoked_at = datetime.now(timezone.utc)
        db.commit()

    # 204 no content (idempotent)
    return
