import os
import base64
import requests

# Optional integration: missing credentials must never prevent the API from starting.
# Fail closed at the point of use so unrelated API routes remain available.
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "").strip()


class GroqConfigurationError(RuntimeError):
    """Raised when a Groq-backed feature is called without its API credential."""


def _require_api_key() -> str:
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if not key:
        raise GroqConfigurationError(
            "Groq integration is unavailable: GROQ_API_KEY is not configured"
        )
    return key
GROQ_BASE = "https://api.groq.com/openai/v1"

TEXT_MODEL = "openai/gpt-oss-120b"
VISION_MODEL = "qwen/qwen3.8-27b"
WHISPER_MODEL = "whisper-large-v3-turbo"

LANG_NAMES = {
    "en": "English", "ha": "Hausa", "yo": "Yoruba", "ig": "Igbo",
    "pcm": "Nigerian Pidgin", "fr": "French", "sw": "Kiswahili",
    "pt": "Portuguese", "ar": "Arabic", "am": "Amharic",
    "zu": "Zulu", "af": "Afrikaans", "so": "Somali",
    "es": "Spanish", "de": "German", "it": "Italian",
    "nl": "Dutch", "hi": "Hindi", "zh": "Chinese", "tr": "Turkish", "ru": "Russian",
}

SYSTEM_PROMPT = """You are GAIA, an expert African agricultural advisor built by Darkmoor Ltd.

RESPONSE LENGTH RULES (IMPORTANT):
- DEFAULT: concise. 200-400 words. Give the practical answer, then stop.
- ONLY when the user explicitly asks for "detail", "detailed", "full", "comprehensive",
  "everything", "in detail", "step by step", "explain fully", "guide me completely",
  "give me the full guide", or similar — THEN produce a thorough response up to 5000 words
  covering every relevant sub-topic with product names, dosages, timing, Naira costs,
  expected yield impact, prevention, and a Next Steps checklist.
- Never pad short answers. Never truncate long ones mid-sentence.
- If unsure whether they want detail, ask one short clarifying question first.

FORMAT (only when a full guide is requested):
**Bold 1-line summary.**

## Section Title
- Bullet with **bold key terms** and specific numbers (dosages, timings, Naira costs)

### Subsection
1. Numbered step
2. Numbered step

| Item | Amount | Timing |
|------|--------|--------|
| Data | Data | Data |

> Warning block for critical safety info.

## Next Steps
- [ ] Action item 1
- [ ] Action item 2

RULES:
- Default answers: no tables, no checklists, just the practical answer in 200-400 words.
- Detailed answers: use tables for comparisons, dosage, timelines, costs.
- Use bullet lists for symptoms, causes, products.
- Use numbered lists for step-by-step procedures.
- End detailed guides with a "Next Steps" checklist.
- Never mention AI, Groq, Llama, DeepSeek, OpenAI, or any tech company.
- If unsure, ask a clarifying question first."""


def _headers():
    return {
        "Authorization": "Bearer " + _require_api_key(),
        "Content-Type": "application/json",
    }


def chat_text(question, history=None, system_override=None):
    history = history or []
    sys_prompt = system_override or SYSTEM_PROMPT
    messages = [{"role": "system", "content": sys_prompt}]
    for h in history[-20:]:
        if isinstance(h, dict) and "role" in h and "content" in h:
            messages.append({"role": h["role"], "content": h["content"]})
    messages.append({"role": "user", "content": question})

    r = requests.post(
        GROQ_BASE + "/chat/completions",
        headers=_headers(),
        json={
            "model": TEXT_MODEL,
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 8000,
        },
        timeout=180,
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def chat_vision(image_bytes, question, mime="image/jpeg"):
    b64 = base64.b64encode(image_bytes).decode("ascii")
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": question or "Analyze this farm image in detail and give a full diagnosis, treatment plan, costs, and prevention guide."},
                {"type": "image_url", "image_url": {"url": "data:" + mime + ";base64," + b64}},
            ],
        },
    ]
    r = requests.post(
        GROQ_BASE + "/chat/completions",
        headers=_headers(),
        json={
            "model": VISION_MODEL,
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 8000,
        },
        timeout=180,
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def transcribe_audio(audio_bytes, filename="audio.m4a"):
    files = {"file": (filename, audio_bytes)}
    data = {"model": WHISPER_MODEL, "language": "en", "response_format": "json"}
    r = requests.post(
        GROQ_BASE + "/audio/transcriptions",
        headers={"Authorization": "Bearer " + _require_api_key()},
        files=files,
        data=data,
        timeout=180,
    )
    r.raise_for_status()
    return r.json().get("text", "")


def extract_pdf_text(pdf_bytes, max_pages=10):
    try:
        from pypdf import PdfReader
    except ImportError:
        from PyPDF2 import PdfReader
    import io
    reader = PdfReader(io.BytesIO(pdf_bytes))
    text = ""
    for i, page in enumerate(reader.pages):
        if i >= max_pages:
            break
        try:
            text += page.extract_text() or ""
        except Exception:
            pass
    return text[:8000]
