# GAIA Forest Alert Worker — GitHub Actions

The forest worker can run as a scheduled, finite GitHub Actions job. This avoids
an always-on Render Background Worker and its monthly Starter charge.

## Required repository secrets

In **GitHub → darkmoorltd-jpg/gaia-api → Settings → Secrets and variables →
Actions → New repository secret**, add:

- `SUPABASE_URL`: the project's Supabase URL.
- `SUPABASE_SERVICE_KEY`: the Supabase service-role key. Keep this secret; do
  not put it in source code, issues, logs, or chat.
- `GFW_API_KEY`: the Global Forest Watch Data API key.

The workflow fails before claiming any jobs if one of these values is missing.
No credentials are committed to the repository.

## Execution model

- Runs every 15 minutes, and can also be started manually with
  **Actions → GAIA scheduled forest alert processing → Run workflow**.
- Claims one bounded batch (default maximum: 3 jobs), processes it, then exits.
- Uses the existing Supabase durable queue, job leases, retry/backoff,
  observation snapshots, evidence records, and idempotency logic.
- Concurrency is serialized so scheduled runs cannot process overlapping
  batches from this workflow.
- A provider or persistence failure is recorded against the job and makes the
  Actions run fail visibly. The durable queue controls retry timing.
- Unsupported engines are deferred by the existing forest worker rather than
  being marked as successful.

## Cost and reliability

This repository is public, so GitHub-hosted standard runners for public
repositories are free under GitHub's Actions policy. Scheduled execution is
not real-time: GitHub may delay cron starts, and a 15-minute schedule is a
best-effort interval, not a latency guarantee.

## Production activation gate

Do not set `EARTH_INTELLIGENCE_WORKER_ENABLED=true` on the Render API until:
1. All three repository secrets are configured.
2. A manual workflow run completes successfully.
3. A real, authorised forest job is processed and its result, snapshot, and
   evidence rows are verified in Supabase.

The Render Background Worker Blueprint remains optional and is not required by
this workflow.
