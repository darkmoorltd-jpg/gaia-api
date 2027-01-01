begin;
update env_intel.source_registry
set metadata = metadata || jsonb_build_object(
  'attribution',
  'ECMWF IFS Forecast data, accessed from ECMWF Open Data, © European Centre for Medium-Range Weather Forecasts (ECMWF), 2027. Licensed under CC BY 4.0. Adapted for GAIA; forecast fields are converted to GAIA units and sampled at registered climate points.',
  'copyright_notice',
  'Copyright © 2027 European Centre for Medium-Range Weather Forecasts (ECMWF).',
  'source_notice',
  'Source: ECMWF Open Data, https://data.ecmwf.int/forecasts/',
  'licence_notice',
  'This data is published under Creative Commons Attribution 4.0 International (CC BY 4.0): https://creativecommons.org/licenses/by/4.0/',
  'disclaimer',
  'ECMWF does not accept any liability whatsoever for any error or omission in the data, their availability, or for any loss or damage arising from their use.',
  'modification_notice',
  'Original GRIB2 fields are decoded, nearest-gridpoint sampled, converted to GAIA standard units, and precipitation/solar accumulations are differenced into intervals.',
  'attribution_reference',
  'https://apps.ecmwf.int/datasets/licences/general/'
)
where source_key='ecmwf_ifs_open_data_v1';
update env_intel.source_registry
set permitted_use='Commercial use and redistribution permitted under CC BY 4.0 with prominent ECMWF attribution, copyright and licence notices, disclaimer, source link, and disclosure of GAIA modifications.'
where source_key='ecmwf_ifs_open_data_v1';
commit;