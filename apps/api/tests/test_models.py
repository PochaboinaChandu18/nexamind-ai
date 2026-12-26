"""
Unit tests for SQLAlchemy models.
Tests model definitions, columns, relationships, constraints, UUIDs, and enum values.
No live database required.
"""

import pytest
from sqlalchemy.dialects.postgresql import UUID as PG_UUID

from src.models import (
    Base,
    Conversation,
    Document,
    DocumentChunk,
    DocumentStatus,
    DocumentType,
    Message,
    MessageRole,
    User,
)


class TestModelImports:
    """Test that all models and enums can be imported."""

    def test_base_imported(self):
        assert Base is not None
        assert hasattr(Base, "metadata")

    def test_user_imported(self):
        assert User is not None

    def test_conversation_imported(self):
        assert Conversation is not None

    def test_message_imported(self):
        assert Message is not None

    def test_message_role_imported(self):
        assert MessageRole is not None

    def test_document_imported(self):
        assert Document is not None

    def test_document_chunk_imported(self):
        assert DocumentChunk is not None

    def test_document_type_imported(self):
        assert DocumentType is not None

    def test_document_status_imported(self):
        assert DocumentStatus is not None


class TestUserModel:
    """Test User model definition."""

    def test_tablename(self):
        assert User.__tablename__ == "users"

    def test_columns_exist(self):
        cols = {c.name for c in User.__table__.columns}
        expected = {"id", "email", "password_hash", "name", "created_at", "updated_at"}
        assert expected.issubset(cols)

    def test_id_column(self):
        col = User.__table__.columns["id"]
        assert col.primary_key is True
        assert isinstance(col.type, PG_UUID)
        assert col.type.as_uuid is True
        # Default should be Python-side uuid4
        assert col.default is not None

    def test_email_column(self):
        col = User.__table__.columns["email"]
        assert col.type.length == 255
        assert col.nullable is False
        assert col.unique is True

    def test_password_hash_column(self):
        col = User.__table__.columns["password_hash"]
        assert col.type.length == 255
        assert col.nullable is False

    def test_name_column(self):
        col = User.__table__.columns["name"]
        assert col.type.length == 100
        assert col.nullable is True

    def test_created_at_column(self):
        col = User.__table__.columns["created_at"]
        assert col.nullable is False
        assert col.default is not None

    def test_updated_at_column(self):
        col = User.__table__.columns["updated_at"]
        assert col.nullable is False
        assert col.default is not None
        assert col.onupdate is not None

    def test_relationships(self):
        rels = {r.key for r in User.__mapper__.relationships}
        assert "conversations" in rels
        assert "documents" in rels

    def test_conversations_relationship(self):
        rel = User.__mapper__.relationships["conversations"]
        assert rel.target.name == "conversations"
        assert rel.back_populates == "user"
        assert "delete-orphan" in rel.cascade
        assert rel.lazy == "selectin"

    def test_documents_relationship(self):
        rel = User.__mapper__.relationships["documents"]
        assert rel.target.name == "documents"
        assert rel.back_populates == "user"
        assert "delete-orphan" in rel.cascade
        assert rel.lazy == "selectin"

    def test_no_duplicate_index_on_email(self):
        # unique=True on email creates a UniqueConstraint (which the DB backs with a
        # unique index); no additional explicit Index exists in __table_args__
        email_col = User.__table__.columns["email"]
        assert email_col.unique is True

        # Verify no explicit duplicate index was added in __table_args__
        idx_names = {idx.name for idx in User.__table__.indexes}
        assert len(idx_names) == 0

        # Verify exactly one UniqueConstraint on email
        email_uq = [
            c
            for c in User.__table__.constraints
            if c.__class__.__name__ == "UniqueConstraint"
            and "email" in [col.name for col in c.columns]
        ]
        assert len(email_uq) == 1


class TestConversationModel:
    """Test Conversation model definition."""

    def test_tablename(self):
        assert Conversation.__tablename__ == "conversations"

    def test_columns_exist(self):
        cols = {c.name for c in Conversation.__table__.columns}
        expected = {"id", "user_id", "title", "created_at", "updated_at"}
        assert expected.issubset(cols)

    def test_id_column(self):
        col = Conversation.__table__.columns["id"]
        assert col.primary_key is True
        assert isinstance(col.type, PG_UUID)
        assert col.type.as_uuid is True

    def test_user_id_column(self):
        col = Conversation.__table__.columns["user_id"]
        assert col.nullable is False
        assert isinstance(col.type, PG_UUID)
        assert col.type.as_uuid is True
        # Check FK
        fks = list(col.foreign_keys)
        assert len(fks) == 1
        assert fks[0].target_fullname == "users.id"
        assert fks[0].ondelete == "CASCADE"

    def test_title_column(self):
        col = Conversation.__table__.columns["title"]
        assert col.type.length == 200
        assert col.nullable is False

    def test_timestamps(self):
        for col_name in ("created_at", "updated_at"):
            col = Conversation.__table__.columns[col_name]
            assert col.nullable is False
            assert col.default is not None

    def test_updated_at_onupdate(self):
        col = Conversation.__table__.columns["updated_at"]
        assert col.onupdate is not None

    def test_relationships(self):
        rels = {r.key for r in Conversation.__mapper__.relationships}
        assert "user" in rels
        assert "messages" in rels

    def test_user_relationship(self):
        rel = Conversation.__mapper__.relationships["user"]
        assert rel.target.name == "users"
        assert rel.back_populates == "conversations"
        assert rel.lazy == "selectin"

    def test_messages_relationship(self):
        rel = Conversation.__mapper__.relationships["messages"]
        assert rel.target.name == "messages"
        assert rel.back_populates == "conversation"
        assert "delete-orphan" in rel.cascade
        assert rel.lazy == "selectin"
        assert rel.order_by is not None

    def test_composite_index(self):
        idx_names = {idx.name for idx in Conversation.__table__.indexes}
        assert "ix_conversations_user_created" in idx_names


class TestMessageModel:
    """Test Message model definition."""

    def test_tablename(self):
        assert Message.__tablename__ == "messages"

    def test_columns_exist(self):
        cols = {c.name for c in Message.__table__.columns}
        expected = {"id", "conversation_id", "role", "content", "metadata", "created_at"}
        assert expected.issubset(cols)

    def test_id_column(self):
        col = Message.__table__.columns["id"]
        assert col.primary_key is True
        assert isinstance(col.type, PG_UUID)
        assert col.type.as_uuid is True

    def test_conversation_id_column(self):
        col = Message.__table__.columns["conversation_id"]
        assert col.nullable is False
        fks = list(col.foreign_keys)
        assert len(fks) == 1
        assert fks[0].target_fullname == "conversations.id"
        assert fks[0].ondelete == "CASCADE"

    def test_role_column(self):
        col = Message.__table__.columns["role"]
        assert col.nullable is False
        # Should be Enum type
        from sqlalchemy import Enum

        assert isinstance(col.type, Enum)

    def test_content_column(self):
        col = Message.__table__.columns["content"]
        from sqlalchemy import Text

        assert isinstance(col.type, Text)
        assert col.nullable is False

    def test_extra_data_column(self):
        # Column name is "metadata" in DB, attribute is "extra_data"
        col = Message.__table__.columns["metadata"]
        assert col.nullable is True

    def test_created_at_column(self):
        col = Message.__table__.columns["created_at"]
        assert col.nullable is False
        assert col.default is not None

    def test_relationships(self):
        rels = {r.key for r in Message.__mapper__.relationships}
        assert "conversation" in rels

    def test_conversation_relationship(self):
        rel = Message.__mapper__.relationships["conversation"]
        assert rel.target.name == "conversations"
        assert rel.back_populates == "messages"
        assert rel.lazy == "selectin"

    def test_composite_index(self):
        idx_names = {idx.name for idx in Message.__table__.indexes}
        assert "ix_messages_conversation_created" in idx_names


class TestMessageRoleEnum:
    """Test MessageRole enum values."""

    def test_enum_values(self):
        assert MessageRole.user == "user"
        assert MessageRole.assistant == "assistant"
        assert MessageRole.system == "system"

    def test_enum_members(self):
        members = list(MessageRole)
        assert len(members) == 3
        assert MessageRole.user in members
        assert MessageRole.assistant in members
        assert MessageRole.system in members


class TestDocumentModel:
    """Test Document model definition."""

    def test_tablename(self):
        assert Document.__tablename__ == "documents"

    def test_columns_exist(self):
        cols = {c.name for c in Document.__table__.columns}
        expected = {
            "id",
            "user_id",
            "filename",
            "type",
            "size",
            "mime_type",
            "status",
            "storage_key",
            "storage_provider",
            "error",
            "created_at",
            "updated_at",
        }
        assert expected.issubset(cols)

    def test_id_column(self):
        col = Document.__table__.columns["id"]
        assert col.primary_key is True
        assert isinstance(col.type, PG_UUID)
        assert col.type.as_uuid is True

    def test_user_id_column(self):
        col = Document.__table__.columns["user_id"]
        assert col.nullable is False
        fks = list(col.foreign_keys)
        assert len(fks) == 1
        assert fks[0].target_fullname == "users.id"
        assert fks[0].ondelete == "CASCADE"

    def test_filename_column(self):
        col = Document.__table__.columns["filename"]
        assert col.type.length == 255
        assert col.nullable is False

    def test_type_column(self):
        col = Document.__table__.columns["type"]
        from sqlalchemy import Enum

        assert isinstance(col.type, Enum)
        assert col.nullable is False

    def test_size_column(self):
        col = Document.__table__.columns["size"]
        from sqlalchemy import Integer

        assert isinstance(col.type, Integer)
        assert col.nullable is False

    def test_mime_type_column(self):
        col = Document.__table__.columns["mime_type"]
        assert col.type.length == 100
        assert col.nullable is False

    def test_status_column(self):
        col = Document.__table__.columns["status"]
        from sqlalchemy import Enum

        assert isinstance(col.type, Enum)
        assert col.nullable is False
        assert col.default is not None
        assert col.default.arg == DocumentStatus.uploading

    def test_storage_key_column(self):
        col = Document.__table__.columns["storage_key"]
        assert col.type.length == 512
        assert col.nullable is False
        # uniqueness enforced by explicit UniqueConstraint in __table_args__, not column-level unique=True
        assert col.unique is None

    def test_storage_provider_column(self):
        col = Document.__table__.columns["storage_provider"]
        assert col.type.length == 50
        assert col.nullable is False
        assert col.default is not None
        assert col.default.arg == "r2"

    def test_error_column(self):
        col = Document.__table__.columns["error"]
        from sqlalchemy import Text

        assert isinstance(col.type, Text)
        assert col.nullable is True

    def test_timestamps(self):
        for col_name in ("created_at", "updated_at"):
            col = Document.__table__.columns[col_name]
            assert col.nullable is False
            assert col.default is not None

    def test_updated_at_onupdate(self):
        col = Document.__table__.columns["updated_at"]
        assert col.onupdate is not None

    def test_relationships(self):
        rels = {r.key for r in Document.__mapper__.relationships}
        assert "user" in rels
        assert "chunks" in rels

    def test_user_relationship(self):
        rel = Document.__mapper__.relationships["user"]
        assert rel.target.name == "users"
        assert rel.back_populates == "documents"
        assert rel.lazy == "selectin"

    def test_chunks_relationship(self):
        rel = Document.__mapper__.relationships["chunks"]
        assert rel.target.name == "document_chunks"
        assert rel.back_populates == "document"
        assert "delete-orphan" in rel.cascade
        assert rel.lazy == "selectin"
        assert rel.order_by is not None

    def test_composite_indexes(self):
        idx_names = {idx.name for idx in Document.__table__.indexes}
        assert "ix_documents_user_status" in idx_names
        assert "ix_documents_user_created" in idx_names

    def test_storage_key_unique_constraint(self):
        # storage_key has explicit UniqueConstraint in __table_args__ (not column-level unique=True)
        storage_key_col = Document.__table__.columns["storage_key"]
        # Column itself has unique=None (uniqueness from explicit UniqueConstraint, not column-level)
        assert storage_key_col.unique is None
        assert storage_key_col.index is None

        # Verify exactly one explicit UniqueConstraint exists on storage_key
        explicit_uq = [
            c
            for c in Document.__table__.constraints
            if c.__class__.__name__ == "UniqueConstraint"
            and "storage_key" in [col.name for col in c.columns]
        ]
        assert len(explicit_uq) == 1
        assert explicit_uq[0].name == "uq_documents_storage_key"


class TestDocumentChunkModel:
    """Test DocumentChunk model definition."""

    def test_tablename(self):
        assert DocumentChunk.__tablename__ == "document_chunks"

    def test_columns_exist(self):
        cols = {c.name for c in DocumentChunk.__table__.columns}
        expected = {"id", "document_id", "chunk_index", "content", "created_at"}
        assert expected.issubset(cols)

    def test_id_column(self):
        col = DocumentChunk.__table__.columns["id"]
        assert col.primary_key is True
        assert isinstance(col.type, PG_UUID)
        assert col.type.as_uuid is True

    def test_document_id_column(self):
        col = DocumentChunk.__table__.columns["document_id"]
        assert col.nullable is False
        fks = list(col.foreign_keys)
        assert len(fks) == 1
        assert fks[0].target_fullname == "documents.id"
        assert fks[0].ondelete == "CASCADE"

    def test_chunk_index_column(self):
        col = DocumentChunk.__table__.columns["chunk_index"]
        from sqlalchemy import Integer

        assert isinstance(col.type, Integer)
        assert col.nullable is False

    def test_content_column(self):
        col = DocumentChunk.__table__.columns["content"]
        from sqlalchemy import Text

        assert isinstance(col.type, Text)
        assert col.nullable is False

    def test_created_at_column(self):
        col = DocumentChunk.__table__.columns["created_at"]
        assert col.nullable is False
        assert col.default is not None

    def test_no_embedding_column(self):
        # Embedding column deferred - should not exist
        cols = {c.name for c in DocumentChunk.__table__.columns}
        assert "embedding" not in cols

    def test_relationships(self):
        rels = {r.key for r in DocumentChunk.__mapper__.relationships}
        assert "document" in rels

    def test_document_relationship(self):
        rel = DocumentChunk.__mapper__.relationships["document"]
        assert rel.target.name == "documents"
        assert rel.back_populates == "chunks"
        assert rel.lazy == "selectin"

    def test_unique_constraint_and_no_duplicate_index(self):
        # UniqueConstraint on (document_id, chunk_index) creates the needed index
        # document_id also has column-level index=True -> ix_document_chunks_document_id
        # No additional explicit Index should exist for (document_id, chunk_index) duplicate
        idx_names = {idx.name for idx in DocumentChunk.__table__.indexes}
        assert idx_names == {"ix_document_chunks_document_id"}

        # Verify the unique constraint provides the index
        uq_constraints = [
            c
            for c in DocumentChunk.__table__.constraints
            if c.__class__.__name__ == "UniqueConstraint"
            and "document_id" in [col.name for col in c.columns]
            and "chunk_index" in [col.name for col in c.columns]
        ]
        assert len(uq_constraints) == 1
        assert uq_constraints[0].name == "uq_document_chunks_doc_index"


class TestDocumentTypeEnum:
    """Test DocumentType enum values."""

    def test_enum_values(self):
        assert DocumentType.pdf == "pdf"
        assert DocumentType.docx == "docx"
        assert DocumentType.txt == "txt"

    def test_enum_members(self):
        members = list(DocumentType)
        assert len(members) == 3


class TestDocumentStatusEnum:
    """Test DocumentStatus enum values."""

    def test_enum_values(self):
        assert DocumentStatus.uploading == "uploading"
        assert DocumentStatus.processing == "processing"
        assert DocumentStatus.ready == "ready"
        assert DocumentStatus.error == "error"

    def test_enum_members(self):
        members = list(DocumentStatus)
        assert len(members) == 4


class TestModelRelationshipsConsistency:
    """Test bidirectional relationship consistency."""

    def test_user_conversations_bidirectional(self):
        user_rel = User.__mapper__.relationships["conversations"]
        conv_rel = Conversation.__mapper__.relationships["user"]
        assert user_rel.back_populates == "user"
        assert conv_rel.back_populates == "conversations"

    def test_user_documents_bidirectional(self):
        user_rel = User.__mapper__.relationships["documents"]
        doc_rel = Document.__mapper__.relationships["user"]
        assert user_rel.back_populates == "user"
        assert doc_rel.back_populates == "documents"

    def test_conversation_messages_bidirectional(self):
        conv_rel = Conversation.__mapper__.relationships["messages"]
        msg_rel = Message.__mapper__.relationships["conversation"]
        assert conv_rel.back_populates == "conversation"
        assert msg_rel.back_populates == "messages"

    def test_document_chunks_bidirectional(self):
        doc_rel = Document.__mapper__.relationships["chunks"]
        chunk_rel = DocumentChunk.__mapper__.relationships["document"]
        assert doc_rel.back_populates == "document"
        assert chunk_rel.back_populates == "chunks"


class TestCascadeBehavior:
    """Test cascade delete configuration."""

    def test_user_conversations_cascade(self):
        rel = User.__mapper__.relationships["conversations"]
        assert "delete-orphan" in rel.cascade
        assert "delete" in rel.cascade or "all" in rel.cascade

    def test_user_documents_cascade(self):
        rel = User.__mapper__.relationships["documents"]
        assert "delete-orphan" in rel.cascade

    def test_conversation_messages_cascade(self):
        rel = Conversation.__mapper__.relationships["messages"]
        assert "delete-orphan" in rel.cascade

    def test_document_chunks_cascade(self):
        rel = Document.__mapper__.relationships["chunks"]
        assert "delete-orphan" in rel.cascade


class TestUUIDTypeAnnotations:
    """Test that UUID columns use correct type annotations."""

    def test_user_id_type(self):
        col = User.__table__.columns["id"]
        assert isinstance(col.type, PG_UUID)
        assert col.type.as_uuid is True

    def test_conversation_id_type(self):
        col = Conversation.__table__.columns["id"]
        assert isinstance(col.type, PG_UUID)
        assert col.type.as_uuid is True

    def test_conversation_user_id_type(self):
        col = Conversation.__table__.columns["user_id"]
        assert isinstance(col.type, PG_UUID)
        assert col.type.as_uuid is True

    def test_message_id_type(self):
        col = Message.__table__.columns["id"]
        assert isinstance(col.type, PG_UUID)
        assert col.type.as_uuid is True

    def test_message_conversation_id_type(self):
        col = Message.__table__.columns["conversation_id"]
        assert isinstance(col.type, PG_UUID)
        assert col.type.as_uuid is True

    def test_document_id_type(self):
        col = Document.__table__.columns["id"]
        assert isinstance(col.type, PG_UUID)
        assert col.type.as_uuid is True

    def test_document_user_id_type(self):
        col = Document.__table__.columns["user_id"]
        assert isinstance(col.type, PG_UUID)
        assert col.type.as_uuid is True

    def test_document_chunk_id_type(self):
        col = DocumentChunk.__table__.columns["id"]
        assert isinstance(col.type, PG_UUID)
        assert col.type.as_uuid is True

    def test_document_chunk_document_id_type(self):
        col = DocumentChunk.__table__.columns["document_id"]
        assert isinstance(col.type, PG_UUID)
        assert col.type.as_uuid is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
