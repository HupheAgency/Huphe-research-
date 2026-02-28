"""
Unit tests for JWT authentication.
"""
import pytest
from jose import JWTError
from api.auth.jwt_handler import (
    hash_password, verify_password, create_access_token, decode_access_token
)


def test_password_hash_and_verify():
    pwd = "SuperSecret123!"
    hashed = hash_password(pwd)
    assert hashed != pwd
    assert verify_password(pwd, hashed)
    assert not verify_password("WrongPassword", hashed)


def test_password_hash_is_unique():
    """Same password should produce different hashes (bcrypt salting)."""
    pwd = "SamePwd123!"
    h1 = hash_password(pwd)
    h2 = hash_password(pwd)
    assert h1 != h2
    assert verify_password(pwd, h1)
    assert verify_password(pwd, h2)


def test_create_and_decode_token():
    token = create_access_token(subject="user@test.nl", role="strateeg", team="team_a")
    payload = decode_access_token(token)
    assert payload["sub"] == "user@test.nl"
    assert payload["role"] == "strateeg"
    assert payload["team"] == "team_a"


def test_invalid_token_raises():
    with pytest.raises(JWTError):
        decode_access_token("invalid.token.here")


def test_tampered_token_raises():
    token = create_access_token("user@test.nl", "researcher")
    # Tamper with the token
    parts = token.split(".")
    tampered = parts[0] + "." + parts[1] + "x." + parts[2]
    with pytest.raises(JWTError):
        decode_access_token(tampered)
