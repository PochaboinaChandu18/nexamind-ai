"""
Pytest configuration for NexaMind AI backend tests.
Sets up environment variables before any module imports.
"""

import os
import sys

# Set required environment variables BEFORE any imports
# This is required because settings.py creates Settings() at module load time
os.environ["DATABASE_URL"] = "postgresql+asyncpg://user:pass@localhost:5432/testdb"
os.environ["JWT_PRIVATE_KEY"] = (
    "-----BEGIN RSA PRIVATE KEY-----\ntest\n-----END RSA PRIVATE KEY-----"
)
os.environ["JWT_PUBLIC_KEY"] = "-----BEGIN PUBLIC KEY-----\ntest\n-----END PUBLIC KEY-----"
os.environ["TEST_MODE"] = "true"


import pytest

from src.config import Settings

# Verify settings were loaded correctly
settings = Settings()


@pytest.fixture(autouse=True)
def clear_database_module_cache():
    """
    Fixture to clear the database module from sys.modules before each test.

    This is required because database.py creates the engine and sessionmaker at
    module load time (module-level code). Without clearing the cache, subsequent
    tests that try to mock SQLAlchemy functions will fail because the real module
    was already imported and initialized.
    """
    module_name = "src.database"
    if module_name in sys.modules:
        del sys.modules[module_name]
    yield
