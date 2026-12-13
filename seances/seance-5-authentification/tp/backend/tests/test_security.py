import hashlib
import secrets
import pytest

from app.core.security import hash_password, verify_password


def test_hash_password_produces_different_hashes():
    """Deux hachages du même mot de passe doivent être différents (sel aléatoire)."""
    password = "mon-super-mot-de-passe"
    hash1 = hash_password(password)
    hash2 = hash_password(password)

    assert hash1 != hash2
    assert password not in hash1


def test_verify_password_valid_and_invalid():
    """Le bon mot de passe est accepté, un mauvais est refusé."""
    password = "mon-super-mot-de-passe"
    hashed = hash_password(password)

    assert verify_password(password, hashed) is True
    assert verify_password("mauvais-mot-de-passe", hashed) is False
    assert verify_password("", hashed) is False


@pytest.mark.parametrize(
    "malformed_hash",
    [
        "x",  
        "",
        "pbkdf2_sha256$600000$sel",  # Champs manquants
        "pbkdf2_sha256$pas_un_nombre$sel$hash",  # Coût non numérique
        "autre_algo$600000$sel$hash",  # Mauvais algorithme
        "pbkdf2_sha256$600000$!!!pas_du_base64!!!$hash",  # Encodage invalide
    ],
)
def test_verify_password_malformed_hash_returns_false(malformed_hash: str):
    """Un condensat malformé renvoie False sans lever d'exception."""
    assert verify_password("nimportequoi", malformed_hash) is False


def test_verify_password_custom_iterations():
    """Un condensat généré avec un autre coût (itérations) reste vérifiable."""
    password = "mot-de-passe-ancien"
    custom_iterations = 1000  
    salt = secrets.token_bytes(16)

    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        custom_iterations,
    )

    legacy_hash = f"pbkdf2_sha256${custom_iterations}${salt.hex()}${dk.hex()}"

    assert verify_password(password, legacy_hash) is True
    assert verify_password("faux-mot-de-passe", legacy_hash) is False