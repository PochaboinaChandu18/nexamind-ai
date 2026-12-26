"""Test data for authentication tests."""

from datetime import UTC, datetime
from uuid import uuid4

# Sample payloads
register_payload = {"email": "test@example.com", "password": "SecurePass123!", "name": "Test User"}

login_payload = {"email": "test@example.com", "password": "SecurePass123!"}


# Mock user object
class MockUser:
    def __init__(self, email="test@example.com"):
        self.id = uuid4()
        self.email = email
        self.name = "Test User"
        self.password_hash = "hashed_password"
        self.created_at = datetime.now(UTC)
        self.updated_at = datetime.now(UTC)


# Existing user for login tests
existing_user = MockUser()
