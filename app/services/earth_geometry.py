"""Canonical geospatial primitives shared by GAIA Earth Intelligence engines.

This module deliberately validates GeoJSON without silently repairing geometry.
Invalid boundaries must be corrected at source rather than altered invisibly.
"""
from __future__ import annotations

import math
from typing import Any


class GeometryValidationError(ValueError):
    pass


def _position(value: Any) -> tuple[float, float]:
    if not isinstance(value, (list, tuple)) or len(value) < 2:
        raise GeometryValidationError("Each coordinate must contain longitude and latitude.")
    lon, lat = value[0], value[1]
    if isinstance(lon, bool) or isinstance(lat, bool):
        raise GeometryValidationError("Boolean values are not valid coordinates.")
    try:
        lon, lat = float(lon), float(lat)
    except (TypeError, ValueError):
        raise GeometryValidationError("Coordinates must be numeric.")
    if not math.isfinite(lon) or not math.isfinite(lat):
        raise GeometryValidationError("Coordinates must be finite.")
    if not -180 <= lon <= 180 or not -90 <= lat <= 90:
        raise GeometryValidationError("Coordinate is outside WGS84 longitude/latitude bounds.")
    return lon, lat


def _ring_area_m2(ring: list[tuple[float, float]]) -> float:
    # Spherical Chamberlain-Duquette approximation; suitable for validation
    # and indicative area only. Authoritative area should use an equal-area CRS.
    radius = 6371008.8
    total = 0.0
    for index, (lon1, lat1) in enumerate(ring[:-1]):
        lon2, lat2 = ring[index + 1]
        total += math.radians(lon2 - lon1) * (
            2 + math.sin(math.radians(lat1)) + math.sin(math.radians(lat2))
        )
    return abs(total * radius * radius / 2.0)


def validate_polygon_geometry(geometry: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(geometry, dict) or geometry.get("type") != "Polygon":
        raise GeometryValidationError("A GeoJSON Polygon is required.")
    coordinates = geometry.get("coordinates")
    if not isinstance(coordinates, list) or not coordinates:
        raise GeometryValidationError("Polygon must contain at least one linear ring.")

    total_area = 0.0
    vertex_count = 0
    for ring_index, raw_ring in enumerate(coordinates):
        if not isinstance(raw_ring, list) or len(raw_ring) < 4:
            raise GeometryValidationError("Each linear ring must contain at least four positions.")
        ring = [_position(item) for item in raw_ring]
        vertex_count += len(ring) - 1
        if ring[0] != ring[-1]:
            raise GeometryValidationError("Every linear ring must be closed (first and last positions equal).")
        if len(set(ring[:-1])) < 3:
            raise GeometryValidationError("Each ring must contain at least three distinct vertices.")
        area = _ring_area_m2(ring)
        if area <= 0.01:
            raise GeometryValidationError("Polygon ring has zero or negligible area.")
        total_area += area if ring_index == 0 else -area

    if total_area <= 0:
        raise GeometryValidationError("Polygon holes consume the exterior area.")
    return {
        "valid": True,
        "geometry_type": "Polygon",
        "ring_count": len(coordinates),
        "vertex_count": vertex_count,
        "approximate_area_m2": round(total_area, 2),
        "area_method": "spherical_approximation_non_authoritative",
        "crs": "OGC:CRS84",
    }
