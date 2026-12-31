-- SoilID immutable raster asset catalogue.
-- Raster bytes remain in private object storage; this table stores provenance and QA metadata.
create table if not exists env_intel.soil_raster_assets (
    id uuid primary key default gen_random_uuid(),
    source_id uuid not null references env_intel.source_registry(id),
    ingestion_run_id uuid references env_intel.ingestion_runs(id),
    dataset_key text not null,
    dataset_version text not null,
    asset_key text not null,
    asset_role text not null default 'source',
    property_code text not null,
    statistic_code text not null,
    depth_top_cm numeric not null check (depth_top_cm >= 0),
    depth_bottom_cm numeric not null check (depth_bottom_cm > depth_top_cm),
    native_crs text not null,
    pixel_size_x numeric not null check (pixel_size_x > 0),
    pixel_size_y numeric not null check (pixel_size_y > 0),
    raster_width integer not null check (raster_width > 0),
    raster_height integer not null check (raster_height > 0),
    nodata_value text,
    scale_factor numeric not null default 1,
    offset_value numeric not null default 0,
    unit text not null,
    source_uri text not null,
    object_uri text not null,
    sha256 text not null check (sha256 ~ '^[a-f0-9]{64}$'),
    byte_size bigint not null check (byte_size > 0),
    media_type text not null default 'image/tiff; application=geotiff',
    coverage_geojson jsonb not null default '{}'::jsonb check (jsonb_typeof(coverage_geojson) = 'object'),
    acquired_at timestamptz,
    published_at timestamptz,
    processed_at timestamptz,
    evidence_status text not null default 'mapped_estimate'
      check (evidence_status in ('mapped_estimate','modelled','measured','deprecated')),
    qa_status text not null default 'pending'
      check (qa_status in ('pending','passed','partial','failed','quarantined')),
    qa_report jsonb not null default '{}'::jsonb check (jsonb_typeof(qa_report) = 'object'),
    processing_version text not null,
    metadata jsonb not null default '{}'::jsonb check (jsonb_typeof(metadata) = 'object'),
    supersedes_asset_id uuid references env_intel.soil_raster_assets(id),
    created_at timestamptz not null default now(),
    unique (dataset_key, dataset_version, asset_key, property_code, statistic_code,
            depth_top_cm, depth_bottom_cm, sha256)
);

create index if not exists soil_raster_assets_property_depth_idx
  on env_intel.soil_raster_assets(property_code, depth_top_cm, depth_bottom_cm, statistic_code);
create index if not exists soil_raster_assets_source_version_idx
  on env_intel.soil_raster_assets(source_id, dataset_key, dataset_version);
create index if not exists soil_raster_assets_qa_status_idx
  on env_intel.soil_raster_assets(qa_status, evidence_status);
create index if not exists soil_raster_assets_coverage_gin_idx
  on env_intel.soil_raster_assets using gin(coverage_geojson);

alter table env_intel.soil_raster_assets enable row level security;
revoke all on env_intel.soil_raster_assets from public, anon, authenticated;
grant all on env_intel.soil_raster_assets to service_role;
