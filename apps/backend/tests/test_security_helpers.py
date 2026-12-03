from app.core.security import (
    hash_password,
    verify_password,
    hash_refresh_token,
    generate_refresh_token,
)


def test_password_hashing_and_verification():
    password = "Campus@123"
    hashed = hash_password(password)

    assert hashed != password
    assert verify_password(password, hashed)
    assert not verify_password("wrong", hashed)


def test_refresh_token_hashing_is_deterministic():
    token = generate_refresh_token()
    hashed1 = hash_refresh_token(token)
    hashed2 = hash_refresh_token(token)
    assert hashed1 == hashed2
    assert len(hashed1) == 64


def test_generate_refresh_token_is_url_safe():
    token = generate_refresh_token()
    assert ":" not in token
    assert " " not in token
