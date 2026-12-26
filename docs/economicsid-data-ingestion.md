# EconomicsID market-data ingestion and review

## Data integrity model

1. Register a source only after checking the publisher, dataset identity, access type, geography, methodology and limitations.
2. Normalize source observations into the `MarketPriceObservation` API contract.
3. Import market prices with `POST /economicsid/admin/market-prices/import` and cost benchmarks with `POST /economicsid/admin/cost-benchmarks/import`, using header `X-EconomicsID-Ingestion-Key`.
4. Every imported observation is stored as `pending`. Pending rows are excluded from farmer-facing market-price and cost-benchmark endpoints.
5. A qualified reviewer checks commodity mapping, geography, market type, observation date, amount, currency, unit, source and supporting evidence.
6. Review market prices through `POST /economicsid/review/market-prices/{id}/verify` and cost benchmarks through `POST /economicsid/review/cost-benchmarks/{id}/verify`. Verification sets the reviewer UUID and timestamp and writes an audit event.
7. The API calls service-role-only PostgreSQL functions in `database/economicsid_review_rpcs.sql`; each status update and audit insert runs atomically in one database transaction. The RPC functions explicitly revoke execution from `public`, `anon` and `authenticated`.
8. Only verified observations are exposed by farmer-facing read endpoints.
## Render environment

Set these server-side environment variables before activating ingestion/review:

- `ECONOMICSID_INGESTION_KEY`: high-entropy secret used only by trusted ingestion jobs.
- `ECONOMICSID_REVIEWER_USER_IDS`: comma-separated Supabase Auth UUIDs of authorised economic reviewers.
- `SUPABASE_SERVICE_KEY`: existing backend service-role key. Never expose it to the mobile app.

If the ingestion key or reviewer allowlist is absent, the corresponding operation fails closed.

## Registered source roles

- NBS Selected Food Price Watch: monthly national food-price publication. Its weighted prices must not be relabelled as farm-gate prices.
- World Bank/NBS High Frequency Crowdsourced Prices (2024-2025): historical high-frequency crowdsourced observations; not a live feed and not equivalent to an NBS staff survey.
- FAOSTAT Agricultural Producer Prices: national annual/monthly farm-gate producer-price series; preserve its time coverage and published unit.
- World Bank Pink Sheet: international benchmark series; never present as local Nigerian market quotations.

## Current data state

The initial catalogue contains ten staple commodity records and four source metadata records. No actual price observations or cost benchmarks are preloaded. Forecasting is not enabled until enough verified observations exist and out-of-sample validation has been completed.
