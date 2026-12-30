"""
LLM Service Client for Groq/FreeLLM API integration.
Provides async interface for chat completions with conversation context.
"""

import json
import logging
import uuid
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Any

import httpx
from pydantic import BaseModel

from ..config import settings
from ..schemas.chat import AssistantMode, ChatMessageCreate

logger = logging.getLogger(__name__)


class ChatCompletionChoice(BaseModel):
    """Represents a chat completion choice."""

    index: int = 0
    message: dict
    finish_reason: str = "stop"


class ChatCompletionResponse(BaseModel):
    """Response from the chat completions endpoint."""

    id: str
    object: str = "chat.completion"
    created: int
    model: str
    choices: list[ChatCompletionChoice]
    usage: dict = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}


class ChatUsage(BaseModel):
    """Token usage from LLM provider."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class ChatChunk(BaseModel):
    """Represents a streaming chat chunk."""

    id: str
    object: str = "chat.completion.chunk"
    created: int
    model: str
    choices: list[dict]


class LLMClient:
    """
    Async HTTP client for LLM API providers (Groq, OpenAI-compatible).
    Supports streaming and non-streaming chat completions.
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        timeout: float = 60.0,
        max_retries: int = 3,
    ):
        if api_key is None:
            api_key = settings.GROQ_API_KEY
        if model is None:
            model = settings.GROQ_MODEL
        if base_url is None:
            base_url = settings.GROQ_BASE_URL

        if not api_key:
            raise ValueError("LLM API key is required (GROQ_API_KEY)")

        self.api_key: str = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=httpx.Timeout(timeout),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            transport=httpx.AsyncHTTPTransport(retries=max_retries),
        )

    @property
    def headers(self) -> dict:
        """Get default headers for API requests."""
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _build_system_prompt(self, mode: AssistantMode) -> str:
        """Build system prompt based on assistant mode."""
        prompts = {
            AssistantMode.general: "You are a helpful AI assistant. Provide clear, concise, and accurate responses.",
            AssistantMode.research: "You are a research-focused AI assistant. Provide detailed, well-researched answers with citations and sources where possible.",
            AssistantMode.study: "You are a study assistant. Help with note-taking, summarizing, explaining concepts, and creating study aids.",
            AssistantMode.coding: "You are a coding assistant. Help with code generation, explanation, debugging, and best practices. Always provide code examples.",
            AssistantMode.document: "You are a document-focused assistant. Analyze documents, extract key information, and help with document-related tasks.",
        }
        return prompts.get(mode, prompts[AssistantMode.general])

    def _format_messages(
        self,
        messages: list[ChatMessageCreate],
        system_prompt: str | None = None,
        mode: AssistantMode = AssistantMode.general,
    ) -> list[dict[str, Any]]:
        """Format messages for the LLM API."""
        formatted: list[dict[str, Any]] = []

        # Add system message if provided or build from mode
        if system_prompt:
            formatted.append(
                {
                    "role": "system",
                    "content": system_prompt,
                }
            )
        elif mode != AssistantMode.general:
            formatted.append(
                {
                    "role": "system",
                    "content": self._build_system_prompt(mode),
                }
            )

        # Add conversation messages
        for msg in messages:
            content = msg.content
            entry: dict[str, Any] = {"role": msg.role.value, "content": content}
            if msg.extra_data is not None:
                entry["metadata"] = msg.extra_data
            formatted.append(entry)

        return formatted

    async def chat(
        self,
        messages: list[ChatMessageCreate],
        mode: AssistantMode = AssistantMode.general,
        system_prompt: str | None = None,
        stream: bool = False,
    ) -> ChatCompletionResponse:
        """
        Create a chat completion.

        Args:
            messages: List of conversation messages
            mode: Assistant mode for the conversation
            system_prompt: Optional override system prompt
            stream: Whether to stream the response (not fully implemented)

        Returns:
            ChatCompletionResponse with the model's response
        """
        formatted_messages = self._format_messages(messages, system_prompt=system_prompt, mode=mode)

        payload = {
            "model": self.model,
            "messages": formatted_messages,
            "temperature": 0.7,
            "max_tokens": 4096,
            "top_p": 1.0,
            "stream": False,
        }

        response = await self._client.post(
            "/chat/completions",
            content=json.dumps(payload),
        )
        response.raise_for_status()
        data = response.json()

        raw_choices = data.get("choices", [])
        choices: list[ChatCompletionChoice] = []
        if isinstance(raw_choices, list):
            choices = [ChatCompletionChoice(**c) if isinstance(c, dict) else c for c in raw_choices]
        raw_usage = data.get("usage", {})
        usage_dict: dict[str, Any] = raw_usage if isinstance(raw_usage, dict) else {}

        return ChatCompletionResponse(
            id=data.get("id", f"chatcmpl-{uuid.uuid4()}"),
            created=data.get("created", int(datetime.now().timestamp())),
            model=data.get("model", self.model),
            choices=choices,
            usage=usage_dict,
        )

    async def stream_chat(
        self,
        messages: list[ChatMessageCreate],
        mode: AssistantMode = AssistantMode.general,
        system_prompt: str | None = None,
    ) -> AsyncIterator[str]:
        """
        Stream a chat completion, yielding token chunks.

        Args:
            messages: List of conversation messages
            mode: Assistant mode for the conversation
            system_prompt: Optional override system prompt

        Yields:
            String chunks of the response content
        """
        formatted_messages = self._format_messages(messages, system_prompt=system_prompt, mode=mode)

        payload = {
            "model": self.model,
            "messages": formatted_messages,
            "temperature": 0.7,
            "max_tokens": 4096,
            "top_p": 1.0,
            "stream": True,
            "stream_options": {"include_usage": True},
        }

        async with self._client.stream(
            "POST",
            "/chat/completions",
            content=json.dumps(payload),
        ) as response:
            response.raise_for_status()
            async for chunk in response.aiter_text():
                if chunk:
                    # Parse SSE format: data: {...}
                    if chunk.startswith("data: "):
                        chunk = chunk[6:]
                    if chunk.strip() == "data: [DONE]":
                        break
                    try:
                        data = json.loads(chunk)
                        if "choices" in data and len(data["choices"]) > 0:
                            delta = data["choices"][0].get("delta", {})
                            if "content" in delta:
                                content = delta["content"]
                                if isinstance(content, str):
                                    yield content
                    except json.JSONDecodeError:
                        continue

    def _extract_content(self, response: ChatCompletionResponse) -> str:
        """Extract the assistant's response content from the completion."""
        if response.choices:
            content = response.choices[0].message.get("content")
            return content if isinstance(content, str) else ""
        return ""

    def _extract_usage(self, response: ChatCompletionResponse) -> ChatUsage:
        """Extract token usage from the completion response."""
        if response.usage:
            return ChatUsage(**response.usage)
        return ChatUsage()

    async def close(self) -> None:
        """Close the HTTP client session."""
        await self._client.aclose()

    async def __aenter__(self) -> "LLMClient":
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.close()


# Singleton client instance (lazy initialization)
_llm_client: LLMClient | None = None


def get_llm_client() -> LLMClient:
    """Get or create the singleton LLM client instance."""
    global _llm_client
    if _llm_client is None:
        if not settings.GROQ_API_KEY:
            raise ValueError("GROQ_API_KEY is not configured")
        _llm_client = LLMClient()
    return _llm_client


async def llm_chat(
    messages: list[ChatMessageCreate],
    mode: AssistantMode = AssistantMode.general,
    system_prompt: str | None = None,
) -> tuple[str, ChatUsage]:
    """
    Convenience function to get a chat completion.

    Returns:
        Tuple of (response_content, usage)
    """
    async with LLMClient() as client:
        response = await client.chat(messages, mode=mode, system_prompt=system_prompt)
        content = client._extract_content(response)
        usage = client._extract_usage(response)
        return content, usage
