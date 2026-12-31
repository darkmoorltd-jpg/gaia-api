# SoilID raster worker (staging)

The worker is an explicit operator-run job, not an API endpoint. It reads a reviewed manifest, clips the official ISRIC SoilGrids WebDAV VRT to the Nigeria AOI in the source CRS/grid, writes a compressed GeoTIFF, hashes it, uploads to a private Supabase Storage bucket, and registers metadata through the service-role-only RPC.

## Preconditions

- Install the pinned application requirements (includes rasterio).
- Set `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` (staging project only), and `SOILID_STORAGE_BUCKET`.
- Create the Storage bucket manually as **private** and restrict access to backend service role. The worker deliberately does not create or publicize buckets.
- Provide a manifest with an explicitly pinned dataset version. Do not use the moving `latest` alias as the database version.
- Use only ISRIC-published property/depth/statistic identifiers. Current published unit conversion divisors are encoded from the ISRIC FAQ table.

## Run

```bash
python -m app.workers.soilid_raster_worker --manifest path/to/soilid-nigeria.json
```

The current Nigeria smoke manifest contains six layers: pH Q0.05/Q0.5/Q0.95 at 0–5 cm, plus median sand/silt/clay at 0–5 cm. This is a controlled grouped-QA smoke batch, not a full SoilGrids ingestion. Expand in controlled batches after checking storage capacity and the pinned source release.

## QA boundaries

The module exposes strict quantile-order and texture-closure validators and unit tests. A single-layer run is deliberately registered as `qa_status=partial`; it is not promoted to `passed`. Quantile ordering requires matched Q05/Q50/Q95 arrays for the same property/depth. Texture closure requires matched sand/silt/clay layers and conversion to percent. Those grouped comparisons must be run before a dataset release is approved.

No silent reprojection/resampling occurs. Missing CRS, empty coverage, unexpected native resolution, invalid raster, or empty valid-cell support aborts the layer. SoilGrids remains a modelled national/regional estimate, not measured farm soil.

## Immutable storage and duplicate handling

Object keys include the derived raster SHA-256. Uploads use no-upsert semantics. Database uniqueness is enforced by the private table constraint and the `gaia_soil_register_raster_asset` RPC. The RPC is executable only by `service_role`; anon and authenticated roles were verified to have no EXECUTE privilege.

A duplicate database registration returns `status=duplicate`. A duplicate object upload is not permission to overwrite the existing object.


## Automated staging execution

The GitHub Actions workflow `.github/workflows/soilid-raster-worker-tests.yml` runs unit tests on relevant pushes. A manual `workflow_dispatch` can run the Nigeria staging manifest after tests pass.

Configure these repository/environment secrets in the protected GitHub Actions environment named `soilid-staging`:

- `SOILID_STAGING_SUPABASE_URL`: exactly `https://ceyngigjjkdpejvqeuzq.supabase.co`
- `SOILID_STAGING_SUPABASE_SERVICE_KEY`: staging project's service-role key only
- `SOILID_STAGING_STORAGE_BUCKET`: name of an already-created private Supabase Storage bucket

Never use the production service-role key. The workflow explicitly rejects a Supabase URL other than the staging project. Then use Actions → SoilID raster worker tests and staging ingestion → Run workflow, and set `run_staging_ingestion=true`.

The worker performs authenticated Storage read-back and SHA-256/byte-count verification before DB registration. Grouped quantile and texture QA results are persisted through the service-role-only QA RPC. Assets remain `mapped_estimate`; a passing technical QA result does not convert modelled SoilGrids data into field measurements.
