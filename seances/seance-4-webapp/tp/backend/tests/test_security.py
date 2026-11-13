import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.core.config import settings
from app.core.security import create_access_token, decode_access_token, hash_password, verify_password


def test_hash_salt_cost_and_password():
    first = hash_password("motdepasse-alice")
    second = hash_password("motdepasse-alice")
    assert first != second
    algorithm, cost, salt, digest = first.split("$")
    assert algorithm == "pbkdf2_sha256" and int(cost) == 600_000
    assert len(bytes.fromhex(salt)) == 16 and len(bytes.fromhex(digest)) == 32
    assert verify_password("motdepasse-alice", first)
    assert not verify_password("incorrect", first)


@pytest.mark.parametrize("stored", ["x", "", None, 123, "a$b$c$d$e",
    "pbkdf2_sha256$0$00$00", "pbkdf2_sha256$-1$00$00", "pbkdf2_sha256$bad$00$00",
    "pbkdf2_sha256$9999999999999999999999$00$00", "pbkdf2_sha256$600000$zz$zz",
    "other$600000$00$00", "pbkdf2_sha256$600000$$"])
def test_malformed_hash_is_false(stored):
    assert verify_password("password", stored) is False


def test_hash_with_different_iteration_count():
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", b"password", salt, 610_000)
    assert verify_password("password", f"pbkdf2_sha256$610000${salt.hex()}${digest.hex()}")


def test_token_claims_and_lifetime():
    token = create_access_token(42)
    payload = jwt.decode(token, settings.jwt_secret.get_secret_value(), algorithms=["HS256"])
    assert set(payload) == {"sub", "iat", "exp"}
    assert payload["sub"] == "42"
    assert payload["exp"] - payload["iat"] == settings.jwt_expire_minutes * 60
    assert decode_access_token(token) == 42


@pytest.mark.parametrize("missing", ["sub", "iat", "exp"])
def test_required_claims(missing):
    now = datetime.now(timezone.utc)
    payload = {"sub": "1", "iat": now, "exp": now + timedelta(minutes=1)}
    del payload[missing]
    token = jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm="HS256")
    with pytest.raises(jwt.PyJWTError):
        decode_access_token(token)


def test_missing_jwt_secret_refuses_configuration(monkeypatch):
    from pydantic import ValidationError
    from app.core.config import Settings
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url="postgresql+psycopg://unused/unused")
