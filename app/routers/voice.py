import os
import httpx
from fastapi import APIRouter, UploadFile, File, Form, Header, HTTPException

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

    files = {
        "file": ("audio.m4a", contents, "audio/m4a"),
    }
    # Do not force English: Whisper identifies the language from the audio
    # unless the farmer explicitly selected a supported language.
    requested = (language or "auto").strip().lower().split("-")[0]
    supported = {"en", "ha", "yo", "ig", "sw", "fr"}
    data = {
        "model": "whisper-large-v3",
        "response_format": "verbose_json",
    }
    if requested in supported:
        data["language"] = requested
    headers = {"Authorization": "Bearer " + GROQ_KEY}

    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(
            "https://api.groq.com/openai/v1/audio/transcriptions",
            headers=headers, files=files, data=data,
        )

    if r.status_code != 200:
        raise HTTPException(r.status_code, "STT failed: " + r.text[:200])

    result = r.json()
    detected = (result.get("language") or "").strip().lower()
    language_aliases = {
        "english": "en", "hausa": "ha", "yoruba": "yo", "igbo": "ig",
        "french": "fr", "swahili": "sw", "kiswahili": "sw",
    }
    detected_code = language_aliases.get(detected, detected[:2] if detected else None)
    return {
        "text": result.get("text", ""),
        "language": detected_code,
        "language_name": detected or None,
    }
