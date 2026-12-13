from app.core.security import hash_password, verify_password


def test_same_password_produces_different_hashes() -> None:
    hash1 = hash_password("Secret123!")
    hash2 = hash_password("Secret123!")
    assert hash1 != hash2


def test_verify_password_accepts_valid_and_rejects_invalid() -> None:
    hashed = hash_password("MotDePasseRobuste#2026")
    assert verify_password("MotDePasseRobuste#2026", hashed) is True
    assert verify_password("MauvaisMotDePasse", hashed) is False


def test_verify_password_handles_malformed_hash_safely() -> None:
    assert verify_password("nimporte-quoi", "x") is False
    assert verify_password("nimporte-quoi", "") is False
    assert verify_password("nimporte-quoi", "pbkdf2_sha256$abc$00$11") is False
    assert verify_password("nimporte-quoi", "sha1$1000$00$11") is False


def test_verify_password_reads_iterations_from_stored_hash() -> None:
    # Condensat généré avec un coût plus faible (10 000 au lieu de 600 000)
    custom_hash = hash_password("AncienCout2024", iterations=10_000)
    assert custom_hash.startswith("pbkdf2_sha256$10000$")
    assert verify_password("AncienCout2024", custom_hash) is True
    assert verify_password("Faux", custom_hash) is False