begin;
update env_intel.source_registry
set metadata=metadata || jsonb_build_object(
 'service_notice',
 'This service is based on data and products of the European Centre for Medium-Range Weather Forecasts (ECMWF).',
 'attribution',
 'ECMWF IFS Forecast data, accessed from ECMWF Open Data, © European Centre for Medium-Range Weather Forecasts (ECMWF), 2027. Licensed under CC BY 4.0. Adapted for GAIA; GRIB2 fields are nearest-gridpoint sampled, units converted, 2-m relative humidity derived from 2-m temperature and dewpoint, and cumulative precipitation/solar radiation differenced into intervals.'
)
where source_key='ecmwf_ifs_open_data_v1';
commit;