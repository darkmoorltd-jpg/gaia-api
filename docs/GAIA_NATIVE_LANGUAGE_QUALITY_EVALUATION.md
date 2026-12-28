# GAIA Native Language Quality Evaluation

## What this benchmark measures

This evaluation separates deterministic locale normalization from actual speech recognition quality. Passing unit tests proves language-code routing only; it does not prove that Yoruba, Hausa, Igbo or Nigerian Pidgin audio is recognized correctly.

## Dataset format

Add one record per consented recording to `tests/fixtures/native_language_eval_cases.json`:

- `case_id`: pseudonymous test identifier; never include a farmer name, phone number or farm coordinates.
- `expected_language`: native-speaker adjudicated code: `yo`, `ha`, `ig`, `pcm`, `en`, `fr`, or `sw`.
- `predicted_language`: language returned by the deployed STT endpoint.
- `latency_ms`: elapsed time from completed upload request to transcript response.
- `dialect`, `noise_profile`, `code_switching`: optional controlled test metadata. Do not put identifiable speaker details here.

Audio collection requires informed consent, a documented evaluation purpose, restricted access and a deletion/retention policy. Use multiple speakers and dialects; do not treat one speaker as representative of a language.

## Metrics

`app.services.native_language_eval.evaluate_language_predictions` reports sample count, overall accuracy, macro-F1, confusion matrix and p50/p95 transcription latency.

## Proposed release gates (not yet validated)

- At least 100 independently adjudicated utterances per target language, across multiple speakers.
- Per-language recall >= 0.90 on the held-out test set.
- Macro-F1 >= 0.90 across supported languages.
- Native-speaker conversational naturalness >= 4/5, rated independently.
- p95 speech-to-transcript latency <= 2,000 ms on the agreed network/device test profile.
- Report code-switching and noisy-audio results separately; do not hide them inside the aggregate score.

These are proposed acceptance thresholds, not achieved results. Nigerian Pidgin requires special scrutiny because Whisper does not expose Pidgin as a separate language hint; automatic detection may classify it as English. Do not claim a distinct Pidgin recognition capability until it passes the same held-out evaluation.

## Run tests

```bash
python -m unittest tests.test_native_language -v
```

The benchmark fixture is intentionally empty until real consented and adjudicated audio test cases are available.
