# GAIA Earth Intelligence: Climate, Land-Use and Crop Advisory

## Climate Intelligence
- NASA POWER Monthly Point API, Agricultural community: T2M, T2M_MAX, T2M_MIN, PRECTOTCORR, ALLSKY_SFC_SW_DWN, RH2M, WS2M.
- Monthly rainfall rates are converted to approximate monthly totals using calendar days.
- Results include monthly records, annual/seasonal summaries, monthly climatology, source-response SHA-256 and quality status.
- Spatial method is an interior representative point to nearest POWER grid cell, not parcel-wide zonal statistics. Meteorological grid is approximately 0.5° x 0.625°; solar is approximately 1°.

## Land-Use Intelligence: CGLS baseline
- CGLS-LC100 Collection 3, 2015 base versus 2019 NRT, 100 m.
- Parcel-masked class/transition counts, SHA-256, coverage and NoData checks.
- 2019 change-confidence layer is not yet applied. This baseline remains a distinct source series.

## Land-Use Intelligence: Dynamic World annual series
- Google / WRI Dynamic World V1, collection GOOGLE/DYNAMICWORLD/V1, a 10 m Sentinel-2-derived collection with nine class-probability bands.
- Annual mean-probability composites are built for 2020–2026, with adjacent-year transitions.
- Only pixels whose maximum annual mean class probability meets threshold (default 0.60) are counted. Class area and transition area are suppressed below 95% valid coverage.
- Dynamic World is not directly differenced against CGLS classes. It remains a separate series until a cross-product class crosswalk is validated.
- Seasonal crop phenology, cloud gaps, mixed pixels and model confusion can produce apparent transitions. Outputs are screening evidence, not proof of deforestation, ownership, legality or EUDR compliance.
- Runtime requires an Earth Engine-enabled Cloud project and service account. Set GitHub Actions secrets GOOGLE_SERVICE_ACCOUNT_JSON and GOOGLE_CLOUD_PROJECT. Keep DYNAMIC_WORLD_WORKER_ENABLED=false until configured and live smoke tests pass.

## Crop-specific climate advisory
- Climate results are evaluated against crop_climate_profiles, keyed by crop and region.
- Profiles require review status approved, reviewer identity/time, growth-stage rules and traceable source references.
- No generic crop thresholds are fabricated or seeded. If an approved profile or stage rule is absent, GAIA explicitly abstains and returns climate context only.
- Rules are deterministic, versioned and traceable. They do not diagnose pests/diseases or prescribe fertilizer rates.
- Agronomists must approve profiles for the relevant crop, agroecological zone and growth stage before farmer-facing recommendations are enabled.

## Runtime
- CGLS uses the public Digital Earth Africa S3 mirror.
- Dynamic World requires GOOGLE_SERVICE_ACCOUNT_JSON and GOOGLE_CLOUD_PROJECT.
- Bounded GitHub Actions remains the processing path; no paid Render worker is required.
