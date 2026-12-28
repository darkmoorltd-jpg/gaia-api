import os
import json
import asyncio
from urllib.parse import urlencode
import httpx
from fastapi import APIRouter, UploadFile, File, Form, Header, HTTPException, WebSocket, WebSocketDisconnect
from websockets.asyncio.client import connect as websocket_connect
from websockets.exceptions import ConnectionClosed
from app.services.auth import verify_supabase_token
from app.services.native_language import whisper_language_hint, detected_language_from_provider

router = APIRouter()
GROQ_KEY = os.environ.get("GROQ_API_KEY", "")


LIVE_STT_LANGUAGES = {"en", "ha", "yo", "fr", "sw"}
LIVE_STT_MAX_SECONDS = 120
LIVE_STT_MAX_BYTES = 8 * 1024 * 1024
LIVE_STT_MAX_FRAME_BYTES = 128 * 1024


@router.websocket("/stt/live")
async def live_speech_to_text(websocket: WebSocket):
    """Authenticated PCM WebSocket proxy; provider credentials never reach the app."""
    token_header = websocket.headers.get("authorization", "")
    token = token_header[7:].strip() if token_header.lower().startswith("bearer ") else ""
    if not token:
        await websocket.close(code=4401, reason="Authentication required")
        return
    try:
        verify_supabase_token(token)
    except Exception:
        await websocket.close(code=4401, reason="Invalid session")
        return

    language = (websocket.query_params.get("language") or "auto").lower().strip()
    if language not in LIVE_STT_LANGUAGES:
        await websocket.accept()
        await websocket.send_json({
            "type": "unsupported_language",
            "language": language,
            "supported_languages": sorted(LIVE_STT_LANGUAGES),
            "fallback": "Use the existing /stt upload endpoint for this language.",
        })
        await websocket.close(code=4406, reason="Live transcription language unavailable")
        return

    deepgram_key = os.environ.get("DEEPGRAM_API_KEY", "")
    if not deepgram_key:
        await websocket.accept()
        await websocket.send_json({"type": "error", "code": "provider_not_configured"})
        await websocket.close(code=1011, reason="Live transcription unavailable")
        return

    params = urlencode({
        "model": "nova-3",
        "language": language,
        "encoding": "linear16",
        "sample_rate": "16000",
        "channels": "1",
        "interim_results": "true",
        "smart_format": "true",
        "punctuate": "true",
        "endpointing": "300",
        "utterance_end_ms": "1000",
        "vad_events": "true",
    })
    provider_url = "wss://api.deepgram.com/v1/listen?" + params
    await websocket.accept()
    total_bytes = 0
    started_at = asyncio.get_running_loop().time()

    try:
        async with websocket_connect(
            provider_url,
            additional_headers={"Authorization": "Token " + deepgram_key},
            open_timeout=10,
            close_timeout=3,
            max_size=1_000_000,
            ping_interval=20,
            ping_timeout=20,
        ) as provider:

            async def forward_audio():
                nonlocal total_bytes
                while True:
                    if asyncio.get_running_loop().time() - started_at > LIVE_STT_MAX_SECONDS:
                        await websocket.send_json({"type": "error", "code": "session_timeout"})
                        break
                    message = await websocket.receive()
                    if message.get("type") == "websocket.disconnect":
                        break
                    if message.get("bytes") is not None:
                        frame = message["bytes"]
                        if not frame or len(frame) > LIVE_STT_MAX_FRAME_BYTES:
                            await websocket.send_json({"type": "error", "code": "invalid_audio_frame"})
                            break
                        total_bytes += len(frame)
                        if total_bytes > LIVE_STT_MAX_BYTES:
                            await websocket.send_json({"type": "error", "code": "audio_limit_exceeded"})
                            break
                        await provider.send(frame)
                    elif message.get("text"):
                        try:
                            control = json.loads(message["text"])
                        except Exception:
                            control = {}
                        if control.get("type") == "close":
                            await provider.send(json.dumps({"type": "CloseStream"}))
                            break
                        if control.get("type") == "keepalive":
                            await provider.send(json.dumps({"type": "KeepAlive"}))

            async def forward_transcripts():
                async for raw in provider:
                    try:
                        event = json.loads(raw)
                    except Exception:
                        continue
                    event_type = event.get("type")
                    if event_type == "Results":
                        alternatives = (event.get("channel") or {}).get("alternatives") or []
                        if not alternatives:
                            continue
                        best = alternatives[0]
                        transcript = (best.get("transcript") or "").strip()
                        if transcript:
                            await websocket.send_json({
                                "type": "transcript",
                                "text": transcript,
                                "is_final": bool(event.get("is_final")),
                                "speech_final": bool(event.get("speech_final")),
                                "confidence": best.get("confidence"),
                                "language": language,
                            })
                    elif event_type == "SpeechStarted":
                        await websocket.send_json({"type": "speech_started"})
                    elif event_type == "UtteranceEnd":
                        await websocket.send_json({"type": "utterance_end"})
                    elif event_type == "Metadata":
                        await websocket.send_json({"type": "ready"})
                    elif event_type == "Error":
                        await websocket.send_json({"type": "error", "code": "provider_stream_error"})
                        break

            sender = asyncio.create_task(forward_audio())
            receiver = asyncio.create_task(forward_transcripts())
            done, pending = await asyncio.wait(
                {sender, receiver}, return_when=asyncio.FIRST_COMPLETED
            )
            for task in pending:
                task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)
            for task in done:
                exception = task.exception()
                if exception:
                    raise exception
    except WebSocketDisconnect:
        pass
    except ConnectionClosed:
        pass
    except Exception as exc:
        print(f"[live-stt] session failed: {type(exc).__name__}", flush=True)
        try:
            await websocket.send_json({"type": "error", "code": "live_transcription_unavailable"})
        except Exception:
            pass
    finally:
        try:
            await websocket.close()
        except Exception:
            pass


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
