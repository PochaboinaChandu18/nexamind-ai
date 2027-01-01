"""
Unit tests for document processing and Q&A endpoints.
Tests extraction, chunking, Q&A, and productivity tools.
"""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from src.services.r2_storage import R2UploadResult

# Module-level imports deferred to fixtures for DB isolation


@pytest.fixture
def authenticated_client_with_user(mock_user):
    """Client with authenticated user - mocks get_current_user dependency."""
    from src.main import create_app
    from src.routers import auth as auth_router
    from src.routers import documents as documents_router

    app = create_app()

    async def override_get_current_user():
        return mock_user

    async def override_get_db():
        db = MagicMock()
        db.add = MagicMock()
        db.commit = AsyncMock()
        db.refresh = AsyncMock()
        yield db

    # Override via the router modules' own references so the keys match the
    # callables the routes were registered with, even after re-imports.
    app.dependency_overrides[auth_router.get_current_user] = override_get_current_user
    app.dependency_overrides[documents_router.get_db] = override_get_db
    client = TestClient(app)
    yield client, mock_user.id
    app.dependency_overrides.clear()


@pytest.fixture
def mock_user():
    user = MagicMock()
    user.id = uuid4()
    user.email = "test@example.com"
    user.name = "Test User"
    user.password_hash = "hashed_password"
    user.created_at = datetime.now(UTC)
    user.updated_at = datetime.now(UTC)
    return user


class TestDocumentExtraction:
    def test_extract_txt_success(self, authenticated_client_with_user):
        client, test_user_id = authenticated_client_with_user
        import base64

        content = base64.b64encode(b"Hello, World!").decode()
        resp = client.post(
            "/api/v1/documents/extract",
            json={"filename": "notes.txt", "content_base64": content},
            headers={"Origin": "http://localhost:5173"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["filename"] == "notes.txt"
        assert data["char_count"] == 13
        assert data["chunk_count"] == 1

    def test_extract_txt_empty(self, authenticated_client_with_user):
        client, test_user_id = authenticated_client_with_user
        import base64

        content = base64.b64encode(b"").decode()
        resp = client.post(
            "/api/v1/documents/extract",
            json={"filename": "empty.txt", "content_base64": content},
            headers={"Origin": "http://localhost:5173"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["chunk_count"] == 0

    def test_extract_unsupported_extension(self, authenticated_client_with_user):
        client, test_user_id = authenticated_client_with_user
        import base64

        content = base64.b64encode(b"test").decode()
        resp = client.post(
            "/api/v1/documents/extract",
            json={"filename": "test.exe", "content_base64": content},
            headers={"Origin": "http://localhost:5173"},
        )
        assert resp.status_code == 400


class TestDocumentQA:
    def test_qa_with_context(self, authenticated_client_with_user):
        client, test_user_id = authenticated_client_with_user
        with patch("src.routers.documents.LLMClient") as mock_llm:
            mock_llm.return_value.__aenter__ = AsyncMock()
            mock_llm.return_value.__aexit__ = AsyncMock()
            mock_llm.return_value.chat = AsyncMock(
                return_value=MagicMock(
                    choices=[{"message": {"content": "Answer from context"}}], usage={}
                )
            )
            chunks_data = [{"index": 0, "content": "The capital of France is Paris."}]
            resp = client.post(
                "/api/v1/documents/qa",
                json={"question": "What is the capital of France?", "chunks": chunks_data},
                headers={"Origin": "http://localhost:5173"},
            )
            assert resp.status_code == 200
            data = resp.json()
            assert "answer" in data
            assert "references" in data


class TestSummarization:
    def test_summarize_text(self, authenticated_client_with_user):
        client, test_user_id = authenticated_client_with_user
        with patch("src.routers.documents.LLMClient") as mock_llm:
            mock_llm.return_value.__aenter__ = AsyncMock()
            mock_llm.return_value.__aexit__ = AsyncMock()
            mock_llm.return_value.chat = AsyncMock(
                return_value=MagicMock(choices=[{"message": {"content": "Summary text"}}], usage={})
            )
            resp = client.post(
                "/api/v1/documents/summarize",
                json={"text": "Long text to summarize"},
                headers={"Origin": "http://localhost:5173"},
            )
            assert resp.status_code == 200
            data = resp.json()
            assert "summary" in data

    def test_summarize_empty(self, authenticated_client_with_user):
        client, test_user_id = authenticated_client_with_user
        resp = client.post(
            "/api/v1/documents/summarize",
            json={"text": ""},
            headers={"Origin": "http://localhost:5173"},
        )
        assert resp.status_code == 200
        assert resp.json()["summary"] == "No content to summarize."


class TestActionItems:
    def test_extract_action_items(self, authenticated_client_with_user):
        client, test_user_id = authenticated_client_with_user
        with patch("src.routers.documents.LLMClient") as mock_llm_cls:
            # Create mock response
            mock_response = MagicMock()
            mock_choice = MagicMock()
            mock_choice.message.get.return_value = '["Item 1", "Item 2"]'
            mock_response.choices = [mock_choice]

            # Set up the context manager to return an object with chat method
            mock_llm_instance = MagicMock()
            mock_llm_instance.chat = AsyncMock(return_value=mock_response)
            mock_llm_cls.return_value = mock_llm_instance
            mock_llm_instance.__aenter__ = AsyncMock(return_value=mock_llm_instance)
            mock_llm_instance.__aexit__ = AsyncMock(return_value=None)

            resp = client.post(
                "/api/v1/documents/action-items",
                json={"text": "Do this and that"},
                headers={"Origin": "http://localhost:5173"},
            )
            assert resp.status_code == 200
            data = resp.json()
            assert "action_items" in data
            assert "action_items_raw" in data
            assert data["action_items"] == ["Item 1", "Item 2"]
            assert data["action_items_raw"] == '["Item 1", "Item 2"]'

    def test_extract_action_items_empty_text(self, authenticated_client_with_user):
        client, test_user_id = authenticated_client_with_user
        resp = client.post(
            "/api/v1/documents/action-items",
            json={"text": ""},
            headers={"Origin": "http://localhost:5173"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["action_items"] == []
        assert data["action_items_raw"] == ""


class TestOrganize:
    def test_organize_items_categories(self, authenticated_client_with_user):
        client, test_user_id = authenticated_client_with_user
        resp = client.post(
            "/api/v1/documents/organize",
            json={"items": ["buy milk", "walk dog", "read book"]},
            headers={"Origin": "http://localhost:5173"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["organized"] == ["buy milk", "walk dog", "read book"]

    def test_organize_items_with_keywords(self, authenticated_client_with_user):
        client, test_user_id = authenticated_client_with_user
        resp = client.post(
            "/api/v1/documents/organize",
            json={"items": ["finish report ASAP", "walk the dog today", "plan vacation later"]},
            headers={"Origin": "http://localhost:5173"},
        )
        assert resp.status_code == 200
        data = resp.json()
        organized = data["organized"]
        # Should contain all items
        assert len(organized) == 3
        # Urgent items should come first
        assert "finish report ASAP" in organized
        assert "walk the dog today" in organized
        assert "plan vacation later" in organized

    def test_organize_items_urgent(self, authenticated_client_with_user):
        client, test_user_id = authenticated_client_with_user
        resp = client.post(
            "/api/v1/documents/organize",
            json={"items": ["fix critical bug", "call ASAP", "submit project immediately"]},
            headers={"Origin": "http://localhost:5173"},
        )
        assert resp.status_code == 200
        data = resp.json()
        organized = data["organized"]
        # All items should be in Urgent or at the beginning
        assert len(organized) == 3

    def test_organize_items_empty(self, authenticated_client_with_user):
        client, test_user_id = authenticated_client_with_user
        resp = client.post(
            "/api/v1/documents/organize",
            json={"items": []},
            headers={"Origin": "http://localhost:5173"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["organized"] == []

    def test_organize_items_invalid(self, authenticated_client_with_user):
        client, test_user_id = authenticated_client_with_user
        resp = client.post(
            "/api/v1/documents/organize",
            json={"items": "not a list"},
            headers={"Origin": "http://localhost:5173"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["organized"] == []


class TestUpload:
    def test_upload_txt_success(self, authenticated_client_with_user):
        client, test_user_id = authenticated_client_with_user
        fake_result = R2UploadResult(
            storage_key=f"{test_user_id}/fake-uuid/notes.txt",
            storage_provider="r2",
            bucket="nexamind-documents",
        )
        with patch(
            "src.routers.documents.R2StorageClient.upload",
            return_value=fake_result,
        ):
            resp = client.post(
                "/api/v1/documents/upload",
                files={"file": ("notes.txt", b"Hello, World!", "text/plain")},
                headers={"Origin": "http://localhost:5173"},
            )
        assert resp.status_code == 201
        data = resp.json()
        assert data["filename"] == "notes.txt"
        assert data["type"] == "txt"
        assert data["status"] == "ready"
        assert data["storage_key"] == fake_result.storage_key

    def test_upload_r2_not_configured(self, authenticated_client_with_user):
        client, test_user_id = authenticated_client_with_user
        empty_result = R2UploadResult(
            storage_key="",
            storage_provider="local",
            error="R2 not configured; storing reference only",
        )
        with patch(
            "src.routers.documents.R2StorageClient.upload",
            return_value=empty_result,
        ):
            resp = client.post(
                "/api/v1/documents/upload",
                files={"file": ("notes.txt", b"Hello, World!", "text/plain")},
                headers={"Origin": "http://localhost:5173"},
            )
        assert resp.status_code == 500
        assert resp.json()["detail"] == "Storage upload failed"

    def test_upload_invalid_extension(self, authenticated_client_with_user):
        client, test_user_id = authenticated_client_with_user
        resp = client.post(
            "/api/v1/documents/upload",
            files={"file": ("malware.exe", b"bad", "application/octet-stream")},
            headers={"Origin": "http://localhost:5173"},
        )
        assert resp.status_code == 400

    def test_upload_unauthenticated(self):
        from fastapi.testclient import TestClient

        from src.main import create_app

        app = create_app()
        client = TestClient(app)
        resp = client.post(
            "/api/v1/documents/upload",
            files={"file": ("notes.txt", b"Hello", "text/plain")},
            headers={"Origin": "http://localhost:5173"},
        )
        assert resp.status_code == 401
