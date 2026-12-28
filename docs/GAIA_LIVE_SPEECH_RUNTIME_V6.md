# GAIA Live Speech Runtime v6

## Implemented
- Authenticated `/stt/live` WebSocket proxy. Supabase access tokens are verified before provider connection; the provider key remains server-side.
- Deepgram Nova-3 streaming adapter using raw mono 16 kHz signed 16-bit PCM, interim transcripts, speech-start and utterance-end events.
- Per-session limits: 120 seconds, 8 MiB total audio, 128 KiB per frame.
- Provider transcripts are relayed as transient events; the API does not persist audio or transcript content.
- Provider errors and unsupported language selections are explicit.

## Language capability boundary
The live adapter currently allows English (`en`), Hausa (`ha`), Yoruba (`yo`), French (`fr`) and Kiswahili (`sw`). Deepgram announced Hausa and Yoruba support for Nova-3 streaming on 2026-11-16. Igbo and Nigerian Pidgin are deliberately excluded from this live route pending confirmed provider support and native-speaker evaluation. They must continue through the existing upload STT path; this is not a claim of equivalent accuracy.

## Mobile integration contract
- Expo SDK 58 `expo-audio` documents `useAudioStream` for native microphone PCM capture and `AudioStreamBuffer` metadata.
- Mobile transport helper defines the typed event contract. The calling component must pass the current Supabase access token to the socket constructor and send only PCM matching the negotiated 16 kHz mono int16 format.
- Live partial transcripts are listening drafts only. Only a finalized transcript may enter GAIA's existing answer pipeline, and no generated answer may be displayed or spoken before the answer-intelligence gateway approves it.
- Do not persist raw audio or partial transcripts by default. Consent and purpose must be explicit before any research capture.

## Important release status
This commit adds the backend streaming proxy and a mobile transport contract. It does not yet switch the production voice screen from its existing recorded-turn Whisper path. Device microphone capture, actual provider connectivity, native-language accuracy, latency, reconnect and interruption behaviour still require EAS/device tests with a configured `DEEPGRAM_API_KEY`.
