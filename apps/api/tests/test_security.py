"""
Unit tests for security utilities (password hashing and verification).
"""

from src.utils.security import hash_password, verify_password


def test_hash_password():
    """Test password hashing creates a non-empty string different from original."""
    password = "MySecurePassword123!"
    hashed = hash_password(password)

    assert hashed is not None
    assert isinstance(hashed, str)
    assert len(hashed) > 0
    assert hashed != password
    assert hashed.startswith("$2b$") or hashed.startswith("$2a$")  # bcrypt prefixes


def test_verify_password_success():
    """Test verifying a correct password returns True."""
    password = "MySecurePassword123!"
    hashed = hash_password(password)

    assert verify_password(password, hashed) is True


def test_verify_password_failure():
    """Test verifying an incorrect password returns False."""
    password = "MySecurePassword123!"
    wrong_password = "WrongPassword123!"
    hashed = hash_password(password)

    assert verify_password(wrong_password, hashed) is False


def test_different_hashes_for_same_password():
    """Test that hashing the same password twice yields different hashes due to salting."""
    password = "MySecurePassword123!"
    hash1 = hash_password(password)
    hash2 = hash_password(password)

    assert hash1 != hash2
    assert verify_password(password, hash1) is True
    assert verify_password(password, hash2) is True
