# GAIA DeepSeek Research Worker — Operating Boundary

The worker in `app/services/deepseek_research_worker.py` provides two narrow functions:

1. **Candidate extraction:** structures dataset/model candidates from a supplied list of search results. It does not perform web search itself. Candidate source URLs must exactly match supplied result URLs; unsupported invented URLs are discarded. License statements remain unreviewed.
2. **Preliminary visual annotation:** sends a supplied image to the configured DeepSeek vision model and validates normalized bounding-box proposals against a caller-supplied class ontology. It binds the output to the exact image bytes using SHA-256 and forces pending expert review.

## Security and governance

- Configure `DEEPSEEK_API_KEY` only in server-side secret storage. Never put it in the mobile app, repository, logs or responses.
- Pass only permitted, consented images. Confirm provider data-processing and retention terms before production use.
- The discovery function consumes search results from a trusted upstream search adapter; it does not treat model-generated URLs as evidence.
- Treat all candidate metadata and provider output as untrusted input.
- A source snippet is not a license review. Dataset acceptance requires direct source and license inspection by an independent reviewer.
- The worker does not download model weights. Artifact downloads require a separate allowlisted downloader with size limits, content-type checks, redirect/host restrictions, malware scanning and SHA-256 recomputation.
- The worker does not execute models or admit detector artifacts.
- AI boxes remain proposals. Expert review and adjudication are required before labels can enter a benchmark ground-truth release.

## Not yet production-complete

This service is a callable worker component, not a scheduled queue consumer or public API route. It has no persisted job queue, retry/dead-letter handling, rate limiting, provider spend controls, audit database writes, search adapter, artifact downloader or expert-review UI. Do not claim end-to-end automation until those components are implemented and tested.
