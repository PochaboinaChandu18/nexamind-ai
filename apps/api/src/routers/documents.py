"""
Document Q&A and productivity tools router.
"""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models.document import Document
from ..models.user import User
from ..routers.auth import get_current_user, validate_auth_origin
from ..schemas.chat import AssistantMode, ChatMessageCreate
from ..schemas.chat import ChatRole as ChatRoleSchema
from ..services.document_processing import Chunk, chunk_text, extract_text, retrieve_chunks
from ..services.llm_client import LLMClient

router = APIRouter(prefix="/documents", tags=["documents"])
logger = logging.getLogger(__name__)


def _ownership_filter(stmt, user_id):
    return stmt.where(Document.user_id == user_id)


@router.post("/extract", status_code=status.HTTP_200_OK)
async def extract_document(
    current_user: Annotated[User, Depends(get_current_user)],
    body: dict,
    db: AsyncSession = Depends(get_db),
    _origin: str = Depends(validate_auth_origin),
):
    filename = body.get("filename", "")
    content_b64 = body.get("content_base64")
    import base64

    try:
        content = base64.b64decode(content_b64) if content_b64 else b""
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid base64 content") from None
    result = extract_text(filename, content)
    if result.error and not result.text:
        raise HTTPException(status_code=400, detail=result.error)
    chunks = chunk_text(result.text)
    return {
        "filename": filename,
        "char_count": len(result.text),
        "chunk_count": len(chunks),
        "chunks": [
            {"index": c.index, "content": c.content, "metadata": c.metadata} for c in chunks
        ],
    }


@router.post("/qa", status_code=status.HTTP_200_OK)
async def document_qa(
    current_user: Annotated[User, Depends(get_current_user)],
    body: dict,
    db: AsyncSession = Depends(get_db),
    _origin: str = Depends(validate_auth_origin),
):
    question = body.get("question", "").strip()
    chunks_data = body.get("chunks", [])
    chunks = [
        Chunk(index=c.get("index", i), content=c.get("content", ""))
        for i, c in enumerate(chunks_data)
    ]
    retrieved = retrieve_chunks(question, chunks, top_k=5)
    context = "\n\n".join(c.content for c in retrieved)
    if not context.strip():
        return {
            "answer": "The uploaded documents do not contain information to answer this question.",
            "references": [],
        }
    try:
        async with LLMClient() as llm:
            msgs = [
                ChatMessageCreate(
                    role=ChatRoleSchema.system,
                    content="Answer only from the provided document context. If not present, say so.",
                ),
                ChatMessageCreate(
                    role=ChatRoleSchema.user, content=f"Context:\n{context}\n\nQuestion: {question}"
                ),
            ]
            resp = await llm.chat(messages=msgs, mode=AssistantMode.document)
            answer = resp.choices[0].message.get("content", "") if resp.choices else ""
    except Exception as e:
        logger.error("LLM error in document Q&A: %s", e)
        answer = f"LLM service error: {e}"
    refs = [{"index": c.index, "snippet": c.content[:200]} for c in retrieved]
    return {"answer": answer, "references": refs}


@router.post("/summarize", status_code=status.HTTP_200_OK)
async def summarize(
    current_user: Annotated[User, Depends(get_current_user)],
    body: dict,
    _origin: str = Depends(validate_auth_origin),
):
    text = body.get("text", "")
    if not text.strip():
        return {"summary": "No content to summarize."}
    try:
        async with LLMClient() as llm:
            msgs = [
                ChatMessageCreate(
                    role=ChatRoleSchema.user,
                    content=f"Summarize the following concisely:\n\n{text[:6000]}",
                )
            ]
            resp = await llm.chat(messages=msgs, mode=AssistantMode.general)
            summary = resp.choices[0].message.get("content", "") if resp.choices else ""
    except Exception as e:
        summary = f"LLM service error: {e}"
    return {"summary": summary}


@router.post("/action-items", status_code=status.HTTP_200_OK)
async def action_items(
    current_user: Annotated[User, Depends(get_current_user)],
    body: dict,
    _origin: str = Depends(validate_auth_origin),
):
    text = body.get("text", "")
    if not text.strip():
        return {"action_items": []}
    try:
        async with LLMClient() as llm:
            msgs = [
                ChatMessageCreate(
                    role=ChatRoleSchema.user,
                    content=f"Extract action items as a JSON list of strings from:\n\n{text[:6000]}",
                )
            ]
            resp = await llm.chat(messages=msgs, mode=AssistantMode.general)
            raw = resp.choices[0].message.get("content", "") if resp.choices else "[]"
    except Exception as e:
        raw = f"LLM service error: {e}"
    return {"action_items_raw": raw}


@router.post("/organize", status_code=status.HTTP_200_OK)
async def organize_tasks(
    current_user: Annotated[User, Depends(get_current_user)],
    body: dict,
    _origin: str = Depends(validate_auth_origin),
):
    items = body.get("items", [])
    return {"organized": sorted(items) if isinstance(items, list) else items}
