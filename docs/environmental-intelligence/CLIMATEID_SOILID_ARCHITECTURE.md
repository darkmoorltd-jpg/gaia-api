# GAIA ClimateID + SoilID — Agricultural Environmental Intelligence Architecture

**Status:** Architecture baseline v1.0  
**Owner:** Darkmoor / GAIA  
**Scope:** Option A — agricultural infrastructure serving GAIA's six intelligence domains.  
**Implementation home:** `darkmoorltd-jpg/gaia-api` (existing FastAPI service), with Supabase PostgreSQL/PostGIS as the operational system of record.  
**Non-goal:** This is not a standalone global environmental SaaS or a claim of globally complete environmental coverage.

## 1. Mission and boundaries

ClimateID and SoilID are independent specialist intelligence services inside GAIA. They share platform infrastructure and expose versioned APIs to the GAIA Brain and six domains:

1. Agriculture (crop and soil)
2. Veterinary
3. Aquaculture
4. Climate
5. Agronomy
6. Agricultural economics

ClimateID characterizes atmospheric and hydroclimatic conditions across space and time. SoilID characterizes soil units, profiles, horizons, samples, laboratory measurements and derived soil properties. Neither service may silently convert a modelled estimate into a measured fact.

The first operational geography is Nigeria. The data model must be geographically extensible, but no country is considered covered merely because a coordinate can be queried.

## 2. Core design principles

- **Evidence before AI:** deterministic calculations and validated source data produce numeric results; LLMs may explain results, not invent measurements or perform unvalidated forecasting.
- **Measured vs modelled:** every value carries an observation method, source, timestamp/period, units, spatial support, depth where applicable, quality state and uncertainty where available.
- **Space and time are first-class:** a farm is a polygon, not a point; climate varies by time; soil varies within farms and by depth.
- **Persistent identities:** ClimateID identifies a climate assessment/grid-location context and versioned profile; SoilID identifies a soil site/profile/soil mapping unit. IDs are not claims of homogeneity.
- **Provenance:** raw source records, transformations, model versions and processing runs remain traceable.
- **Abstention:** insufficient, stale, conflicting or low-quality evidence returns an explicit unavailable/low-confidence state.
- **Domain separation:** ClimateID and SoilID own their specialist logic and records; GAIA Brain orchestrates and combines outputs.
- **Security:** farmer-linked records are private by default; public reference datasets are separately classified. Never expose service credentials in mobile clients.

## 3. Logical architecture

```text
GAIA MOBILE / AGENT / MINISTRY / PARTNER APIs
                    |
              GAIA API (FastAPI)
                    |
       AUTHN / AUTHZ / RATE LIMIT / AUDIT
                    |
               GAIA BRAIN
                    |
       ENVIRONMENTAL CONTEXT CONTRACT
             /             \
        CLIMATEID          SOILID
     climate service    soil service
       |    |    |       |   |    |
    ingest models     ingest lab/sensor
    validate forecast validate classify
       \    |    /       \  |   /
       EVIDENCE + PROVENANCE REGISTRY
                    |
       ENVIRONMENTAL FUSION (rules first)
                    |
      domain-specific context/advisories
                    |
  Crop | Veterinary | Aquaculture | Climate
       | Agronomy | Agricultural Economics
```

Shared platform capabilities: authentication, authorization, geospatial utilities, source registry, ingestion job orchestration, object storage, audit, observability, model registry and API versioning. Specialist engines remain separately deployable modules within the existing `gaia-api` until scale or team boundaries justify service extraction.

## 4. ClimateID bounded context

### Initial capabilities
- Coordinate/farm-polygon resolution and spatial coverage assessment.
- Current conditions where an authoritative or validated feed exists.
- Historical daily/monthly climate observations and climatological normals.
- Rainfall, temperature, humidity, wind and solar-radiation context.
- Crop-stage-specific heat, rainfall and water-stress indicators.
- Planting-window and irrigation-support calculations.
- Drought, flood and heat exposure indicators, with explicit methodology and limitations.
- Seasonal outlooks only when a qualified forecast source/model is available.

### Climate data contract
Every observation or estimate must include:
- variable code and value;
- canonical unit;
- observed/valid time and ingestion time;
- geometry/grid identifier and spatial resolution;
- source and source dataset version;
- method: station, satellite, reanalysis, forecast, interpolation or model;
- quality flags and missing-data state;
- uncertainty/confidence where supplied or calculated;
- processing and model version.

Forecasts additionally include issue time, valid interval, lead time, ensemble/statistical metadata where available, and forecast horizon. Never label climatology as a forecast.

## 5. SoilID bounded context

### Initial capabilities
- Farm polygon intersection with available soil mapping products.
- Soil-site and soil-profile registry.
- Depth-resolved soil horizons and sample collection events.
- Laboratory result ingestion with units, method, lab identity and QA metadata.
- Soil texture/classification where evidence supports it.
- pH, organic carbon, N, P, K, electrical conductivity, bulk density, moisture and other analytes when measured or sourced.
- Soil fertility and crop suitability assessments using explicit crop requirements and versioned rules.
- Soil degradation, salinity, erosion and contamination indicators only where supported by evidence.
- Soil change tracking from repeat samples and comparable methods.

### Soil data contract
Each result must identify the soil site/profile, horizon or depth interval, analyte/property, value, unit, analytical method, sample date, lab/source, quality status and provenance. Do not average different horizons into a single farm-wide truth. Distinguish lab-measured, sensor-observed, mapped estimate and model-derived properties.

## 6. Environmental Fusion contract

Fusion combines climate and soil evidence for a specified farm/field, crop or animal/aquaculture context, location, time window and production stage. It must return:
- input evidence IDs and versions;
- spatial and temporal coverage;
- rules/model versions;
- derived indicators and their units;
- recommendation or risk result;
- uncertainty and missing evidence;
- explanation of limiting factors;
- created-at timestamp and reproducibility metadata.

Initial fusion use cases:
- crop suitability and planting-window support;
- crop-stage water and heat stress context;
- irrigation scheduling support;
- soil fertility recommendations contextualized by rainfall and temperature;
- livestock heat-stress context;
- aquaculture climate/water-temperature risk context (water quality remains AquacultureID's authority);
- climate/soil risk variables for agricultural economics.

Fusion must not prescribe pesticide, veterinary treatment, aquaculture treatment or financial products. It supplies evidence and risk context to the responsible specialist domain.

## 7. Data platform

- **Operational records:** Supabase PostgreSQL.
- **Spatial operations:** PostGIS (verify extension is installed before spatial migrations; the inspected staging project currently reports PostGIS as available but not installed).
- **Large raster/time-series assets:** object storage with immutable source objects and metadata/catalogue records; do not store large raster blobs in relational rows.
- **Geospatial interchange:** Cloud-Optimized GeoTIFF, STAC metadata and GeoParquet where appropriate.
- **Processing:** Python workers; idempotent ingestion jobs; retry/dead-letter handling.
- **API:** FastAPI, versioned routes under `/api/v1/climate/*`, `/api/v1/soil/*`, and `/api/v1/environment/*`.
- **AI:** specialist deterministic/statistical models first; GAIA Brain/LLM layer explains evidence-backed results only.

## 8. API surface (initial contract)

Climate:
- `GET /api/v1/climate/resolve?lat=&lon=&at=`
- `GET /api/v1/climate/profile/{climate_id}`
- `GET /api/v1/climate/observations`
- `GET /api/v1/climate/forecast`
- `POST /api/v1/climate/farm-assessment`

Soil:
- `POST /api/v1/soil/resolve` (coordinate or farm polygon)
- `GET /api/v1/soil/sites/{soil_id}`
- `GET /api/v1/soil/profiles/{profile_id}`
- `POST /api/v1/soil/samples`
- `POST /api/v1/soil/laboratory-results`
- `POST /api/v1/soil/assessments`

Fusion:
- `POST /api/v1/environment/assessments`
- `GET /api/v1/environment/assessments/{assessment_id}`

All endpoints require explicit auth policy, schema validation, pagination where applicable, request correlation IDs and audit logging. Ingestion/admin endpoints are not farmer-facing.

## 9. First release boundary (Nigeria-first)

V1 is not a promise to forecast every Nigerian farm. It is a reliable evidence-backed baseline:
1. Resolve farm coordinates/polygons and report available coverage.
2. Ingest a small, documented set of authoritative climate datasets.
3. Ingest available soil mapping data as modelled/mapped estimates.
4. Support field soil samples and laboratory results as measured evidence.
5. Produce a basic climate profile, soil profile and transparent crop-context assessment.
6. Start with maize, rice, cassava, soybean, sorghum and tomato; crop requirements must be sourced and versioned.
7. Show missing coverage and uncertainty instead of fabricating values.

## 10. Quality, security and governance gates

- Source registry records publisher, licence, access method, update cadence, spatial/temporal resolution and permitted use.
- Every ingestion run is idempotent and records source checksum/version, timestamps, row counts and failures.
- Validate units, coordinate reference systems, ranges, temporal continuity, duplicates and spatial validity.
- Keep raw source data immutable; derived data is reproducible from raw inputs plus code/model versions.
- Use least-privilege roles and RLS for exposed tables. Private service schemas must not be exposed through the Data API.
- Farmer/farm access is tenant- and ownership-scoped; never assume authenticated means authorized.
- Maintain audit logs for manual corrections, lab uploads, expert review and model releases.
- No model or source is marked validated without an explicit review record and acceptance criteria.

## 11. Delivery sequence

**Milestone 0 — Architecture and environment audit**
- Confirm active backend structure, existing auth conventions and staging/production separation.
- Inventory current tables, RLS, PostGIS status, storage and worker infrastructure.
- Freeze canonical IDs, units, provenance and evidence-state contracts.

**Milestone 1 — Data foundation**
- Add isolated `env_intel` database schema and versioned migrations in staging.
- Add source registry, ingestion runs, climate location/observation records, soil sites/profiles/horizons/samples/lab results.
- Add indexes, constraints, least-privilege grants and RLS/security tests.

**Milestone 2 — Read-only APIs**
- Add resolve/profile/observation endpoints.
- Add deterministic contract tests and API documentation.

**Milestone 3 — Nigeria data ingestion**
- Add one climate source and one soil mapping source after licence, coverage, resolution and update cadence are verified.
- Add laboratory-result import workflow.

**Milestone 4 — Fusion V1**
- Add transparent crop-context assessments for the initial crop set.
- Integrate results into GAIA Brain and the six domains through a stable contract.

**Milestone 5 — Monitoring and expansion**
- Add scheduled refresh, data-quality dashboards, drift/coverage monitoring, more sources and validated models.

## 12. Definition of done

A feature is not complete because a table exists or an AI response looks plausible. It is complete only when:
- migrations are reproducible;
- authorization tests prove allowed and denied access;
- API contract tests pass;
- source and method provenance are present;
- measured and modelled values are distinguishable;
- missing data and uncertainty are explicit;
- outputs are reproducible and versioned;
- staging deployment is verified before production rollout.
