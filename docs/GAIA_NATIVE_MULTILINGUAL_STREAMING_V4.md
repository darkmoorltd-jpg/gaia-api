# GAIA Native Multilingual Speech Intelligence & Streaming Engine v4

## Scope
- Adds a token-streaming chat generation endpoint: `POST /chat/stream`.
- Uses Server-Sent Events (SSE): `token`, `done`, and `error`.
- Preserves the existing non-streaming `POST /chat` endpoint as a compatibility fallback.
- Uses the same model family and language-aware conversational instruction pattern.

## Mandatory safety boundary
Streaming is for draft generation only. The client must buffer the complete draft and pass it through `gaia-answer-intelligence-gateway` before displaying or speaking any answer. Never expose partial model tokens to the farmer or bypass the evidence/safety gateway to reduce latency.

## Event contract
- `event: token` with JSON `{"text":"..."}`
- `event: done` with JSON `{}`
- `event: error` with JSON `{"error":"..."}`

The stream is UTF-8 SSE. Clients should tolerate chunk boundaries splitting event lines and JSON payloads.

## Limitations
- This is streaming text generation, not streaming speech recognition or streaming TTS.
- STT remains a request/response Whisper transcription.
- End-to-end latency, native-language quality, and interruption behaviour require device/network tests and consented native-speaker evaluation. No performance claim is made by this implementation.
- Keep the adjudicated audio benchmark empty until real, consented, labelled samples exist.

## Operational checks
1. Verify `/chat/stream` emits token events followed by done.
2. Verify provider failures emit an error event and clients fall back to `/chat`.
3. Verify the completed draft still passes through the answer-intelligence gateway.
4. Test Hausa, Yoruba, Igbo, Nigerian Pidgin, English, French and Kiswahili with native speakers.
