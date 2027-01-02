"""Plot-level screening against an explicitly supplied JRC GFC2020 raster tile.

This module performs pixel-class aggregation only. It deliberately requires the
caller to provide the authoritative forest class values from the dataset's
metadata; it never guesses a class code and never emits an EUDR verdict.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import rasterio
from rasterio.mask import mask
from rasterio.warp import transform_bounds, transform_geom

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
    non_forest_values: Iterable[int],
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
    raw_forest_values = list(forest_values)
    raw_non_forest_values = list(non_forest_values)
    raw_values = raw_forest_values + raw_non_forest_values
    if (not raw_forest_values or not raw_non_forest_values
            or any(isinstance(value, bool) for value in raw_values)):
        raise ForestBaselineError(
            "Documented integer forest and non-forest class values are both required."
        )
    try:
        values = {int(value) for value in raw_forest_values}
        non_forest = {int(value) for value in raw_non_forest_values}
    except (TypeError, ValueError, OverflowError) as exc:
        raise ForestBaselineError("Raster class values must be integers.") from exc
    if any(float(value) != int(value) for value in raw_values):
        raise ForestBaselineError("Raster class values must be integers.")
    if values.intersection(non_forest):
        raise ForestBaselineError("Forest and non-forest class values must be disjoint.")
    if not isinstance(source_name, str) or not source_name.strip():
        raise ForestBaselineError("A source name is required for provenance.")
    if not isinstance(source_version, str) or not source_version.strip():
        raise ForestBaselineError("A source version is required for provenance.")
    if not isinstance(source_checksum, str) or not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", source_checksum):
        raise ForestBaselineError("A verified sha256:<64-hex> source checksum is required.")

    path = Path(raster_path)
    if not path.is_file():
        raise ForestBaselineError("Baseline raster file is not available locally.")

    digest = hashlib.sha256()
    try:
        with path.open("rb") as source_file:
            for chunk in iter(lambda: source_file.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError as exc:
        raise ForestBaselineError(f"Unable to checksum baseline raster: {exc}") from exc
    actual_checksum = digest.hexdigest()
    if source_checksum.removeprefix("sha256:").lower() != actual_checksum:
        raise ForestBaselineError("Provided source checksum does not match the raster file.")

    try:
        with rasterio.open(path) as dataset:
            if dataset.count < 1 or dataset.crs is None:
                raise ForestBaselineError("Raster must contain a band and a declared CRS.")
            projected_geometry = transform_geom(
                "OGC:CRS84", dataset.crs, geometry, precision=12
            )
            exterior = geometry["coordinates"][0]
            west = min(float(position[0]) for position in exterior)
            south = min(float(position[1]) for position in exterior)
            east = max(float(position[0]) for position in exterior)
            north = max(float(position[1]) for position in exterior)
            parcel_bounds = transform_bounds(
                "OGC:CRS84", dataset.crs, west, south, east, north, densify_pts=21
            )
            raster_bounds = dataset.bounds
            tolerance = 1e-9
            if (
                parcel_bounds[0] < raster_bounds.left - tolerance
                or parcel_bounds[1] < raster_bounds.bottom - tolerance
                or parcel_bounds[2] > raster_bounds.right + tolerance
                or parcel_bounds[3] > raster_bounds.top + tolerance
            ):
                raise ForestBaselineError(
                    "Raster tile does not fully cover the parcel; intersecting tiles must be mosaicked."
                )
            try:
                band, out_transform = mask(
                    dataset, [projected_geometry], indexes=1, crop=True,
                    all_touched=False, filled=False,
                )
            except ValueError as exc:
                raise ForestBaselineError("Parcel does not intersect the baseline raster.") from exc

            from rasterio.features import geometry_mask

            pixels = band if band.ndim == 2 else band[0]
            inside_mask = geometry_mask(
                [projected_geometry], out_shape=pixels.shape,
                transform=out_transform, invert=True, all_touched=False,
            )
            valid_mask = inside_mask & ~np.ma.getmaskarray(pixels)
            inside_count = int(inside_mask.sum())
            valid_count = int(valid_mask.sum())
            nodata_count = inside_count - valid_count
            inside = pixels.data[valid_mask]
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
                    "unclassified_pixel_count": 0,
                    "valid_pixel_coverage_pct": 0.0,
                    "forest_area_ha_estimate": None,
                    "parcel_area_ha_estimate": round(validation["approximate_area_m2"] / 10000, 4),
                    "area_method": "spherical_parcel_area_apportioned_by_pixel_counts",
                    "legal_status": "NOT_ASSESSED",
                }

            forest_count = int(np.isin(inside, list(values)).sum())
            non_forest_count = int(np.isin(inside, list(non_forest)).sum())
            unclassified_count = valid_count - forest_count - non_forest_count
            parcel_area_m2 = float(validation["approximate_area_m2"])
            coverage = valid_count / inside_count * 100 if inside_count else 0.0
            # Do not extrapolate through NoData or undocumented classes.
            complete_classification = coverage >= 99.999 and unclassified_count == 0
            forest_area_m2 = (
                parcel_area_m2 * forest_count / valid_count
                if complete_classification and valid_count else None
            )
            status = (
                "INCOMPLETE_COVERAGE" if coverage < 99.999
                else "UNCLASSIFIED_VALUES" if unclassified_count
                else "SCREENED"
            )

            return {
                "status": status,
                "source": {"name": source_name, "version": source_version, "checksum": source_checksum},
                "polygon_sha256": _canonical_geometry_hash(geometry),
                "inside_pixel_count": inside_count,
                "valid_pixel_count": valid_count,
                "nodata_pixel_count": nodata_count,
                "forest_pixel_count": forest_count,
                "non_forest_pixel_count": non_forest_count,
                "unclassified_pixel_count": unclassified_count,
                "documented_forest_values": sorted(values),
                "documented_non_forest_values": sorted(non_forest),
                "valid_pixel_coverage_pct": round(coverage, 3),
                "forest_pixel_share_pct": round(forest_count / valid_count * 100, 3),
                "forest_area_ha_estimate": (
                    round(forest_area_m2 / 10000, 4)
                    if forest_area_m2 is not None else None
                ),
                "parcel_area_ha_estimate": round(parcel_area_m2 / 10000, 4),
                "area_method": "spherical_parcel_area_apportioned_by_pixel_counts",
                "legal_status": "NOT_ASSESSED",
            }
    except ForestBaselineError:
        raise
    except (OSError, rasterio.errors.RasterioError) as exc:
        raise ForestBaselineError(f"Unable to read baseline raster: {exc}") from exc
