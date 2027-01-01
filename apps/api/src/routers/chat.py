"""
Chat router for AI conversation endpoints.
Supports conversation management, message persistence, chat search,
citations, and document uploads.
"""

import logging
import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models.conversation import Conversation, Message, MessageRole
from ..models.user import User
from ..routers.auth import get_current_user, validate_auth_origin
from ..schemas.chat import (
    AssistantMode,
    ChatMessageCreate,
    ChatMessageResponse,
    ChatRequest,
    ChatResponse,
    ChatUsage,
    ConversationCreate,
    ConversationListResponse,
    ConversationResponse,
    MessageListResponse,
)
from ..schemas.chat import ChatRole as ChatRoleSchema
from ..schemas.citations import (
    CitationMetadata,
    CitationSource,
    CitationStatus,
    CitationSummary,
    create_citation_from_search_result,
)
from ..services.document_upload import DocumentUploadValidator
from ..services.llm_client import LLMClient
from ..services.web_search import NoResultsError, RateLimitError, WebSearchClient, WebSearchError

router = APIRouter(prefix="/chat", tags=["chat"])

logger = logging.getLogger(__name__)

# Initialize web search client (singleton)
_web_search_client: WebSearchClient | None = None


def get_web_search_client() -> WebSearchClient:
    """Get or create the web search client instance."""
    global _web_search_client
    if _web_search_client is None:
        _web_search_client = WebSearchClient()
    return _web_search_client


def _generate_conversation_title(messages: list[ChatMessageCreate]) -> str:
    """Generate a title for a new conversation from the first user message."""
    for msg in messages:
        if msg.role == MessageRole.user:
            content = msg.content.strip()
            if len(content) > 50:
                return content[:47] + "..."
            return content
    return "New Conversation"


@router.post(
    "/conversations", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED
)
async def create_conversation(
    current_user: Annotated[User, Depends(get_current_user)],
    body: ConversationCreate,
    db: AsyncSession = Depends(get_db),
    _origin: str = Depends(validate_auth_origin),
):
    """Create a new conversation for the authenticated user."""
    conversation = Conversation(
        user_id=current_user.id,
        title=body.title,
    )
    db.add(conversation)
    await db.commit()
    await db.refresh(conversation)

    # Perform web search if mode is research and no custom system prompt
    citation_metadata: list[CitationMetadata] = []
    if body.mode == AssistantMode.research and not body.system_prompt:
        try:
            search_client = get_web_search_client()
            # Search for the conversation title to provide research context
            query = body.title or "artificial intelligence research"
            results = search_client.search(query, max_results=3)
            for result in results:
                citation = create_citation_from_search_result(result, f"search_{result.url}")
                citation_metadata.append(citation)
        except (WebSearchError, NoResultsError):
            # Gracefully degrade - no search results doesn't prevent conversation creation
            logger.warning("Web search failed during conversation creation")

    return ConversationResponse(
        id=conversation.id,
        user_id=conversation.user_id,
        title=conversation.title,
        mode=body.mode,
        system_prompt=body.system_prompt,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        message_count=0,
        extra_data={
            "citations": [c.to_dict() for c in citation_metadata] if citation_metadata else None
        },
    )


@router.get("/conversations", response_model=ConversationListResponse)
async def list_conversations(
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
    limit: int = 50,
    offset: int = 0,
):
    """List conversations for the authenticated user."""
    result = await db.execute(
        select(Conversation)
        .where(Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc())
        .limit(limit)
        .offset(offset)
    )
    conversations = result.scalars().all()

    # Get message counts
    message_counts = {}
    for conv in conversations:
        result_count = await db.execute(
            select(func.count(Message.id)).where(Message.conversation_id == conv.id)
        )
        message_counts[conv.id] = result_count.scalar_one() or 0

    return ConversationListResponse(
        user_id=current_user.id,
        conversations=[
            ConversationResponse(
                id=c.id,
                user_id=c.user_id,
                title=c.title,
                mode=AssistantMode.general,  # Will be stored in extra_data if mode is non-default
                system_prompt=None,  # Will be stored in extra_data
                created_at=c.created_at,
                updated_at=c.updated_at,
                message_count=message_counts.get(c.id, 0),
            )
            for c in conversations
        ],
        total_count=len(conversations),
    )


@router.get("/conversations/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(
    conversation_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
    _origin: str = Depends(validate_auth_origin),
):
    """Get a specific conversation by ID."""
    result = await db.execute(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
    )
    conversation = result.scalar_one_or_none()

    if not conversation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    result_count = await db.execute(
        select(func.count(Message.id)).where(Message.conversation_id == conversation_id)
    )
    message_count = result_count.scalar_one() or 0

    # Build citation summary from conversation extra_data
    citation_summary = CitationSummary()
    extra_data = conversation.extra_data or {}
    citations_list = extra_data.get("citations", [])
    for citation_dict in citations_list:
        # Reconstruct CitationMetadata from dict
        # We'll just count them for the summary
        citation_summary.total_citations += 1
        if citation_dict.get("status") == "verified":
            citation_summary.verified_citations += 1
        citation_summary.add_source_type(citation_dict.get("source", "unknown"))

    return ConversationResponse(
        id=conversation.id,
        user_id=conversation.user_id,
        title=conversation.title,
        mode=AssistantMode.general,
        system_prompt=None,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        message_count=message_count,
        extra_data={
            **extra_data,
            "citation_summary": citation_summary.to_dict()
            if citation_summary.total_citations > 0
            else None,
        },
    )


@router.get("/conversations/{conversation_id}/messages", response_model=MessageListResponse)
async def get_messages(
    conversation_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
    limit: int = 100,
    before: datetime | None = None,
    _origin: str = Depends(validate_auth_origin),
):
    """Get messages for a specific conversation."""
    # Verify ownership
    result = await db.execute(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
    )
    conversation = result.scalar_one_or_none()

    if not conversation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    query = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc())
    )
    if before:
        query = query.where(Message.created_at < before)

    result = await db.execute(query.limit(limit + 1))
    messages = result.scalars().all()

    # Reverse to get chronological order
    messages = list(reversed(messages))

    # Build citation-aware message responses
    citation_extra_data = conversation.extra_data or {}
    citations_list = citation_extra_data.get("citations", [])
    citation_metadata_map: dict[str, CitationMetadata] = {}
    for citation_dict in citations_list:
        # Reconstruct CitationMetadata from dict (basic fields)
        citation = CitationMetadata(
            source=CitationSource(citation_dict.get("source", "web_search")),
            source_id=citation_dict.get("source_id", ""),
            title=citation_dict.get("title", ""),
            url=citation_dict.get("url"),
            snippet=citation_dict.get("snippet"),
            status=CitationStatus(citation_dict.get("status", "unverified")),
            relevance_score=citation_dict.get("relevance_score"),
            metadata=citation_dict.get("metadata", {}),
        )
        citation_metadata_map[citation.source_id] = citation

    formatted_messages = []
    for m in messages[:limit]:
        assert isinstance(m, Message)
        # Get citations for this message from extra_data
        msg_extra = m.extra_data or {}
        msg_citations = msg_extra.get("citations", [])
        resolved_citations = []
        for citation_ref in msg_citations:
            cid = citation_ref.get("source_id", "")
            if cid in citation_metadata_map:
                resolved_citations.append(citation_metadata_map[cid])

        formatted_messages.append(
            ChatMessageResponse(
                id=m.id,
                conversation_id=m.conversation_id,
                role=ChatRoleSchema(m.role.value),
                content=m.content,
                extra_data={
                    **msg_extra,
                    "citations": [c.to_dict() for c in resolved_citations]
                    if resolved_citations
                    else None,
                },
                created_at=m.created_at,
            )
        )

    return MessageListResponse(
        conversation_id=conversation_id,
        messages=formatted_messages,
        total_count=len(messages),
        has_more=len(messages) > limit,
    )


@router.post("/", response_model=ChatResponse)
async def chat(
    current_user: Annotated[User, Depends(get_current_user)],
    body: ChatRequest,
    db: AsyncSession = Depends(get_db),
    _origin: str = Depends(validate_auth_origin),
):
    """
    Send a message to the AI assistant and get a response.
    Creates a new conversation or continues an existing one.
    Supports multiple modes: general, research (with web search), study, coding, document.
    """
    logger.info(f"Chat request from user {current_user.id}, mode={body.mode}")

    # Determine conversation
    conversation_id = body.conversation_id
    title = body.title
    mode = body.mode
    conversation = None

    # Get or create conversation
    if not conversation_id:
        # Create new conversation
        if not title:
            title = _generate_conversation_title(body.messages)
        now = datetime.now(UTC)
        conversation = Conversation(
            id=uuid.uuid4(),
            user_id=current_user.id,
            title=title,
            created_at=now,
            updated_at=now,
        )
        db.add(conversation)
        await db.flush()
        conversation_id = conversation.id
    else:
        # Verify ownership
        result = await db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id,
                Conversation.user_id == current_user.id,
            )
        )
        conversation = result.scalar_one_or_none()
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found"
            )

    # Build message list: existing + new
    formatted_messages = list(body.messages)
    if conversation_id:
        existing_messages_result = await db.execute(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.asc())
        )
        existing_messages = existing_messages_result.scalars().all()
        for existing_msg in existing_messages:
            formatted_messages.insert(
                0,
                ChatMessageCreate(
                    role=ChatRoleSchema(existing_msg.role.value),
                    content=existing_msg.content,
                    extra_data=existing_msg.extra_data,
                ),
            )

    # Get response from LLM
    try:
        async with LLMClient() as llm:
            response = await llm.chat(
                messages=formatted_messages,
                mode=mode,
                system_prompt=body.system_prompt,
            )

            # Extract assistant response
            if response.choices:
                assistant_content = response.choices[0].message.get("content", "")
                usage_data = response.usage or {}
            else:
                assistant_content = ""
                usage_data = {}

    except Exception as e:
        logger.error(f"LLM API error: {e}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=f"LLM service error: {str(e)}"
        ) from None

    # Perform web search for research mode (without custom system prompt)
    citation_metadata: list[CitationMetadata] = []
    if mode == AssistantMode.research and not body.system_prompt:
        try:
            search_client = get_web_search_client()
            # Search using the first user message as query
            first_user_msg = next(
                (msg for msg in formatted_messages if msg.role == ChatRoleSchema.user), None
            )
            if first_user_msg:
                query = first_user_msg.content
                search_results = search_client.search(query, max_results=3)
                for sr in search_results:
                    citation = create_citation_from_search_result(sr, f"search_{sr.url}")
                    citation_metadata.append(citation)
        except (WebSearchError, NoResultsError):
            logger.warning("Web search failed during chat request")

    # Handle document upload mode - validate and process uploaded files
    if mode == AssistantMode.document and body.uploaded_files:
        validator = DocumentUploadValidator()
        validated_files: list[dict] = []
        for upload in body.uploaded_files:
            import base64

            upload_content = None
            if upload.content is not None:
                try:
                    upload_content = base64.b64decode(upload.content, validate=True)
                except Exception:
                    upload_content = None
            validation_result = validator.validate_upload(
                filename=upload.filename,
                file_size=upload.file_size,
                content=upload_content,
            )
            if validation_result.valid:
                validated_files.append(
                    {
                        "filename": validation_result.suggested_filename,
                        "file_size": validation_result.file_size,
                        "mime_type": validation_result.mime_type,
                        "content_hash": validation_result.file_hash,
                        "content_preview": validation_result.content_preview,
                        "extracted_text": validation_result.extracted_text,
                    }
                )
            else:
                # Include validation errors in response
                logger.warning(f"Document upload validation failed: {validation_result.errors}")

        # Add document references to extra_data for LLM context
        if validated_files:
            doc_references = []
            for f in validated_files:
                doc_ref = f"document:{f['filename']}:{f['content_hash'][:8]}"
                doc_references.append(doc_ref)
            # Append document context to the last user message
            for msg in formatted_messages:
                if msg.role == ChatRoleSchema.user and msg.content:
                    msg.content = (
                        f"{msg.content}\n\n[Document attachments: {', '.join(doc_references)}]"
                    )
                    break

    # Save user messages
    now = datetime.now(UTC)
    for msg in body.messages:
        db_msg = Message(
            id=uuid.uuid4(),
            conversation_id=conversation_id,
            role=MessageRole(msg.role.value) if isinstance(msg.role, str) else msg.role,
            content=msg.content,
            extra_data=msg.extra_data,
            created_at=now,
        )
        db.add(db_msg)

    # Save assistant message
    assistant_msg = Message(
        id=uuid.uuid4(),
        conversation_id=conversation_id,
        role=MessageRole.assistant,
        content=assistant_content,
        extra_data={"usage": usage_data} if usage_data else None,
        created_at=now,
    )
    db.add(assistant_msg)

    # Update conversation timestamp
    conversation.updated_at = datetime.now()
    await db.commit()

    # Build citation metadata for response
    all_citations = citation_metadata.copy()
    # Also include any existing conversation citations
    extra_data = conversation.extra_data or {}
    existing_citations = extra_data.get("citations", [])
    for cit_dict in existing_citations:
        # Simple merge - add citations not already present
        if cit_dict.get("source_id") not in {c.source_id for c in all_citations}:
            # Reconstruct and add
            all_citations.append(
                CitationMetadata(
                    source=CitationSource(cit_dict.get("source", "web_search")),
                    source_id=cit_dict.get("source_id", ""),
                    title=cit_dict.get("title", ""),
                    url=cit_dict.get("url"),
                    snippet=cit_dict.get("snippet"),
                    status=CitationStatus(cit_dict.get("status", "unverified")),
                    relevance_score=cit_dict.get("relevance_score"),
                    metadata=cit_dict.get("metadata", {}),
                )
            )

    # Build response with citations
    usage = ChatUsage(
        prompt_tokens=usage_data.get("prompt_tokens", 0),
        completion_tokens=usage_data.get("completion_tokens", 0),
        total_tokens=usage_data.get("total_tokens", 0),
    )

    # Convert assistant message to ChatMessageWithCitations for citation attachment
    assistant_msg_response = ChatMessageResponse(
        id=assistant_msg.id,
        conversation_id=assistant_msg.conversation_id,
        role=ChatRoleSchema(assistant_msg.role.value),
        content=assistant_msg.content,
        extra_data={
            **(assistant_msg.extra_data or {}),
            "citations": [c.to_dict() for c in citation_metadata] if citation_metadata else None,
        },
        created_at=assistant_msg.created_at,
    )

    return ChatResponse(
        id=assistant_msg.id,
        conversation_id=conversation_id,
        message=assistant_msg_response,
        created_at=assistant_msg.created_at,
        usage=usage,
    )


@router.get("/search")
async def web_search(
    current_user: Annotated[User, Depends(get_current_user)],
    q: str,
    _origin: str = Depends(validate_auth_origin),
):
    """Perform a web search and return results."""
    if not q or not q.strip():
        raise HTTPException(status_code=400, detail="Search query must not be empty")
    try:
        search_client = get_web_search_client()
        results = search_client.search(q.strip(), max_results=5)
        return {
            "results": [{"title": r.title, "url": r.url, "snippet": r.content} for r in results],
            "message": None,
        }
    except NoResultsError as e:
        return {"results": [], "message": str(e)}
    except WebSearchError as e:
        # Gracefully handle web search errors instead of returning 502
        # This prevents frontend errors when DuckDuckGo API is unavailable
        logger.warning(f"Web search failed for query '{q[:50]}': {e}")
        return {"results": [], "message": "Search temporarily unavailable. Please try again later."}
    except RateLimitError as e:
        logger.warning(f"Web search rate limited for query '{q[:50]}': {e}")
        return {"results": [], "message": "Search temporarily unavailable. Please try again later."}


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    """Delete a conversation (and its messages via cascade)."""
    result = await db.execute(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
    )
    conversation = result.scalar_one_or_none()

    if not conversation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    await db.delete(conversation)
    await db.commit()

    return Response(status_code=status.HTTP_204_NO_CONTENT)
