import uuid

import pytest
from fastapi import HTTPException

from app.routers.assistant_chat import (
    AssistantChatRequest, ConversationCreate, DEEPSEEK_MODEL, _load_image_data_url, _system_prompt, _user, _uuid, _compose_user_content, _latest_attachment_ids,
)


def test_conversation_create_rejects_empty_and_overlong_titles():
    with pytest.raises(Exception):
        ConversationCreate(title="")
    with pytest.raises(Exception):
        ConversationCreate(title="x" * 121)


def test_chat_request_requires_nonempty_message_and_valid_conversation_uuid():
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


def test_chat_request_accepts_attachment_ids_and_conversation_history():
    request = AssistantChatRequest(
        conversation_id=str(uuid.uuid4()),
        message="Analyse these files",
        attachment_ids=[str(uuid.uuid4()), str(uuid.uuid4())],
        history=[{"role": "user", "content": "Earlier question"}],
    )
    assert len(request.attachment_ids) == 2
    assert request.history[0]["content"] == "Earlier question"


def test_deepseek_multimodal_model_is_the_default():
    assert DEEPSEEK_MODEL == "deepseek-flash"


def test_image_loader_returns_a_private_base64_data_url(monkeypatch):
    import asyncio
    import base64
    from app.routers import assistant_chat

    class Response:
        status_code = 200
        content = b"image-bytes"

    class Client:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        async def get(self, url, headers):
            assert "/storage/v1/object/gaia-assistant-private/" in url
            assert headers["Authorization"].startswith("Bearer ")
            return Response()

    monkeypatch.setattr(assistant_chat, "SUPABASE_SERVICE_KEY", "test-service-key")
    monkeypatch.setattr(assistant_chat.httpx, "AsyncClient", lambda **kwargs: Client())
    result = asyncio.run(_load_image_data_url("user/conversation/file/image.jpg", "image/jpeg"))
    assert result == "data:image/jpeg;base64," + base64.b64encode(b"image-bytes").decode("ascii")

def test_chat_request_preserves_governance_channel():
    request = AssistantChatRequest(conversation_id=str(uuid.uuid4()), message="Speak back", channel="voice")
    assert request.channel == "voice"
    with pytest.raises(Exception):
        AssistantChatRequest(conversation_id=str(uuid.uuid4()), message="Bad channel", channel="admin")

def test_compose_user_content_preserves_deepseek_document_file_blocks():
    file_block = {"type": "file", "file_id": "file-api-test123"}
    result = _compose_user_content("Summarize this report", [
        file_block,
        {"type": "text", "text": "Also compare the charts."},
    ])
    assert result[0]["type"] == "text"
    assert "Summarize this report" in result[0]["text"]
    assert file_block in result
    assert result[2]["text"] == "Also compare the charts."


def test_compose_user_content_rejects_invalid_provider_file_reference():
    with pytest.raises(HTTPException) as error:
        _compose_user_content("Review this", [{"type": "file", "file_id": "https://example.com"}])
    assert error.value.status_code == 415


def test_compose_user_content_keeps_image_blocks():
    image_block = {"type": "image_url", "image_url": {"url": "data:image/png;base64,AA=="}}
    result = _compose_user_content("Describe this image", [image_block])
    assert image_block in result



def test_latest_attachment_ids_reuses_most_recent_user_file_set():
    older = str(uuid.uuid4())
    newest = str(uuid.uuid4())
    history = [
        {"role": "user", "metadata": {"attachments": [{"id": older, "file_name": "older.pdf"}]}},
        {"role": "assistant", "metadata": {}},
        {"role": "user", "metadata": {"attachments": [{"id": newest, "file_name": "latest.pdf"}]}},
        {"role": "assistant", "metadata": {}},
    ]
    assert _latest_attachment_ids(history) == [newest]


def test_latest_attachment_ids_ignores_malformed_metadata():
    assert _latest_attachment_ids([
        {"role": "user", "metadata": {"attachments": [{"id": "not-a-uuid"}]}},
        {"role": "assistant", "metadata": {}},
    ]) == []
