import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
import jwt
from jwt.exceptions import InvalidTokenError

from app.core.config import settings

ALGORITHM = "pbkdf2_sha256"
SALT_BYTES = 16
ITERATIONS = 600_000
JWT_ALGORITHM = "HS256"

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(SALT_BYTES)
    dk = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, ITERATIONS)
    return f"{ALGORITHM}${ITERATIONS}${salt.hex()}${dk.hex()}"

def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt_hex, has_hex = stored.split("$")
        salt, expected = bytes.fromhex(salt_hex), bytes.fromhex(has_hex)
        iterations = int(iterations)
    except ValueError:
        return False
    if algorithm != ALGORITHM:
        return False
    dk = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, iterations)
    return hmac.compare_digest(dk, expected)

def create_access_token(subject: int|int)->tuple[str, int]:
    expiration = settings.JWT_EXPIRE_MINUTES * 60
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(subject),
        "iat": now,
        "exp": now + timedelta(seconds=expiration)
    }
    token = jwt.encode(payload, settings.JWT_SECRET, algorithm=JWT_ALGORITHM)
    return token, expiration

def decode_access_token(token: str) -> dict|None :
    try:
        return jwt.decode(
            token, 
            settings.JWT_SECRET, 
            algorithms=[JWT_ALGORITHM],
            options={"require": ["exp", "iat", "sub"]}
        )
    except InvalidTokenError:
        return None
        