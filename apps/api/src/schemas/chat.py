"""
Chat schemas for AI conversation requests and responses.
Supports multiple assistant modes (General, Research, Study, Coding, Document).
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class AssistantMode(enum.StrEnum):
    """Assistant modes for different conversation contexts."""

    general = "general"
    research = "research"
    study = "study"
    coding = "coding"
    document = "document"


class ChatRole(enum.StrEnum):
    """Message role in a conversation."""

    user = "user"
    assistant = "assistant"
    system = "system"


class ChatMessageBase(BaseModel):
    """Base schema for chat messages."""

    role: ChatRole = Field(..., description="Message role (user, assistant, system)")
    content: str = Field(..., min_length=1, max_length=100000, description="Message content")
    extra_data: dict | None = Field(None, description="Optional metadata")

    @field_validator("content")
    @classmethod
    def validate_content(cls, v: str) -> str:
        """Strip leading/trailing whitespace from content."""
        return v.strip()


class ChatMessageCreate(ChatMessageBase):
    """Schema for creating a new chat message."""

    pass


class ChatMessageResponse(BaseModel):
    """Schema for returning a chat message."""

    id: uuid.UUID
    conversation_id: uuid.UUID
    role: ChatRole
    content: str
    extra_data: dict | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationBase(BaseModel):
    """Base schema for conversations."""

    title: str = Field(..., min_length=1, max_length=200, description="Conversation title")
    mode: AssistantMode | None = Field(
        default=AssistantMode.general, description="Assistant mode for the conversation"
    )
    system_prompt: str | None = Field(
        None, max_length=10000, description="Optional system prompt override"
    )


class ConversationCreate(ConversationBase):
    """Schema for creating a new conversation."""


class ConversationResponse(ConversationBase):
    """Schema for returning a conversation."""

    id: uuid.UUID
    user_id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    message_count: int = Field(0, description="Number of messages in conversation")
    extra_data: dict | None = Field(None, description="Optional metadata including citations")

    model_config = {"from_attributes": True}


class UploadedFile(BaseModel):
    """Schema for an uploaded file in a chat request."""

    filename: str = Field(..., min_length=1, max_length=255)
    file_size: int = Field(..., gt=0, le=10_000_000)
    content: str | None = Field(None, description="Base64 encoded file content")


class ChatRequest(BaseModel):
    """Schema for a chat completion request."""

    conversation_id: uuid.UUID | None = Field(
        None, description="Existing conversation ID to continue"
    )
    title: str | None = Field(None, min_length=1, max_length=200)
    mode: AssistantMode = Field(default=AssistantMode.general)
    system_prompt: str | None = Field(None, max_length=10000)
    messages: list[ChatMessageCreate] = Field(
        ..., min_length=1, max_length=100, description="List of messages in request"
    )
    uploaded_files: list[UploadedFile] = Field(
        default_factory=list, description="List of uploaded files for document processing"
    )

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str | None) -> str | None:
        """Auto-generate title if not provided."""
        return v


class ChatUsage(BaseModel):
    """Token usage information from the LLM provider."""

    prompt_tokens: int = Field(0, description="Tokens in input")
    completion_tokens: int = Field(0, description="Tokens in output")
    total_tokens: int = Field(0, description="Total tokens used")


class ChatResponse(BaseModel):
    """Schema for a chat completion response."""

    id: uuid.UUID
    conversation_id: uuid.UUID
    message: ChatMessageResponse
    created_at: datetime
    usage: ChatUsage | None = None

    model_config = {"from_attributes": True}


class MessageListResponse(BaseModel):
    """Schema for listing messages in a conversation."""

    conversation_id: uuid.UUID
    messages: list[ChatMessageResponse]
    total_count: int
    has_more: bool = False


class ConversationListResponse(BaseModel):
    """Schema for listing user conversations."""

    user_id: uuid.UUID
    conversations: list[ConversationResponse]
    total_count: int
