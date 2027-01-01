"""
Document Q&A and productivity tools router.
"""

import json
import logging
import os
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models.document import Document, DocumentStatus, DocumentType
from ..models.user import User
from ..routers.auth import get_current_user, validate_auth_origin
from ..schemas.chat import AssistantMode, ChatMessageCreate
from ..schemas.chat import ChatRole as ChatRoleSchema
from ..services.document_processing import Chunk, chunk_text, extract_text, retrieve_chunks
from ..services.document_upload import DocumentUploadValidator
from ..services.llm_client import LLMClient
from ..services.r2_storage import R2StorageClient

router = APIRouter(prefix="/documents", tags=["documents"])
logger = logging.getLogger(__name__)


def _ownership_filter(stmt, user_id):
    return stmt.where(Document.user_id == user_id)


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_document(
    current_user: Annotated[User, Depends(get_current_user)],
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    _origin: str = Depends(validate_auth_origin),
):
    content = await file.read()
    filename = file.filename or "unknown"
    size = len(content)
    validator = DocumentUploadValidator()
    result = validator.validate_upload(filename, size, content)
    if not result.valid:
        raise HTTPException(status_code=400, detail=[e.to_dict() for e in result.errors])

    ext = os.path.splitext(filename)[1].lower()
    doc_type_map = {".pdf": DocumentType.pdf, ".docx": DocumentType.docx, ".txt": DocumentType.txt}
    doc_type = doc_type_map.get(ext, DocumentType.txt)

    storage = R2StorageClient()
    upload_result = storage.upload(
        content, result.suggested_filename or filename, str(current_user.id)
    )
    if upload_result.error or not upload_result.storage_key:
        raise HTTPException(status_code=500, detail="Storage upload failed")

    doc = Document(
        user_id=current_user.id,
        filename=result.suggested_filename or filename,
        type=doc_type,
        size=size,
        mime_type=result.mime_type or "application/octet-stream",
        status=DocumentStatus.ready,
        storage_key=upload_result.storage_key,
        storage_provider=upload_result.storage_provider,
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)
    return {
        "id": str(doc.id),
        "filename": doc.filename,
        "type": doc.type.value,
        "size": doc.size,
        "status": doc.status.value,
        "storage_key": doc.storage_key,
        "storage_provider": doc.storage_provider,
    }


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
        return {"action_items": [], "action_items_raw": ""}

    raw = ""
    action_items: list[str] = []

    try:
        async with LLMClient() as llm:
            msgs = [
                ChatMessageCreate(
                    role=ChatRoleSchema.system,
                    content="You extract action items from text. Return ONLY a valid JSON array of strings, one action item per string. Do not include any other text, explanations, or formatting outside the JSON array. Each action item should be a clear, actionable task.",
                ),
                ChatMessageCreate(
                    role=ChatRoleSchema.user,
                    content=f"Text:\n\n{text[:6000]}",
                ),
            ]
            resp = await llm.chat(messages=msgs, mode=AssistantMode.general)
            raw = resp.choices[0].message.get("content", "") if resp.choices else "[]"
        try:
            items = json.loads(raw)
            if isinstance(items, list):
                action_items = [str(i) for i in items if i]
            else:
                action_items = []
        except json.JSONDecodeError:
            pass
    except Exception:
        pass
    return {"action_items": action_items, "action_items_raw": raw}


@router.post("/organize", status_code=status.HTTP_200_OK)
async def organize_tasks(
    current_user: Annotated[User, Depends(get_current_user)],
    body: dict,
    _origin: str = Depends(validate_auth_origin),
):
    items = body.get("items", [])
    if not isinstance(items, list) or not items:
        return {"organized": []}
    keywords = {
        "Urgent": ["urgent", "asap", "immediately", "critical", "emergency"],
        "Today": ["today", "tonight", "by today", "by tonight"],
        "This Week": ["week", "weekend", "monday", "tuesday", "wednesday", "thursday", "friday"],
        "Later": ["later", "next", "soon", "upcoming", "next week"],
    }
    categorized: dict[str, list[str]] = {
        cat: [] for cat in ["Urgent", "Today", "This Week", "Later", "Other"]
    }

    def categorize(item: str) -> str:
        item_lower = item.lower()
        for cat, words in keywords.items():
            if any(w in item_lower for w in words):
                return cat
        return "Other"

    for item in items:
        if isinstance(item, str) and item.strip():
            category = categorize(item)
            if category not in categorized:
                category = "Other"
            categorized[category].append(item.strip())
    result = []
    for cat in ["Urgent", "Today", "This Week", "Later", "Other"]:
        if categorized[cat]:
            result.extend(categorized[cat])
    return {"organized": result}
