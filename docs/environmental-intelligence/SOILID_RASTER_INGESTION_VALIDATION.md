# SoilID Raster Ingestion and Validation Design

**Status:** implementation specification v1.0  
**Scope:** Nigeria-first ingestion of authoritative gridded soil-property products into GAIA SoilID.  
**System of record:** `env_intel` in Supabase PostgreSQL/PostGIS; raster bytes remain in object storage, never in relational rows.

## 1. Source decision

### Primary candidate: ISRIC SoilGrids 2.0

Use the official ISRIC WebDAV distribution as the first raster source. Do not depend on the paused SoilGrids REST API.

- Distribution: `https://files.isric.org/soilgrids/latest/data/`
- Access pattern: VRT mosaics and their associated tiled GeoTIFF data; extract a Nigeria-area subset from the official VRT using GDAL.
- Licence: CC BY 4.0; persist attribution and licence metadata with every asset.
- Nominal grid: 250 m.
- Standard depth intervals: 0–5, 5–15, 15–30, 30–60, 60–100, 100–200 cm.
- Prediction quantiles: Q05, median (Q50), mean, Q95. Preserve Q05/Q95 as uncertainty bounds; do not discard them.
- Available properties include pH, soil organic carbon, bulk density, coarse fragments, sand, silt, clay, CEC, total nitrogen, organic-carbon density and stocks.

ISRIC explicitly cautions that SoilGrids is intended for global applications and is not advised for local/farm-level decisions. Therefore:
- label outputs `mapped_estimate` / `modelled`, never `measured`;
- do not present 250 m pixels as field sampling;
- use it for regional screening and contextual priors only;
- require field samples/laboratory evidence for plot-level fertility, contamination, remediation or treatment decisions;
- expose spatial support and limitations in every SoilID response.

### Alternative source policy

Do not silently switch datasets if SoilGrids is unavailable. A replacement must pass a source review covering publisher, licence, geographic coverage, native resolution, depth semantics, units, uncertainty, update cadence, stable download method and Nigeria validation. Record the chosen dataset/version in `source_registry`.

## 2. Product selection for Nigeria pilot

Start with a deliberately small, auditable subset rather than downloading all global properties and quantiles.

Pilot properties:
- `phh2o` — pH in water;
- `soc` — soil organic carbon;
- `clay`, `silt`, `sand` — texture fractions;
- `nitrogen` — total nitrogen;
- `cec` — cation-exchange capacity;
- `bdod` — bulk density.

For every property and depth interval, acquire at least the median and Q05/Q95 layers. Add mean only where a downstream method explicitly requires it. Confirm scale factors and units from the current ISRIC layer documentation before converting values. Store original integer raster values and scale/offset metadata; create normalized values as a reproducible derived product.

Do not infer available N/P/K fertility from total nitrogen or texture alone. SoilGrids does not provide a universal measured NPK test for a farm.

## 3. Asset and metadata contract

A raster asset must have an immutable asset record containing:

- dataset key and publisher;
- source URI and retrieval timestamp;
- source release/version and original filename;
- SHA-256 checksum of the downloaded source object;
- licence identifier, licence URL and required attribution;
- property code, statistic/quantile and depth top/bottom in centimetres;
- native CRS, affine transform, pixel dimensions, nodata, scale and offset;
- native pixel size and units;
- processing software/version and exact command/configuration;
- derived-object URI and checksum;
- QA status, validation report URI and failure details;
- ingestion run ID and supersession relationship.

Raster bytes are immutable. A new upstream version or reprocessing run creates new assets; it must not overwrite an existing object. Use content-addressed object keys or versioned paths.

Recommended object layout:

`soilid/source/isric-soilgrids/<release>/<property>/<depth>/<quantile>/<sha256>.tif`

`soilid/derived/nigeria/<pipeline-version>/<property>/<depth>/<quantile>/<sha256>.tif`

Publish a STAC Item per derived asset and a STAC Collection per source release/pipeline family. Include geometry/bbox, datetime or publication interval, projection extension, raster bands, licence, provider, checksum and processing lineage. STAC is the catalogue contract; Postgres remains the operational query and access-control index.

## 4. Ingestion pipeline

1. **Discover** — read the official WebDAV manifest; capture source URL, file size, modified time and source release metadata.
2. **Plan** — calculate Nigeria AOI and required source layers. Generate a deterministic manifest; no unbounded global downloads.
3. **Fetch** — retrieve VRT plus referenced source tiles or use GDAL virtual I/O to extract the AOI. Retry transient failures with bounded backoff.
4. **Verify source** — verify official checksum where provided; compute SHA-256 locally; validate content type and reject HTML/error documents masquerading as TIFF.
5. **Inspect** — use GDAL metadata to validate driver, CRS, geotransform, pixel size, dimensions, bands, nodata, data type and scale/offset.
6. **Clip/warp** — clip to Nigeria AOI with a documented buffer. Preserve native grid/CRS for canonical assets; create a separate analysis-ready derivative only when reprojection is required. Never resample silently.
7. **Validate** — check expected coverage, pixel counts, nodata fraction, finite-value fraction, value ranges, quantile ordering (Q05 <= Q50 <= Q95 where applicable), texture closure (sand+silt+clay approximately 100% after scale conversion), and consistency across adjacent tiles.
8. **Publish** — upload immutable COG derivatives and STAC metadata; verify uploaded checksums and perform a read-back range/window test.
9. **Register** — write source/asset/coverage/processing metadata to `env_intel`; link ingestion run and source registry entry.
10. **Serve** — expose point/polygon zonal summaries with pixel count, coverage fraction, native resolution, depth, statistic, source, version and uncertainty bounds.
11. **Monitor** — track source changes, stale assets, missing tiles, failed checks, coverage and pipeline drift.

## 5. Spatial and scientific QA gates

A release is not publishable unless all gates pass:

- CRS is known and axis order is handled explicitly.
- Pixel size agrees with source documentation; nominal 250 m is not represented as 250 m ground accuracy everywhere.
- AOI coverage is complete for the declared region or marked partial.
- Nodata is never converted to zero.
- Original units and scale factors are retained.
- Q05 <= median <= Q95 is checked where all three quantiles exist.
- Texture fractions are checked after unit conversion; deviations are flagged, not silently normalized.
- No data are described as laboratory-measured.
- Polygon summaries report area/pixel support and nodata share; avoid false precision from tiny polygons relative to 250 m pixels.
- Farm-scale outputs carry an explicit limitation and request field sampling when a decision requires plot-level confidence.
- Validation reports and source checksums are retained and independently reproducible.

Suggested initial acceptance thresholds (tunable only through a versioned QA policy):
- 100% of required layers have valid metadata and checksums;
- 100% of derived files pass GDAL open/read-back;
- 100% of quantile triplets pass ordering or are quarantined;
- Nigeria AOI coverage >= 99% of expected raster footprint for a layer, otherwise layer status is partial;
- texture closure error <= 3 percentage points for valid pixels, with outliers quarantined or flagged;
- zero silent CRS, scale, nodata or unit transformations.

## 6. Database integration

The existing `env_intel.soil_sites`, `soil_profiles`, `soil_horizons` and `source_registry` are not sufficient to catalogue immutable raster assets safely. Add a dedicated raster asset/catalogue relation in a follow-up migration, with fields equivalent to:

- `id`, `source_id`, `ingestion_run_id`;
- `dataset_key`, `dataset_version`, `asset_key`, `asset_role`;
- `property_code`, `statistic_code`, `depth_top_cm`, `depth_bottom_cm`;
- `native_crs`, `pixel_size_x`, `pixel_size_y`, `width`, `height`, `nodata_value`, `scale_factor`, `offset_value`, `unit`;
- `source_uri`, `object_uri`, `sha256`, `byte_size`, `media_type`;
- `coverage_geojson`, `acquired_at`, `published_at`, `processed_at`;
- `evidence_status`, `qa_status`, `qa_report`, `processing_version`, `metadata`;
- `supersedes_asset_id` and uniqueness on the immutable source/version/property/depth/statistic/checksum identity.

Use a private schema/table with RLS enabled and no direct anon/authenticated grants. Access object storage through signed URLs or controlled API authorization; never make the raw bucket public merely to simplify raster delivery. Use service-role access only in backend workers.

## 7. API contract

Planned endpoints (not implemented by this document):

- `GET /api/v1/soil/coverage?bbox=...` — declared coverage, resolution and data freshness.
- `GET /api/v1/soil/layers?property=&depth_top_cm=&depth_bottom_cm=&statistic=` — available layers and provenance.
- `POST /api/v1/soil/zonal-summary` — authorized point/polygon summary; returns statistics, pixel count, coverage fraction, depth, native resolution, uncertainty and evidence class.
- `GET /api/v1/soil/assets/{asset_id}` — metadata and authorized access URL.
- Internal ingestion endpoints remain separate from farmer-facing APIs.

Responses must include `evidence_status= mapped_estimate`, `method= digital_soil_mapping`, source/version, native spatial support, depth interval, quantile/statistic, nodata coverage and limitation statement.

## 8. Test strategy

Unit tests:
- source manifest parsing and deterministic planning;
- scale/offset and unit conversion;
- CRS/transform/pixel-size validation;
- nodata and range checks;
- quantile ordering;
- texture closure;
- checksum mismatch and truncated/corrupt raster rejection;
- duplicate source/version idempotency;
- immutable object key behavior;
- polygon summaries with partial/no coverage.

Integration tests:
- download a small official Nigeria AOI subset for one property/depth/statistic;
- run GDAL inspection and QA;
- publish to staging object storage;
- read back and verify SHA-256;
- register metadata and retrieve it through the authorized API;
- rerun identical manifest and verify no duplicate assets;
- ingest a changed source version and verify supersession rather than overwrite.

## 9. Explicit non-goals and release gates

- No SoilGrids REST API dependency while ISRIC reports it paused.
- No farm-level fertilizer recommendation or contamination/remediation clearance from SoilGrids alone.
- No production rollout before staging data QA and access-control tests.
- No global coverage claim based solely on the existence of global source rasters.
- No use of a raster prediction as a substitute for a soil laboratory result.

## References

- ISRIC SoilGrids documentation: https://docs.isric.org/globaldata/soilgrids/
- ISRIC WebDAV distribution guide: https://docs.isric.org/globaldata/soilgrids/WebDav.html
- ISRIC SoilGrids access and licensing FAQ: https://docs.isric.org/globaldata/soilgrids/SoilGrids_faqs_02.html
- ISRIC FAQ on intended spatial use: https://docs.isric.org/globaldata/soilgrids/SoilGrids_faqs_04.html
- ISRIC layer units, depth intervals and quantiles: https://docs.isric.org/globaldata/soilgrids/SoilGrids_faqs_01.html
