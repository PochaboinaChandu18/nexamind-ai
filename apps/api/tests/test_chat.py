"""
Unit tests for chat endpoints.
Tests conversation CRUD, message management, and AI chat functionality.
"""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from src.database import get_db
from src.main import create_app
from src.routers.auth import get_current_user


@pytest.fixture
def client():
    app = create_app()
    return TestClient(app)


def get_test_user_id():
    """Generate a consistent test user ID."""
    return uuid4()


@pytest.fixture
def mock_user():
    """Create a mock user object for testing."""
    user = MagicMock()
    user.id = get_test_user_id()
    user.email = "test@example.com"
    user.name = "Test User"
    user.password_hash = "hashed_password"
    user.created_at = datetime.now(UTC)
    user.updated_at = datetime.now(UTC)
    return user


@pytest.fixture
def mock_conversation():
    """Create a mock conversation object for testing."""
    conv = MagicMock()
    conv.id = uuid4()
    conv.user_id = get_test_user_id()
    conv.title = "Test Conversation"
    conv.created_at = datetime.now(UTC)
    conv.updated_at = datetime.now(UTC)
    conv.extra_data = {}
    return conv


@pytest.fixture
def mock_message():
    """Create a mock message object for testing."""
    msg = MagicMock()
    msg.id = uuid4()
    msg.conversation_id = uuid4()
    msg.role = "user"
    msg.content = "Test message"
    msg.extra_data = None
    msg.created_at = datetime.now(UTC)
    return msg


@pytest.fixture
def authenticated_client_with_user(mock_user):
    """Client with authenticated user - mocks get_current_user dependency."""
    app = create_app()
    test_user_id = mock_user.id

    async def override_get_current_user():
        return mock_user

    app.dependency_overrides[get_current_user] = override_get_current_user

    client = TestClient(app)
    yield client, test_user_id

    app.dependency_overrides.clear()


def create_mock_db_session(test_user_id):
    """Create a mock database session."""
    mock = AsyncMock()
    mock_user_result = MagicMock()
    mock_user_result.scalar_one_or_none.return_value = MagicMock(
        id=test_user_id, email="test@example.com"
    )
    mock.execute.return_value = mock_user_result
    return mock


# ============================================================================
# Create Conversation Tests
# ============================================================================


def test_create_conversation_success(authenticated_client_with_user):
    """Test successful creation of a conversation."""
    from datetime import datetime

    from tests.test_chat_data import conversation_create_payload

    client, test_user_id = authenticated_client_with_user
    app = client.app
    mocked_db = create_mock_db_session(test_user_id)

    # Create mock conversation that will be persisted
    mock_conv_id = uuid4()
    mock_conv = MagicMock()
    mock_conv.id = mock_conv_id
    mock_conv.user_id = test_user_id
    mock_conv.title = conversation_create_payload["title"]
    mock_conv.created_at = datetime.now(UTC)
    mock_conv.updated_at = datetime.now(UTC)
    mock_conv.mode = conversation_create_payload.get("mode", "general")
    mock_conv.system_prompt = conversation_create_payload.get("system_prompt")

    # Mock the add/commit/refresh cycle to actually populate the object
    def mock_commit():
        mock_conv.id = mock_conv_id  # Simulate ID being set on flush/commit
        return None

    def mock_refresh(obj):
        obj.id = mock_conv_id
        obj.created_at = datetime.now(UTC)
        obj.updated_at = datetime.now(UTC)
        return None

    mocked_db.add = MagicMock()
    mocked_db.commit = AsyncMock(side_effect=mock_commit)
    mocked_db.refresh = AsyncMock(side_effect=mock_refresh)

    app.dependency_overrides[get_db] = lambda: mocked_db

    try:
        response = client.post(
            "/api/v1/chat/conversations",
            json=conversation_create_payload,
            headers={"Origin": "http://localhost:5173"},
        )

        assert response.status_code == 201
        data = response.json()
        assert "id" in data
        assert data["title"] == conversation_create_payload["title"]
    finally:
        app.dependency_overrides.clear()


def test_create_conversation_requires_auth():
    """Test that creating a conversation requires authentication."""
    client = TestClient(create_app())
    # Without mocking get_current_user, the request will fail with 401

    # Override to raise 401 (no valid user)
    async def raise_401():
        from fastapi import HTTPException

        raise HTTPException(
            status_code=401, detail="Not authenticated", headers={"WWW-Authenticate": "Bearer"}
        )

    client.app.dependency_overrides[get_current_user] = raise_401

    response = client.post(
        "/api/v1/chat/conversations",
        json={"title": "Test Conversation"},
        headers={"Origin": "http://localhost:5173"},
    )

    assert response.status_code == 401


def test_create_conversation_rejects_missing_origin(authenticated_client_with_user):
    """Test that conversation creation rejects requests without Origin header."""
    from datetime import datetime

    from tests.test_chat_data import conversation_create_payload

    client, test_user_id = authenticated_client_with_user
    app = client.app
    mocked_db = create_mock_db_session(test_user_id)

    # Create mock conversation that will be persisted
    mock_conv_id = uuid4()
    mock_conv = MagicMock()
    mock_conv.id = mock_conv_id
    mock_conv.user_id = test_user_id
    mock_conv.title = conversation_create_payload["title"]
    mock_conv.created_at = datetime.now(UTC)
    mock_conv.updated_at = datetime.now(UTC)
    mock_conv.mode = conversation_create_payload.get("mode", "general")
    mock_conv.system_prompt = conversation_create_payload.get("system_prompt")

    def mock_commit():
        mock_conv.id = mock_conv_id
        return None

    def mock_refresh(obj):
        obj.id = mock_conv_id
        obj.created_at = datetime.now(UTC)
        obj.updated_at = datetime.now(UTC)
        return None

    mocked_db.add = MagicMock()
    mocked_db.commit = AsyncMock(side_effect=mock_commit)
    mocked_db.refresh = AsyncMock(side_effect=mock_refresh)

    app.dependency_overrides[get_db] = lambda: mocked_db

    try:
        response = client.post("/api/v1/chat/conversations", json=conversation_create_payload)
        assert response.status_code == 403
    finally:
        app.dependency_overrides.clear()


# ============================================================================
# List Conversations Tests
# ============================================================================


def test_list_conversations_success(authenticated_client_with_user):
    """Test successful listing of conversations."""
    client, test_user_id = authenticated_client_with_user

    app = client.app
    mocked_db = create_mock_db_session(test_user_id)

    # Mock conversation results
    mock_conv1 = MagicMock()
    mock_conv1.id = uuid4()
    mock_conv1.user_id = test_user_id
    mock_conv1.title = "Conversation 1"
    mock_conv1.created_at = datetime.now(UTC)
    mock_conv1.updated_at = datetime.now(UTC)

    mock_conv2 = MagicMock()
    mock_conv2.id = uuid4()
    mock_conv2.user_id = test_user_id
    mock_conv2.title = "Conversation 2"
    mock_conv2.created_at = datetime.now(UTC)
    mock_conv2.updated_at = datetime.now(UTC)

    mock_conv_result = MagicMock()
    mock_conv_result.scalars.all.return_value = [mock_conv1, mock_conv2]

    mock_total = MagicMock()
    mock_total.scalar_one.return_value = 2

    mocked_db.execute.side_effect = [mock_conv_result, mock_total]
    app.dependency_overrides[get_db] = lambda: mocked_db

    try:
        response = client.get(
            "/api/v1/chat/conversations", headers={"Origin": "http://localhost:5173"}
        )

        assert response.status_code == 200
        data = response.json()
        assert "conversations" in data
        assert "total_count" in data
    finally:
        app.dependency_overrides.clear()


# ============================================================================
# Get Conversation Tests
# ============================================================================


def test_get_conversation_success(authenticated_client_with_user, mock_conversation):
    """Test successful retrieval of a conversation."""
    from datetime import datetime

    client, test_user_id = authenticated_client_with_user

    app = client.app
    mocked_db = create_mock_db_session(test_user_id)

    # Ensure mock_conversation has all required attributes for validation
    mock_conversation.id = mock_conversation.id or uuid4()
    mock_conversation.user_id = test_user_id
    mock_conversation.title = "Test Conversation"
    mock_conversation.created_at = mock_conversation.created_at or datetime.now(UTC)
    mock_conversation.updated_at = mock_conversation.updated_at or datetime.now(UTC)
    mock_conversation.extra_data = {}

    # Create result for conversation query
    conv_result = MagicMock()
    conv_result.scalar_one_or_none.return_value = mock_conversation

    # Create result for message count query
    count_result = MagicMock()
    count_result.scalar_one.return_value = 0

    mocked_db.execute.side_effect = [conv_result, count_result]
    app.dependency_overrides[get_db] = lambda: mocked_db

    try:
        response = client.get(
            f"/api/v1/chat/conversations/{mock_conversation.id}",
            headers={"Origin": "http://localhost:5173"},
        )

        assert response.status_code == 200
    finally:
        app.dependency_overrides.clear()


def test_get_conversation_404_for_other_user(
    authenticated_client_with_user, mock_conversation, mock_user
):
    """Test that accessing another user's conversation returns 404."""
    client, test_user_id = authenticated_client_with_user

    app = client.app
    mocked_db = create_mock_db_session(test_user_id)

    # Mock conversation not found for this user
    mock_conv_result = MagicMock()
    mock_conv_result.scalar_one_or_none.return_value = None  # Not found for this user

    mocked_db.execute.return_value = mock_conv_result
    app.dependency_overrides[get_db] = lambda: mocked_db

    try:
        response = client.get(
            f"/api/v1/chat/conversations/{mock_conversation.id}",
            headers={"Origin": "http://localhost:5173"},
        )

        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()
    finally:
        app.dependency_overrides.clear()


def test_get_conversation_requires_auth():
    """Test that getting a conversation requires authentication."""
    client = TestClient(create_app())

    async def raise_401():
        from fastapi import HTTPException

        raise HTTPException(
            status_code=401, detail="Not authenticated", headers={"WWW-Authenticate": "Bearer"}
        )

    client.app.dependency_overrides[get_current_user] = raise_401

    response = client.get("/api/v1/chat/conversations/some-uuid")
    assert response.status_code == 401


# ============================================================================
# Get Messages Tests
# ============================================================================


def test_get_messages_success(authenticated_client_with_user):
    """Test successful retrieval of messages."""
    client, test_user_id = authenticated_client_with_user
    conv_id = uuid4()

    app = client.app
    mocked_db = create_mock_db_session(test_user_id)

    # Mock conversation exists for user
    mock_conv_result = MagicMock()
    mock_conv_result.scalar_one_or_none.return_value = MagicMock(id=conv_id, user_id=test_user_id)

    # Mock messages
    mock_msg1 = MagicMock()
    mock_msg1.id = uuid4()
    mock_msg1.conversation_id = conv_id
    mock_msg1.role = "user"
    mock_msg1.content = "Hello"
    mock_msg1.extra_data = None
    mock_msg1.created_at = datetime.now(UTC)

    mock_msg_result = MagicMock()
    mock_msg_result.scalars.all.return_value = [mock_msg1]

    # Chain the execute responses
    mocked_db.execute.side_effect = [mock_conv_result, mock_msg_result]
    app.dependency_overrides[get_db] = lambda: mocked_db

    try:
        response = client.get(
            f"/api/v1/chat/conversations/{conv_id}/messages",
            headers={"Origin": "http://localhost:5173"},
        )

        assert response.status_code == 200
        data = response.json()
        assert "messages" in data
        assert "conversation_id" in data
    finally:
        app.dependency_overrides.clear()


# ============================================================================
# Chat Endpoint Tests
# ============================================================================


def test_chat_creates_new_conversation(authenticated_client_with_user):
    """Test that chat creates a new conversation when none specified."""
    from datetime import datetime

    from tests.test_chat_data import chat_request_new_conv

    client, test_user_id = authenticated_client_with_user

    app = client.app
    mocked_db = create_mock_db_session(test_user_id)

    # Create mock conversation that will be persisted
    mock_conv_id = uuid4()
    mock_conv = MagicMock()
    mock_conv.id = None  # Will be set after flush
    mock_conv.user_id = test_user_id
    mock_conv.title = "New Conversation"
    mock_conv.updated_at = datetime.now(UTC)
    mock_conv.extra_data = {}

    # Mock user query result
    mock_user_result = MagicMock()
    mock_user = MagicMock()
    mock_user.id = test_user_id
    mock_user_result.scalar_one_or_none.return_value = mock_user

    # Mock LLM response - choices[0].message needs to be a dict-like with .get() method
    mock_llm_response = MagicMock()
    mock_choice = MagicMock()
    mock_choice.message = MagicMock()
    mock_choice.message.get = MagicMock(return_value="Hello! How can I help?")
    mock_llm_response.choices = [mock_choice]
    mock_llm_response.usage = {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}

    # Mock conversation query result (scalar_one_or_none returns None for conversation_id check)
    conv_result = MagicMock()
    conv_result.scalar_one_or_none.return_value = None

    # Mock message count result
    msg_count_result = MagicMock()
    msg_count_result.scalar_one.return_value = 0

    def mock_flush():
        mock_conv.id = mock_conv_id  # Simulate ID being set on flush
        return None

    def mock_commit():
        return None

    mocked_db.execute.side_effect = [conv_result, msg_count_result]
    mocked_db.add = MagicMock()
    mocked_db.flush = AsyncMock(side_effect=mock_flush)
    mocked_db.commit = AsyncMock(side_effect=mock_commit)

    app.dependency_overrides[get_db] = lambda: mocked_db

    with patch("src.routers.chat.LLMClient") as mock_llm_client:
        mock_llm_instance = MagicMock()
        mock_llm_instance.chat = AsyncMock(return_value=mock_llm_response)
        mock_llm_instance.__aenter__ = AsyncMock(return_value=mock_llm_instance)
        mock_llm_instance.__aexit__ = AsyncMock(return_value=None)
        mock_llm_client.return_value = mock_llm_instance

        try:
            response = client.post(
                "/api/v1/chat/",
                json=chat_request_new_conv,
                headers={"Origin": "http://localhost:5173"},
            )

            assert response.status_code == 200
            data = response.json()
            assert "message" in data
            assert data["message"]["content"] == "Hello! How can I help?"
        finally:
            app.dependency_overrides.clear()


def test_chat_continues_existing_conversation(authenticated_client_with_user):
    """Test that chat continues an existing conversation."""
    from datetime import datetime

    from tests.test_chat_data import chat_request_continue_conv

    client, test_user_id = authenticated_client_with_user
    conv_id = uuid4()

    app = client.app
    mocked_db = create_mock_db_session(test_user_id)

    # Mock user lookup
    mock_user_result = MagicMock()
    mock_user = MagicMock()
    mock_user.id = test_user_id
    mock_user_result.scalar_one_or_none.return_value = mock_user

    # Mock conversation exists for user
    mock_conv = MagicMock()
    mock_conv.id = conv_id
    mock_conv.user_id = test_user_id
    mock_conv.updated_at = datetime.now(UTC)
    mock_conv.extra_data = None

    # Mock existing messages
    mock_msg = MagicMock()
    mock_msg.id = uuid4()
    mock_msg.conversation_id = conv_id
    mock_msg.role = "user"
    mock_msg.content = "Previous message"
    mock_msg.extra_data = None
    mock_msg.created_at = datetime.now(UTC)

    # Mock LLM response - choices[0].message needs to be a dict-like with .get() method
    mock_llm_response = MagicMock()
    mock_choice = MagicMock()
    mock_choice.message = MagicMock()
    mock_choice.message.get = MagicMock(return_value="I can help with that!")
    mock_llm_response.choices = [mock_choice]
    mock_llm_response.usage = {"prompt_tokens": 20, "completion_tokens": 10, "total_tokens": 30}

    # Chain execute responses
    conv_result = MagicMock()
    conv_result.scalar_one_or_none.return_value = mock_conv

    msg_result = MagicMock()
    msg_result.scalars.all.return_value = [mock_msg]

    count_result = MagicMock()
    count_result.scalar_one.return_value = 1

    mocked_db.execute.side_effect = [conv_result, msg_result, count_result]
    mocked_db.add = MagicMock()
    mocked_db.commit = AsyncMock()

    app.dependency_overrides[get_db] = lambda: mocked_db

    with patch("src.routers.chat.LLMClient") as mock_llm_client:
        mock_llm_instance = MagicMock()
        mock_llm_instance.chat = AsyncMock(return_value=mock_llm_response)
        mock_llm_instance.__aenter__ = AsyncMock(return_value=mock_llm_instance)
        mock_llm_instance.__aexit__ = AsyncMock(return_value=None)
        mock_llm_client.return_value = mock_llm_instance

        try:
            response = client.post(
                "/api/v1/chat/",
                json=chat_request_continue_conv,
                headers={"Origin": "http://localhost:5173"},
            )

            assert response.status_code == 200
        finally:
            app.dependency_overrides.clear()


def test_chat_llm_error_returns_502(authenticated_client_with_user):
    """Test that LLM errors result in 502 Bad Gateway."""
    from tests.test_chat_data import chat_request_new_conv

    client, test_user_id = authenticated_client_with_user

    app = client.app
    mocked_db = create_mock_db_session(test_user_id)

    # Mock user lookup
    mock_user_result = MagicMock()
    mock_user = MagicMock()
    mock_user.id = test_user_id
    mock_user_result.scalar_one_or_none.return_value = mock_user

    mocked_db.execute.return_value = mock_user_result
    app.dependency_overrides[get_db] = lambda: mocked_db

    with patch("src.routers.chat.LLMClient") as mock_llm_client:
        mock_llm_instance = MagicMock()
        mock_llm_instance.chat = AsyncMock(side_effect=Exception("LLM API error"))
        mock_llm_instance.__aenter__ = AsyncMock(return_value=mock_llm_instance)
        mock_llm_instance.__aexit__ = AsyncMock(return_value=None)
        mock_llm_client.return_value = mock_llm_instance

        try:
            response = client.post(
                "/api/v1/chat/",
                json=chat_request_new_conv,
                headers={"Origin": "http://localhost:5173"},
            )

            assert response.status_code == 502
        finally:
            app.dependency_overrides.clear()


def test_chat_requires_auth():
    """Test that chat endpoint requires authentication."""
    from tests.test_chat_data import chat_request_new_conv

    client = TestClient(create_app())

    async def raise_401():
        from fastapi import HTTPException

        raise HTTPException(
            status_code=401, detail="Not authenticated", headers={"WWW-Authenticate": "Bearer"}
        )

    client.app.dependency_overrides[get_current_user] = raise_401

    response = client.post(
        "/api/v1/chat/", json=chat_request_new_conv, headers={"Origin": "http://localhost:5173"}
    )

    assert response.status_code == 401


# ============================================================================
# Delete Conversation Tests
# ============================================================================


def test_delete_conversation_success(authenticated_client_with_user):
    """Test successful deletion of a conversation."""
    from datetime import datetime

    client, test_user_id = authenticated_client_with_user
    conv_id = uuid4()

    app = client.app
    mocked_db = create_mock_db_session(test_user_id)

    # Mock conversation exists for user with all required attributes
    mock_conv = MagicMock()
    mock_conv.id = conv_id
    mock_conv.user_id = test_user_id
    mock_conv.title = "Test Conversation"
    mock_conv.created_at = datetime.now(UTC)
    mock_conv.updated_at = datetime.now(UTC)
    mock_conv.extra_data = {}

    # Mock result for conversation query
    conv_result = MagicMock()
    conv_result.scalar_one_or_none.return_value = mock_conv

    mocked_db.execute.return_value = conv_result
    mocked_db.delete = AsyncMock()
    mocked_db.commit = AsyncMock()

    app.dependency_overrides[get_db] = lambda: mocked_db

    try:
        response = client.delete(
            f"/api/v1/chat/conversations/{conv_id}", headers={"Origin": "http://localhost:5173"}
        )

        assert response.status_code == 204
    finally:
        app.dependency_overrides.clear()


def test_delete_conversation_404_for_other_user(authenticated_client_with_user):
    """Test that deleting another user's conversation returns 404."""
    client, test_user_id = authenticated_client_with_user

    app = client.app
    mocked_db = create_mock_db_session(test_user_id)

    # Mock conversation not found for this user
    mock_conv_result = MagicMock()
    mock_conv_result.scalar_one_or_none.return_value = None

    mocked_db.execute.return_value = mock_conv_result
    app.dependency_overrides[get_db] = lambda: mocked_db

    try:
        response = client.delete(
            f"/api/v1/chat/conversations/{uuid4()}", headers={"Origin": "http://localhost:5173"}
        )

        assert response.status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_delete_conversation_requires_auth():
    """Test that deleting a conversation requires authentication."""
    client = TestClient(create_app())

    async def raise_401():
        from fastapi import HTTPException

        raise HTTPException(
            status_code=401, detail="Not authenticated", headers={"WWW-Authenticate": "Bearer"}
        )

    client.app.dependency_overrides[get_current_user] = raise_401

    response = client.delete("/api/v1/chat/conversations/some-uuid")
    assert response.status_code == 401


# ============================================================================
# Auth Mode Tests (Origin validation)
# ============================================================================


def test_chat_rejects_missing_origin(authenticated_client_with_user):
    """Test that chat rejects requests without Origin header."""
    from datetime import datetime

    from tests.test_chat_data import chat_request_new_conv

    client, test_user_id = authenticated_client_with_user

    app = client.app
    mocked_db = create_mock_db_session(test_user_id)

    # Create mock conversation that will be persisted
    mock_conv_id = uuid4()
    mock_conv = MagicMock()
    mock_conv.id = None  # Will be set after flush
    mock_conv.user_id = test_user_id
    mock_conv.title = "New Conversation"
    mock_conv.updated_at = datetime.now(UTC)
    mock_conv.extra_data = {}

    # Mock user query result
    mock_user_result = MagicMock()
    mock_user = MagicMock()
    mock_user.id = test_user_id
    mock_user_result.scalar_one_or_none.return_value = mock_user

    # Mock conversation query result (scalar_one_or_none returns None for conversation_id check)
    conv_result = MagicMock()
    conv_result.scalar_one_or_none.return_value = None

    # Mock message count result
    msg_count_result = MagicMock()
    msg_count_result.scalar_one.return_value = 0

    def mock_flush():
        mock_conv.id = mock_conv_id  # Simulate ID being set on flush
        return None

    def mock_commit():
        return None

    mocked_db.execute.side_effect = [conv_result, msg_count_result]
    mocked_db.add = MagicMock()
    mocked_db.flush = AsyncMock(side_effect=mock_flush)
    mocked_db.commit = AsyncMock(side_effect=mock_commit)

    app.dependency_overrides[get_db] = lambda: mocked_db

    with patch("src.routers.chat.LLMClient") as mock_llm_client:
        mock_llm_instance = MagicMock()
        mock_llm_instance.chat = AsyncMock(return_value=MagicMock(choices=[], usage={}))
        mock_llm_instance.__aenter__ = AsyncMock(return_value=mock_llm_instance)
        mock_llm_instance.__aexit__ = AsyncMock(return_value=None)
        mock_llm_client.return_value = mock_llm_instance

        try:
            response = client.post("/api/v1/chat/", json=chat_request_new_conv)
            assert response.status_code == 403
        finally:
            app.dependency_overrides.clear()


def test_chat_rejects_untrusted_origin(authenticated_client_with_user):
    """Test that chat rejects Origin not in allowed list."""
    from datetime import datetime

    from tests.test_chat_data import chat_request_new_conv

    client, test_user_id = authenticated_client_with_user

    app = client.app
    mocked_db = create_mock_db_session(test_user_id)

    # Create mock conversation that will be persisted
    mock_conv_id = uuid4()
    mock_conv = MagicMock()
    mock_conv.id = None  # Will be set after flush
    mock_conv.user_id = test_user_id
    mock_conv.title = "New Conversation"
    mock_conv.updated_at = datetime.now(UTC)
    mock_conv.extra_data = {}

    # Mock user query result
    mock_user_result = MagicMock()
    mock_user = MagicMock()
    mock_user.id = test_user_id
    mock_user_result.scalar_one_or_none.return_value = mock_user

    # Mock conversation query result (scalar_one_or_none returns None for conversation_id check)
    conv_result = MagicMock()
    conv_result.scalar_one_or_none.return_value = None

    # Mock message count result
    msg_count_result = MagicMock()
    msg_count_result.scalar_one.return_value = 0

    def mock_flush():
        mock_conv.id = mock_conv_id  # Simulate ID being set on flush
        return None

    def mock_commit():
        return None

    mocked_db.execute.side_effect = [conv_result, msg_count_result]
    mocked_db.add = MagicMock()
    mocked_db.flush = AsyncMock(side_effect=mock_flush)
    mocked_db.commit = AsyncMock(side_effect=mock_commit)

    app.dependency_overrides[get_db] = lambda: mocked_db

    with patch("src.routers.chat.LLMClient") as mock_llm_client:
        mock_llm_instance = MagicMock()
        mock_llm_instance.chat = AsyncMock(return_value=MagicMock(choices=[], usage={}))
        mock_llm_instance.__aenter__ = AsyncMock(return_value=mock_llm_instance)
        mock_llm_instance.__aexit__ = AsyncMock(return_value=None)
        mock_llm_client.return_value = mock_llm_instance

        try:
            response = client.post(
                "/api/v1/chat/", json=chat_request_new_conv, headers={"Origin": "https://evil.com"}
            )
            assert response.status_code == 403
        finally:
            app.dependency_overrides.clear()


# ============================================================================
# Web Search Endpoint Tests
# ============================================================================


def test_web_search_requires_auth():
    """Test that web search endpoint requires authentication."""
    client = TestClient(create_app())

    async def raise_401():
        from fastapi import HTTPException

        raise HTTPException(
            status_code=401, detail="Not authenticated", headers={"WWW-Authenticate": "Bearer"}
        )

    client.app.dependency_overrides[get_current_user] = raise_401

    response = client.get("/api/v1/chat/search?q=test", headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 401


@patch("src.routers.chat.get_web_search_client")
def test_web_search_requires_origin(mock_get_client, authenticated_client_with_user):
    """Test that web search endpoint requires Origin header."""
    client, test_user_id = authenticated_client_with_user

    response = client.get("/api/v1/chat/search?q=test")
    assert response.status_code == 403


@patch("src.routers.chat.get_web_search_client")
def test_web_search_requires_trusted_origin(mock_get_client, authenticated_client_with_user):
    """Test that web search rejects Origin not in allowed list."""
    client, test_user_id = authenticated_client_with_user

    response = client.get("/api/v1/chat/search?q=test", headers={"Origin": "https://evil.com"})
    assert response.status_code == 403


@patch("src.routers.chat.get_web_search_client")
def test_web_search_success(mock_get_client, authenticated_client_with_user):
    """Test successful web search."""
    client, test_user_id = authenticated_client_with_user

    mock_client = MagicMock()
    mock_result1 = MagicMock()
    mock_result1.title = "Result 1"
    mock_result1.url = "https://example.com/1"
    mock_result1.content = "Snippet 1"
    mock_result2 = MagicMock()
    mock_result2.title = "Result 2"
    mock_result2.url = "https://example.com/2"
    mock_result2.content = "Snippet 2"
    mock_client.search.return_value = [mock_result1, mock_result2]
    mock_get_client.return_value = mock_client

    try:
        response = client.get(
            "/api/v1/chat/search?q=test query", headers={"Origin": "http://localhost:5173"}
        )

        assert response.status_code == 200
        data = response.json()
        assert "results" in data
        assert len(data["results"]) == 2
        assert data["results"][0]["title"] == "Result 1"
        assert data["results"][0]["url"] == "https://example.com/1"
        assert data["results"][0]["snippet"] == "Snippet 1"
    finally:
        mock_get_client.reset_mock()


@patch("src.routers.chat.get_web_search_client")
def test_web_search_empty_query_returns_400(mock_get_client, authenticated_client_with_user):
    """Test that empty query returns 400 Bad Request."""
    client, test_user_id = authenticated_client_with_user

    response = client.get("/api/v1/chat/search?q=", headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 400
    assert "search query must not be empty" in response.json()["detail"].lower()


@patch("src.routers.chat.get_web_search_client")
def test_web_search_no_results_returns_empty_list(mock_get_client, authenticated_client_with_user):
    """Test that NoResultsError returns empty results list."""
    from src.services.web_search import NoResultsError

    client, test_user_id = authenticated_client_with_user

    mock_client = MagicMock()
    mock_client.search.side_effect = NoResultsError("No results found")
    mock_get_client.return_value = mock_client

    try:
        response = client.get(
            "/api/v1/chat/search?q=nonexistent", headers={"Origin": "http://localhost:5173"}
        )

        assert response.status_code == 200
        data = response.json()
        assert data["results"] == []
        assert "no results" in data["message"].lower()
    finally:
        mock_get_client.reset_mock()


@patch("src.routers.chat.get_web_search_client")
def test_web_search_web_search_error_returns_empty_results(
    mock_get_client, authenticated_client_with_user
):
    """Test that WebSearchError returns empty results gracefully instead of 502."""
    from src.services.web_search import WebSearchError

    client, test_user_id = authenticated_client_with_user

    mock_client = MagicMock()
    mock_client.search.side_effect = WebSearchError("API connection failed")
    mock_get_client.return_value = mock_client

    try:
        response = client.get(
            "/api/v1/chat/search?q=test", headers={"Origin": "http://localhost:5173"}
        )

        assert response.status_code == 200
        data = response.json()
        assert data["results"] == []
        assert "temporarily unavailable" in data["message"].lower()
    finally:
        mock_get_client.reset_mock()


@patch("src.routers.chat.get_web_search_client")
def test_web_search_rate_limit_error_returns_empty_results(
    mock_get_client, authenticated_client_with_user
):
    """Test that RateLimitError returns empty results gracefully."""
    from src.services.web_search import RateLimitError

    client, test_user_id = authenticated_client_with_user

    mock_client = MagicMock()
    mock_client.search.side_effect = RateLimitError("Rate limit exceeded")
    mock_get_client.return_value = mock_client

    try:
        response = client.get(
            "/api/v1/chat/search?q=test", headers={"Origin": "http://localhost:5173"}
        )

        assert response.status_code == 200
        data = response.json()
        assert data["results"] == []
        assert "temporarily unavailable" in data["message"].lower()
    finally:
        mock_get_client.reset_mock()
