import uuid

import pytest
from fastapi import HTTPException

from app.routers.assistant_chat import (
    AssistantChatRequest,
    ConversationCreate,
    _system_prompt,
    _user,
    _uuid,
)


def test_conversation_create_rejects_empty_and_overlong_titles():
    with pytest.raises(Exception):
        ConversationCreate(title="")
    with pytest.raises(Exception):
        ConversationCreate(title="x" * 121)


def test_chat_request_requires_conversation_uuid_and_nonempty_message():
    valid = AssistantChatRequest(conversation_id=str(uuid.uuid4()), message="Hello GAIA")
    assert valid.message == "Hello GAIA"
    with pytest.raises(Exception):
        AssistantChatRequest(conversation_id=str(uuid.uuid4()), message="")
    with pytest.raises(HTTPException) as error:
        _uuid("not-a-uuid")
    assert error.value.status_code == 400


def test_system_prompt_is_general_purpose_and_not_agriculture_only():
    prompt = _system_prompt("en")
    assert "general-purpose AI assistant" in prompt
    assert "Do not assume every question is agricultural" in prompt
    assert "veterinary" in prompt
    assert "climate" in prompt


def test_auth_requires_bearer_token():
    with pytest.raises(HTTPException) as error:
        _user(None)
    assert error.value.status_code == 401
    with pytest.raises(HTTPException) as error:
        _user("Basic invalid")
    assert error.value.status_code == 401
