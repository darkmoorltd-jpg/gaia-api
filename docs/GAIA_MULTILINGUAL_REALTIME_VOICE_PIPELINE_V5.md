# GAIA Multilingual Real-Time Voice Pipeline v5

## Implemented hardening
- Corrected SSE framing so each event is delimited by a real blank line.
- Kept streamed generation as draft-only; the mobile client must still complete answer governance before display or speech.
- Added empty-audio rejection and a 20 MiB upload ceiling to `POST /stt`.
- Reduced the upstream STT request timeout to 35 seconds with an 8-second connection timeout.
- Kept provider credentials server-side.

## Honest capability boundary
This release does not implement continuous or incremental speech recognition. The mobile recorder still captures a bounded speech turn and submits it to the existing Whisper transcription endpoint. The model response streams as text, but speech playback starts only after the complete draft passes the GAIA answer-intelligence gateway. TTS is still request/response.

## Why not pretend otherwise?
The current Expo recording integration does not expose a reliable encoded audio-chunk stream to this API, and the configured Whisper transcription endpoint is request/response. Splitting completed recordings into arbitrary chunks would risk truncating words, losing context, and misdetecting code-switching. True streaming STT requires a provider and client transport explicitly designed for streaming audio, plus native-speaker evaluation.

## Mobile instrumentation
The voice screen logs only stage names and elapsed milliseconds for STT completion and governed answer completion. It does not log transcripts, audio, farmer identifiers, or message content. These are local diagnostic logs, not a production analytics dataset.

## Release verification checklist
- Confirm SSE emits valid token/done events on the deployed service.
- Confirm malformed/empty and oversized audio are rejected.
- Confirm cancellation stops pending generation when the user ends a voice session.
- Confirm a completed answer cannot be spoken unless the governance gateway permits it.
- Measure P50/P95 turn latency across low-bandwidth mobile networks.
- Evaluate Yoruba, Hausa, Igbo, Nigerian Pidgin, English, French, and Kiswahili with consented native-speaker audio.

No latency, language-accuracy, or production-readiness claim is made until these checks pass.
