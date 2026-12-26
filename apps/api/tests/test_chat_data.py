"""
Test data fixtures for chat tests.
Contains sample payloads for testing chat endpoints.
"""

from uuid import uuid4

conversation_create_payload = {
    "title": "Test Conversation",
    "mode": "general",
    "system_prompt": None,
}

chat_request_new_conv = {
    "messages": [{"role": "user", "content": "Hello, how are you?"}],
    "mode": "general",
    "conversation_id": None,
    "title": None,
    "system_prompt": None,
}

chat_request_continue_conv = {
    "messages": [{"role": "user", "content": "Can you help me with this?"}],
    "mode": "research",
    "conversation_id": str(uuid4()),
    "title": None,
    "system_prompt": None,
}

chat_request_study_mode = {
    "messages": [{"role": "user", "content": "Explain quantum computing like I'm 5 years old."}],
    "mode": "study",
    "conversation_id": None,
    "title": None,
    "system_prompt": None,
}

chat_request_coding_mode = {
    "messages": [
        {"role": "user", "content": "Write a Python function to calculate fibonacci numbers."}
    ],
    "mode": "coding",
    "conversation_id": None,
    "title": None,
    "system_prompt": None,
}

chat_request_document_mode = {
    "messages": [{"role": "user", "content": "Summarize the key points of this document."}],
    "mode": "document",
    "conversation_id": None,
    "title": None,
    "system_prompt": None,
}

message_list_response = {
    "messages": [
        {
            "id": str(uuid4()),
            "conversation_id": str(uuid4()),
            "role": "user",
            "content": "Hello",
            "created_at": "2024-01-01T00:00:00Z",
        },
        {
            "id": str(uuid4()),
            "conversation_id": str(uuid4()),
            "role": "assistant",
            "content": "Hi there! How can I help you?",
            "created_at": "2024-01-01T00:00:01Z",
        },
    ],
    "conversation_id": str(uuid4()),
    "total_count": 2,
}

conversation_list_response = {
    "conversations": [
        {
            "id": str(uuid4()),
            "title": "Conversation 1",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T12:00:00Z",
        },
        {
            "id": str(uuid4()),
            "title": "Conversation 2",
            "created_at": "2024-01-02T00:00:00Z",
            "updated_at": "2024-01-02T12:00:00Z",
        },
    ],
    "total_count": 2,
}

mock_llm_response_structure = {
    "choices": [{"message": {"content": "This is a mock LLM response."}}],
    "usage": {"prompt_tokens": 15, "completion_tokens": 50, "total_tokens": 65},
}
