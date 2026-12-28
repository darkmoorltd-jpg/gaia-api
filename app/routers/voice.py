import os
import httpx
from fastapi import APIRouter, UploadFile, File, Form, Header, HTTPException
from app.services.native_language import whisper_language_hint, detected_language_from_provider

router = APIRouter()
GROQ_KEY = os.environ.get("GROQ_API_KEY", "")


@router.post("/stt")
async def speech_to_text(
    audio: UploadFile = File(...),
    language: str = Form("auto"),
    authorization: str = Header(None),
):
    if not GROQ_KEY:
        raise HTTPException(500, "GROQ_API_KEY not configured")

    contents = await audio.read()
    if not contents:
        raise HTTPException(400, "Empty audio upload")
    if len(contents) > 20 * 1024 * 1024:
        raise HTTPException(413, "Audio exceeds 20 MB limit")

    files = {
        "file": ("audio.m4a", contents, "audio/m4a"),
    }
    # Do not force English: Whisper identifies the language from the audio
    # unless the farmer explicitly selected a supported language.
    language_hint = whisper_language_hint(language)
    data = {
        "model": "whisper-large-v3",
        "response_format": "verbose_json",
    }
    if language_hint:
        data["language"] = language_hint
    headers = {"Authorization": "Bearer " + GROQ_KEY}

    async with httpx.AsyncClient(timeout=httpx.Timeout(35.0, connect=8.0)) as client:
        r = await client.post(
            "https://api.groq.com/openai/v1/audio/transcriptions",
            headers=headers, files=files, data=data,
        )

    if r.status_code != 200:
        raise HTTPException(r.status_code, "STT failed: " + r.text[:200])

    result = r.json()
    detected = (result.get("language") or "").strip().lower()
    detected_code = detected_language_from_provider(detected)
    return {
        "text": result.get("text", ""),
        "language": detected_code,
        "language_name": detected or None,
    }
