# CLIMATE-3 production forecast ingestion

## Runtime
Run `python scripts/ingest_ecmwf_forecasts.py` as a private Render Cron Job using `Dockerfile.climate-worker` and `requirements-climate-worker.txt`. Keep the ECMWF decoder out of the GAIA API web-service image.
Required environment variables:
- `SUPABASE_URL`
- `SUPABASE_SERVICE_KEY`

The worker does not expose a public ingestion endpoint and does not require a
second shared HTTP credential. Keep the service-role key only in Render's
encrypted environment configuration.

## Schedule
Run at 02:30 and 14:30 UTC daily for the 00 and 12 UTC IFS cycles. This gives
a buffer after the real-time dissemination schedule while using the earlier
0.25° product rather than waiting for the later 0.1° release.

Cron expression: `30 2,14 * * *` (UTC).

Render Cron Job configuration: Dockerfile path `Dockerfile.climate-worker`; no
public HTTP port; set only the two required Supabase environment variables.

## Processing contract
- IFS operational deterministic forecast, 0.25° grid.
- Forecast leads: 24-hour intervals from 24 to 240 hours.
- GRIB2 parameters: 2t, 2d, tp, 10u, 10v, ssrd.
- GAIA variables: T2M (°C), TP (mm per interval), RH2M (%) derived from 2t/2d, WS10M (m/s),
  SSRD (kWh/m² per interval).
- Total precipitation and solar radiation are cumulative from the forecast
  cycle; the worker differences successive cumulative fields to store interval
  amounts. Temperature, derived humidity and wind are instantaneous valid-time values. Relative humidity is derived from 2-m temperature and dewpoint using the Magnus-Tetens saturation-vapour-pressure ratio; it is not a directly retrieved ECMWF 2-m RH field.
- Each record preserves issue time, valid interval, lead time, model, grid
  resolution, nearest gridpoint and sampling distance.
- Forecasts are explicitly marked as model predictions and remain
  `unreviewed` until downstream quality checks.
- The worker fails if there are no registered production climate locations,
  if the download is empty, or if no records are persisted.

## Operational safeguards
- One GRIB2 bundle is downloaded per run and reused for all registered points.
- Maximum 500 climate locations and 750 MB downloaded bundle.
- The worker does not create locations. Register approved locations through
  the climate location registration workflow before enabling the Cron Job.
- No staging project is used.

## Required public attribution

Forecast responses and any GAIA screen/report that redistributes these fields
must display an ECMWF attribution, link to the source and CC BY 4.0 licence,
identify GAIA's transformations, and include the ECMWF disclaimer. Use the
source registry metadata as the canonical text. The required elements are:

- ECMWF IFS Forecast data, accessed from ECMWF Open Data.
- Copyright © 2027 European Centre for Medium-Range Weather Forecasts (ECMWF).
- Source: https://data.ecmwf.int/forecasts/
- Licensed under CC BY 4.0: https://creativecommons.org/licenses/by/4.0/
- State that GAIA decoded GRIB2, sampled nearest grid points, converted units,
  derived 2-m relative humidity from temperature/dewpoint, and differenced cumulative precipitation/solar fields into intervals.
- Disclaimer: ECMWF does not accept liability for errors, omissions,
  availability, loss or damage arising from use of the data.
