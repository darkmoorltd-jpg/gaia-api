# GAIA Earth Intelligence: Climate and Land-Use engines

## Climate Intelligence

- Source: NASA POWER Monthly Point API, Agricultural community.
- Parameters: T2M, T2M_MAX, T2M_MIN, PRECTOTCORR, ALLSKY_SFC_SW_DWN, RH2M, WS2M.
- The farm/plot polygon is validated and an interior representative point is used to select the nearest POWER grid cell.
- This is a gridded climate estimate, not a parcel-wide zonal statistic or on-farm weather station.
- The worker requests completed calendar years only. It defaults to 2015 through the latest complete year (with a two-to-three-month publication lag guard).
- NASA POWER monthly PRECTOTCORR is a mean daily rate in mm/day. The adapter converts it to an approximate monthly total using calendar days before aggregating annual rainfall.
- Results include monthly records, annual and seasonal summaries, monthly climatology, source response SHA-256, quality status and explicit spatial limitations. NASA's meteorological grid is approximately 0.5° x 0.625°; solar parameters are approximately 1°.

## Land-Use Intelligence

- Source: Copernicus Global Land Service CGLS-LC100 Collection 3, mirrored publicly by Digital Earth Africa in s3://deafrica-input-datasets/cgls_landcover/<year>/.
- Comparison: 2015 base versus 2019 near-real-time, same collection and FAO LCCS class schema.
- Resolution: 100 m; Digital Earth Africa publishes one Africa-wide classification GeoTIFF for each supported year in its public S3 mirror.
- The worker discovers and downloads the 2015 and 2019 annual classification rasters, verifies each downloaded file with SHA-256, then performs parcel-masked class counts and transition counts.
- The processor rejects parcels not fully covered by both annual rasters; it never extrapolates across missing coverage.
- The 2019 map is NRT. The 2019 change-confidence layer is not currently applied to the 2015–2019 transition calculation.
- CGLS documentation warns that small, fragmented fields (particularly below about 0.5 ha) can be difficult to classify and that cropland commission/omission errors are possible in Nigeria and Ghana. The 100 m output is not a farm-boundary or field-level crop verification product. Published level-1 accuracy is approximately 80% over Africa; results should be treated as screening, not ground truth.
- Class transitions are screening evidence only. They do not establish legality, ownership, deforestation date or EUDR compliance.

## Queue and API contract

Submit jobs with a Supabase user access token and an idempotency key:

POST /api/v1/earth-intelligence/jobs

Climate request:
- engine: climate
- parameters: start_year (default 2015), end_year (optional; must be a completed year).

Land-use request:
- engine: land_use
- parameters: baseline_year 2015 and recent_year 2019 (these are the currently supported epochs).

The queue uses a dedicated claim_land_climate_jobs RPC so the existing Satellite/Forest worker cannot claim Climate or Land-Use jobs. Results and hashed evidence are written to earth_intelligence_results and earth_intelligence_evidence.

## Runtime

The scheduled GitHub Actions worker is bounded to two jobs per run. It requires the repository Actions secret SUPABASE_SERVICE_KEY. NASA POWER and the Digital Earth Africa CGLS mirror do not require provider API credentials. No paid Render worker is required.

The production API feature flags are CLIMATE_WORKER_ENABLED and LAND_USE_WORKER_ENABLED. A flag only enables job submission; successful processing still requires the scheduled worker to execute and persist a result.
