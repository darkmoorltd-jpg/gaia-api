"""Plot-level screening against an explicitly supplied JRC GFC2020 raster tile.

This module performs pixel-class aggregation only. It deliberately requires the
caller to provide the authoritative forest class values from the dataset's
metadata; it never guesses a class code and never emits an EUDR verdict.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import rasterio
from rasterio.mask import mask
from rasterio.warp import transform_geom

from app.services.earth_geometry import validate_polygon_geometry


class ForestBaselineError(ValueError):
    """Raised when a baseline raster or parcel cannot be analysed safely."""


def _canonical_geometry_hash(geometry: dict[str, Any]) -> str:
    payload = json.dumps(geometry, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def analyse_forest_baseline(
    raster_path: str | Path,
    geometry: dict[str, Any],
    *,
    forest_values: Iterable[int],
    source_name: str,
    source_version: str,
    source_checksum: str,
) -> dict[str, Any]:
    """Summarise forest/non-forest/nodata pixels inside one WGS84 GeoJSON Polygon.

    Area figures are explicitly approximate: the validated spherical parcel
    area is apportioned by classified pixel counts. Use an equal-area,
    independently validated area workflow for legally material measurements.
    """
    validation = validate_polygon_geometry(geometry)
    values = {int(value) for value in forest_values}
    if not values:
        raise ForestBaselineError("At least one documented forest class value is required.")
    if not source_name.strip() or not source_version.strip() or not source_checksum.strip():
        raise ForestBaselineError("Source name, version and checksum are required for provenance.")

    path = Path(raster_path)
    if not path.is_file():
        raise ForestBaselineError("Baseline raster file is not available locally.")

    try:
        with rasterio.open(path) as dataset:
            if dataset.count < 1 or dataset.crs is None:
                raise ForestBaselineError("Raster must contain a band and a declared CRS.")
            projected_geometry = transform_geom(
                "OGC:CRS84", dataset.crs, geometry, precision=12
            )
            try:
                band, _ = mask(
                    dataset, [projected_geometry], indexes=1, crop=True,
                    all_touched=False, filled=False,
                )
            except ValueError as exc:
                raise ForestBaselineError("Parcel does not intersect the baseline raster.") from exc

            pixels = band[0]
            inside = pixels.compressed()
            inside_count = int(pixels.size)
            valid_count = int(inside.size)
            nodata_count = inside_count - valid_count
            if valid_count == 0:
                return {
                    "status": "NO_VALID_DATA",
                    "source": {"name": source_name, "version": source_version, "checksum": source_checksum},
                    "polygon_sha256": _canonical_geometry_hash(geometry),
                    "inside_pixel_count": inside_count,
                    "valid_pixel_count": 0,
                    "nodata_pixel_count": nodata_count,
                    "forest_pixel_count": 0,
                    "non_forest_pixel_count": 0,
                    "valid_pixel_coverage_pct": 0.0,
                    "forest_area_ha_estimate": None,
                    "parcel_area_ha_estimate": round(validation["approximate_area_m2"] / 10000, 4),
                    "area_method": "spherical_parcel_area_apportioned_by_pixel_counts",
                    "legal_status": "NOT_ASSESSED",
                }

            forest_count = int(np.isin(inside, list(values)).sum())
            non_forest_count = valid_count - forest_count
            parcel_area_m2 = float(validation["approximate_area_m2"])
            forest_area_m2 = parcel_area_m2 * forest_count / valid_count
            coverage = valid_count / inside_count * 100 if inside_count else 0.0

            return {
                "status": "SCREENED" if coverage >= 95 else "INCOMPLETE_COVERAGE",
                "source": {"name": source_name, "version": source_version, "checksum": source_checksum},
                "polygon_sha256": _canonical_geometry_hash(geometry),
                "inside_pixel_count": inside_count,
                "valid_pixel_count": valid_count,
                "nodata_pixel_count": nodata_count,
                "forest_pixel_count": forest_count,
                "non_forest_pixel_count": non_forest_count,
                "valid_pixel_coverage_pct": round(coverage, 3),
                "forest_pixel_share_pct": round(forest_count / valid_count * 100, 3),
                "forest_area_ha_estimate": round(forest_area_m2 / 10000, 4),
                "parcel_area_ha_estimate": round(parcel_area_m2 / 10000, 4),
                "area_method": "spherical_parcel_area_apportioned_by_pixel_counts",
                "legal_status": "NOT_ASSESSED",
            }
    except ForestBaselineError:
        raise
    except (OSError, rasterio.errors.RasterioError) as exc:
        raise ForestBaselineError(f"Unable to read baseline raster: {exc}") from exc
