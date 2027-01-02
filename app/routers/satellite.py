# app/routers/satellite.py
# Sentinel Hub proxy: tile image + numeric NDVI + timeseries
import os
import time
import base64
import logging
import httpx
from fastapi import APIRouter, HTTPException, Query, Header
from fastapi.responses import Response

log = logging.getLogger('gaia.satellite')
router = APIRouter()

# Prefer the user's existing Render Copernicus credentials; retain legacy aliases.
CLIENT_ID = os.environ.get("COPERNICUS_CLIENT_ID") or os.environ.get("SENTINEL_CLIENT_ID", "")
CLIENT_SECRET = os.environ.get("COPERNICUS_CLIENT_SECRET") or os.environ.get("SENTINEL_CLIENT_SECRET", "")
INSTANCE_ID = os.environ.get("SENTINEL_INSTANCE_ID", "")

TOKEN_URL = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
PROCESS_URL = "https://sh.dataspace.copernicus.eu/api/v1/process"
STATS_URL = "https://sh.dataspace.copernicus.eu/api/v1/statistics"

_token_cache = {"token": None, "expires_at": 0}


async def _get_token() -> str:
    if not CLIENT_ID or not CLIENT_SECRET:
        raise HTTPException(503, "Sentinel Hub credentials are not configured.")
    now = time.time()
    if _token_cache["token"] and _token_cache["expires_at"] > now + 60:
        return _token_cache["token"]

    creds = base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode()).decode()
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(
            TOKEN_URL,
            data={"grant_type": "client_credentials"},
            headers={
                "Authorization": f"Basic {creds}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
        )
    if r.status_code != 200:
        raise HTTPException(502, "Sentinel auth failed: " + r.text[:200])
    data = r.json()
    _token_cache["token"] = data["access_token"]
    _token_cache["expires_at"] = now + data.get("expires_in", 3500)
    return _token_cache["token"]


def _evalscript(layer: str) -> str:
    """Render Sentinel-2 spectral indices as interpretable RGB heatmaps."""
    layer = layer.upper()
    if layer == "TRUE_COLOR":
        return """//VERSION=3
        function setup() { return { input: ["B04","B03","B02"], output: { bands: 3 } }; }
        function evaluatePixel(s) {
            return [s.B04/10000*3.5, s.B03/10000*3.5, s.B02/10000*3.5];
        }"""
    if layer in {"NDVI", "NDMI", "MOISTURE", "NDWI", "SAVI", "EVI"}:
        if layer == "NDVI":
            inputs = '["B04","B08"]'
            formula = '(s.B08 - s.B04) / (s.B08 + s.B04 + 0.0001)'
            thresholds = [0.6, 0.4, 0.2, 0.0]
        elif layer in {"NDMI", "MOISTURE"}:
            inputs = '["B08","B11"]'
            formula = '(s.B08 - s.B11) / (s.B08 + s.B11 + 0.0001)'
            thresholds = [0.4, 0.2, 0.0, -0.2]
        elif layer == "NDWI":
            # McFeeters NDWI: open-water signal, not vegetation moisture (NDMI).
            inputs = '["B03","B08"]'
            formula = '(s.B03 - s.B08) / (s.B03 + s.B08 + 0.0001)'
            thresholds = [0.3, 0.1, -0.1, -0.3]
        elif layer == "SAVI":
            inputs = '["B04","B08"]'
            formula = '1.5 * (s.B08 - s.B04) / (s.B08 + s.B04 + 0.5)'
            thresholds = [0.5, 0.3, 0.15, 0.0]
        else:  # EVI
            inputs = '["B02","B04","B08"]'
            formula = '2.5 * (s.B08 - s.B04) / (s.B08 + 6*s.B04 - 7.5*s.B02 + 1)'
            thresholds = [0.5, 0.3, 0.15, 0.0]
        t1, t2, t3, t4 = thresholds
        return f"""//VERSION=3
        function setup() {{
            return {{ input: [{{ bands: {inputs}, units: "REFLECTANCE" }}], output: {{ bands: 3, sampleType: "AUTO" }} }};
        }}
        function evaluatePixel(s) {{
            let value = {formula};
            if (!isFinite(value)) return [0.15, 0.15, 0.15];
            if ("{layer}" === "NDWI") {{
                if (value >= {t1}) return [0.04, 0.28, 0.85];
                if (value >= {t2}) return [0.05, 0.72, 0.88];
                if (value >= {t3}) return [0.95, 0.82, 0.18];
                if (value >= {t4}) return [0.95, 0.42, 0.12];
                return [0.42, 0.10, 0.24];
            }}
            if ("{layer}" === "NDMI" || "{layer}" === "MOISTURE") {{
                if (value >= {t1}) return [0.08, 0.32, 0.88];
                if (value >= {t2}) return [0.08, 0.72, 0.88];
                if (value >= {t3}) return [0.95, 0.82, 0.18];
                if (value >= {t4}) return [0.95, 0.42, 0.12];
                return [0.55, 0.08, 0.18];
            }}
            if (value >= {t1}) return [0.05, 0.72, 0.30];
            if (value >= {t2}) return [0.72, 0.88, 0.18];
            if (value >= {t3}) return [1.0, 0.68, 0.12];
            if (value >= {t4}) return [0.95, 0.30, 0.12];
            return [0.48, 0.12, 0.20];
        }}"""
    raise ValueError(f"Unsupported satellite layer: {layer}")


@router.get("/satellite/tile")
async def satellite_tile(
    lat: float = Query(..., ge=-85, le=85),
    lon: float = Query(..., ge=-180, le=180),
    layer: str = Query("TRUE_COLOR"),
    days: int = Query(60, ge=1, le=365),
    size: int = Query(512, ge=64, le=1024),
):
    layer = layer.upper()
    if layer not in {"TRUE_COLOR", "NDVI", "NDMI", "MOISTURE", "NDWI", "SAVI", "EVI"}:
        raise HTTPException(400, "Unsupported satellite layer.")
    token = await _get_token()
    delta = 0.003
    bbox = [lon - delta, lat - delta, lon + delta, lat + delta]
    from_dt = time.strftime("%Y-%m-%d", time.gmtime(time.time() - days * 86400))
    to_dt = time.strftime("%Y-%m-%d", time.gmtime())

    payload = {
        "input": {
            "bounds": {"bbox": bbox, "properties": {"crs": "http://www.opengis.net/def/crs/EPSG/0/4326"}},
            "data": [{
                "type": "sentinel-2-l2a",
                "dataFilter": {
                    "timeRange": {"from": from_dt + "T00:00:00Z", "to": to_dt + "T23:59:59Z"},
                    "maxCloudCoverage": 40,
                    "mosaickingOrder": "leastCC",
                },
            }],
        },
        "output": {"width": size, "height": size, "responses": [{"identifier": "default", "format": {"type": "image/png"}}]},
        "evalscript": _evalscript(layer.upper()),
    }

    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(
            PROCESS_URL,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json=payload,
        )
    if r.status_code != 200:
        raise HTTPException(502, "Sentinel process failed: " + r.text[:200])
    return Response(content=r.content, media_type="image/png",
                    headers={"Cache-Control": "public, max-age=3600"})



def _tile_bbox(z: int, x: int, y: int):
    import math
    n = 2 ** z
    west = x / n * 360.0 - 180.0
    east = (x + 1) / n * 360.0 - 180.0
    def tile_lat(row):
        value = math.pi * (1 - 2 * row / n)
        return math.degrees(math.atan(math.sinh(value)))
    north, south = tile_lat(y), tile_lat(y + 1)
    return [west, south, east, north]


def _date_range(year: int | None, date_from: str | None, date_to: str | None):
    from datetime import date
    today = date.today()
    if year is not None:
        if year < 2015 or year > today.year:
            raise HTTPException(400, "Requested imagery year is outside Sentinel-2 availability.")
        start, end = date(year, 1, 1), min(date(year, 12, 31), today)
    else:
        try:
            start = date.fromisoformat(date_from) if date_from else today.replace(month=1, day=1)
            end = date.fromisoformat(date_to) if date_to else today
        except ValueError:
            raise HTTPException(400, "Dates must use YYYY-MM-DD.")
    if start > end or end > today:
        raise HTTPException(400, "Invalid imagery date range.")
    return start.isoformat(), end.isoformat()


@router.get("/satellite/imagery-tile/{z}/{x}/{y}")
async def satellite_imagery_tile(
    z: int, x: int, y: int,
    layer: str = Query("TRUE_COLOR"),
    year: int | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    max_cloud: int = Query(80, ge=0, le=100),
):
    """Date-aware Sentinel-2 L2A XYZ tile. Year presets and explicit date ranges are supported."""
    if z < 0 or z > 18 or x < 0 or y < 0 or x >= 2 ** z or y >= 2 ** z:
        raise HTTPException(400, "Invalid XYZ tile coordinates.")
    start, end = _date_range(year, date_from, date_to)
    layer = layer.upper()
    if layer not in {"TRUE_COLOR", "NDVI"}:
        raise HTTPException(400, "Layer must be TRUE_COLOR or NDVI.")
    token = await _get_token()
    bbox = _tile_bbox(z, x, y)
    evalscript = _evalscript(layer)
    payload = {
        "input": {
            "bounds": {"bbox": bbox, "properties": {"crs": "http://www.opengis.net/def/crs/EPSG/0/4326"}},
            "data": [{"type": "sentinel-2-l2a", "dataFilter": {
                "timeRange": {"from": start + "T00:00:00Z", "to": end + "T23:59:59Z"},
                "maxCloudCoverage": max_cloud, "mosaickingOrder": "mostRecent"
            }}]
        },
        "output": {"width": 256, "height": 256, "responses": [{"identifier": "default", "format": {"type": "image/png"}}]},
        "evalscript": evalscript,
    }
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(PROCESS_URL, headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"}, json=payload)
    if response.status_code == 400 and ("no data" in response.text.lower() or "no data available" in response.text.lower()):
        raise HTTPException(404, "No Sentinel-2 imagery is available for this tile and date range.")
    if response.status_code != 200:
        log.warning("Sentinel imagery tile failed HTTP %s: %s", response.status_code, response.text[:300])
        raise HTTPException(502, f"Sentinel imagery request failed ({response.status_code}).")
    return Response(response.content, media_type="image/png", headers={"Cache-Control": "public, max-age=1800"})


@router.get("/satellite/imagery-metadata")
async def satellite_imagery_metadata(
    lat: float = Query(..., ge=-85, le=85),
    lon: float = Query(..., ge=-180, le=180),
    year: int | None = Query(None),
    date_from: str | None = Query(None),
    date_to: str | None = Query(None),
    max_cloud: int = Query(80, ge=0, le=100),
):
    """Catalog-backed scene dates and cloud-cover metadata for a farm location."""
    start, end = _date_range(year, date_from, date_to)
    token = await _get_token()
    delta = 0.01
    bbox = [lon - delta, lat - delta, lon + delta, lat + delta]
    payload = {
        "bbox": bbox,
        "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z",
        "collections": ["sentinel-2-l2a"],
        "limit": 100,
        "filter": f"eo:cloud_cover <= {max_cloud}",
        "filter-lang": "cql2-text",
    }
    # Catalog returns paginated STAC features. Fetch a bounded number of pages
    # so the UI can distinguish a complete result set from a capped one.
    features: list[dict] = []
    next_token = None
    seen_tokens: set[str] = set()
    pages_fetched = 0
    async with httpx.AsyncClient(timeout=30) as client:
        for _ in range(3):
            request_payload = dict(payload)
            if next_token is not None:
                request_payload["next"] = next_token
            response = await client.post(
                "https://sh.dataspace.copernicus.eu/catalog/v1/search",
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                json=request_payload,
            )
            if response.status_code != 200:
                log.warning("Sentinel catalog failed HTTP %s: %s", response.status_code, response.text[:300])
                raise HTTPException(502, f"Sentinel catalog search failed ({response.status_code}).")
            try:
                page = response.json()
            except ValueError:
                log.warning("Sentinel catalog returned invalid JSON.")
                raise HTTPException(502, "Sentinel catalog returned an invalid response.")
            if not isinstance(page, dict) or not isinstance(page.get("features", []), list):
                raise HTTPException(502, "Sentinel catalog returned an invalid feature collection.")
            features.extend(item for item in page.get("features", []) if isinstance(item, dict))
            pages_fetched += 1
            context = page.get("context") if isinstance(page.get("context"), dict) else {}
            candidate = context.get("next")
            if candidate is None or str(candidate) in seen_tokens:
                next_token = None
                break
            next_token = candidate
            seen_tokens.add(str(candidate))
    scenes = sorted(
        [
            {
                "date": (item.get("properties") or {}).get("datetime"),
                "cloud_pct": (item.get("properties") or {}).get("eo:cloud_cover"),
                "scene_id": item.get("id"),
            }
            for item in features
            if isinstance(item.get("properties"), dict)
        ],
        key=lambda item: item.get("date") or "",
        reverse=True,
    )
    return {
        "ok": True,
        "date_from": start,
        "date_to": end,
        "max_cloud_pct": max_cloud,
        "scene_count": len(scenes),
        "pages_fetched": pages_fetched,
        "results_truncated": next_token is not None,
        "latest_scene": scenes[0] if scenes else None,
        "scenes": scenes[:30],
        "message": None if scenes else
            "No Sentinel-2 scenes meet the cloud threshold in this date range. Try a wider date range or higher cloud limit.",
    }


def _summarize_ndvi_pixels(pixels: list[tuple[int, int, int]]) -> dict:
    """Summarize only pixels matching a known NDVI legend class.

    Unclassified pixels (including black/no-data pixels) are excluded from the
    NDVI denominator and reported separately; they must never be treated as
    zero vegetation.
    """
    total = len(pixels)
    if total <= 0:
        raise ValueError("NDVI image contains no pixels")

    red = sum(1 for p in pixels if p[0] > 130 and p[1] < 100 and p[2] < 80)
    orange = sum(1 for p in pixels if p[0] > 200 and 80 < p[1] < 150 and p[2] < 100)
    yellow = sum(1 for p in pixels if p[0] > 200 and p[1] > 180 and p[2] < 100)
    lgreen = sum(1 for p in pixels if 120 < p[0] < 200 and p[1] > 180 and p[2] < 120)
    dgreen = sum(1 for p in pixels if p[0] < 100 and p[1] > 180 and p[2] < 150)
    classified = red + orange + yellow + lgreen + dgreen
    if classified <= 0:
        raise ValueError("No classifiable NDVI pixels were returned; no vegetation score can be calculated.")

    weighted = red * 0.1 + orange * 0.3 + yellow * 0.5 + lgreen * 0.7 + dgreen * 0.9
    return {
        "ndvi": weighted / classified,
        "total_pixels": total,
        "classified_pixels": classified,
        "unclassified_pixels": total - classified,
        "valid_pixel_percentage": round(classified / total * 100, 2),
        "red": red,
        "orange": orange,
        "yellow": yellow,
        "light_green": lgreen,
        "dark_green": dgreen,
    }


@router.get("/satellite/ndvi")
async def satellite_ndvi(
    lat: float = Query(..., ge=-85, le=85),
    lon: float = Query(..., ge=-180, le=180),
    days: int = Query(30, ge=1, le=365),
    time_mode: str = Query("latest", pattern="^(latest|30d|peak)$"),
):
    """Compute NDVI from Copernicus WMTS tile via pixel counting.
    Uses the same algorithm as the mobile app for consistency."""
    import math
    from io import BytesIO
    from PIL import Image

    try:
        # Convert lat/lon to WMTS tile coords (zoom 14 = ~10m/px, good for farm)
        zoom = 14
        n = 2.0 ** zoom
        lat_rad = math.radians(lat)
        xtile = int((lon + 180.0) / 360.0 * n)
        ytile = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)

        # Time parameter
        if time_mode == "peak":
            time_param = "2024-07-01/2024-09-30"
        else:
            # Respect the requested analysis window instead of returning a
            # hard-coded multi-year composite for every "latest" request.
            window_days = 30 if time_mode == "30d" else max(1, min(int(days), 365))
            from_dt = time.strftime("%Y-%m-%d", time.gmtime(time.time() - window_days * 86400))
            to_dt = time.strftime("%Y-%m-%d", time.gmtime())
            time_param = from_dt + "/" + to_dt

        # Fetch tile from WMTS
        token = await _get_token()
        url = (
            WMTS_BASE + "?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0"
            "&LAYER=NDVI&STYLE=default&TILEMATRIXSET=PopularWebMercator256"
            "&TILEMATRIX=" + str(zoom) + "&TILEROW=" + str(ytile) + "&TILECOL=" + str(xtile) +
            "&FORMAT=image/png&TIME=" + time_param
        )

        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.get(url, headers={"Authorization": f"Bearer {token}"})

        if r.status_code != 200:
            raise HTTPException(502, "WMTS tile fetch failed: " + r.text[:200])

        # Only known legend classes contribute to NDVI. Black/no-data and
        # other unclassified pixels are reported as missing coverage, not zero.
        img = Image.open(BytesIO(r.content)).convert('RGB')
        pixels = list(img.getdata())
        try:
            pixel_summary = _summarize_ndvi_pixels(pixels)
        except ValueError as exc:
            raise HTTPException(422, str(exc))
        avg_ndvi = pixel_summary["ndvi"]

        status = (
            "healthy" if avg_ndvi >= 0.6 else
            "moderate" if avg_ndvi >= 0.4 else
            "stressed" if avg_ndvi >= 0.2 else
            "bare"
        )

        return {
            "ok": True,
            "latest": {
                "date": time.strftime("%Y-%m-%d"),
                "ndvi": round(avg_ndvi, 3),
                "ndmi": None,
            },
            "series": [],
            "status": status,
            "quality_status": "valid" if pixel_summary["unclassified_pixels"] == 0 else "partial_pixel_coverage",
            "valid_pixel_percentage": pixel_summary["valid_pixel_percentage"],
            "pixel_breakdown": pixel_summary,
        }

    except HTTPException:
        raise
    except Exception as e:
        log.exception("NDVI compute failed")
        raise HTTPException(500, "NDVI compute failed: " + str(e)[:200])



# ============================================================
# FAST WMTS endpoint (uses your pre-configured Copernicus layers)
# ============================================================
WMTS_BASE = f"https://sh.dataspace.copernicus.eu/ogc/wmts/{INSTANCE_ID}"


@router.get("/satellite/wmts")
async def satellite_wmts(
    lat: float = Query(..., ge=-85, le=85),
    lon: float = Query(..., ge=-180, le=180),
    layer: str = Query("NDVI"),
    z: int = Query(14, ge=0, le=18),
    time_mode: str = Query("latest", pattern="^(latest|30d|peak)$"),
):
    """Direct WMTS proxy - much faster than Process API."""
    if not INSTANCE_ID:
        raise HTTPException(503, "Sentinel Hub instance is not configured.")
    layer = layer.upper()
    if layer not in {"NDVI", "TRUE_COLOR"}:
        raise HTTPException(400, "Unsupported WMTS layer.")
    import math
    lat_rad = math.radians(lat)
    n = 2.0 ** z
    xtile = int((lon + 180.0) / 360.0 * n)
    ytile = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)

    if time_mode == "peak":
        time_param = "2024-07-01/2024-09-30"
    elif time_mode == "30d":
        from_dt = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 30 * 86400))
        to_dt = time.strftime("%Y-%m-%d", time.gmtime())
        time_param = f"{from_dt}/{to_dt}"
    else:
        # "latest" must advance with the current date; a fixed 2026 end date
        # silently makes this layer stale after the configured period.
        from_dt = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 365 * 86400))
        to_dt = time.strftime("%Y-%m-%d", time.gmtime())
        time_param = f"{from_dt}/{to_dt}"

    token = await _get_token()
    url = (
        f"{WMTS_BASE}?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0"
        f"&LAYER={layer}&STYLE=default&TILEMATRIXSET=PopularWebMercator256"
        f"&TILEMATRIX={z}&TILEROW={ytile}&TILECOL={xtile}"
        f"&FORMAT=image/png&TIME={time_param}"
    )

    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.get(url, headers={"Authorization": f"Bearer {token}"})

    if r.status_code != 200:
        raise HTTPException(502, "WMTS tile failed: " + r.text[:200])

    return Response(
        content=r.content,
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=3600"},
    )


@router.post("/satellite/plot-statistics")
async def satellite_plot_statistics(payload: dict, authorization: str = Header(None)):
    """Authenticated polygon statistics proxy used by GAIA Supabase Edge Functions."""
    from app.services.auth import verify_supabase_token

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing Bearer token")
    try:
        verify_supabase_token(authorization.split(" ", 1)[1])
    except Exception:
        raise HTTPException(401, "Invalid or expired Supabase token")

    polygon = payload.get("polygon")
    index_type = str(payload.get("index_type", "NDVI")).upper()
    try:
        days_back = max(5, min(90, int(payload.get("days_back", 30))))
    except (TypeError, ValueError):
        raise HTTPException(400, "days_back must be an integer")

    if index_type not in {"NDVI", "NDMI", "NDWI", "SAVI", "EVI"}:
        raise HTTPException(400, "Unsupported satellite index")
    if not isinstance(polygon, dict) or polygon.get("type") != "Polygon":
        raise HTTPException(400, "A GeoJSON Polygon is required")
    rings = polygon.get("coordinates")
    if not isinstance(rings, list) or not rings or not isinstance(rings[0], list) or len(rings[0]) < 4:
        raise HTTPException(400, "Polygon exterior ring is invalid")
    if len(rings[0]) > 5000:
        raise HTTPException(400, "Polygon has too many vertices")

    for point in rings[0]:
        if not isinstance(point, (list, tuple)) or len(point) < 2:
            raise HTTPException(400, "Polygon coordinate is invalid")
        try:
            lon, lat = float(point[0]), float(point[1])
        except (TypeError, ValueError):
            raise HTTPException(400, "Polygon coordinate is not numeric")
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            raise HTTPException(400, "Polygon coordinate is outside WGS84 bounds")

    token = await _get_token()
    from_dt = time.strftime("%Y-%m-%d", time.gmtime(time.time() - days_back * 86400))
    to_dt = time.strftime("%Y-%m-%d", time.gmtime())
    expressions = {
        "NDVI": "(s.B08 - s.B04) / (s.B08 + s.B04)",
        "NDMI": "(s.B08 - s.B11) / (s.B08 + s.B11)",
        "NDWI": "(s.B03 - s.B08) / (s.B03 + s.B08)",
        "SAVI": "1.5 * (s.B08 - s.B04) / (s.B08 + s.B04 + 0.5)",
        "EVI": "2.5 * (s.B08 - s.B04) / (s.B08 + 6.0 * s.B04 - 7.5 * s.B02 + 1.0)",
    }
    evalscript = f"""//VERSION=3
function setup() {{
  return {{
    input: [{{ bands: ["B02", "B03", "B04", "B08", "B11", "SCL", "dataMask"] }}],
    output: [
      {{ id: "index", bands: 1, sampleType: "FLOAT32" }},
      {{ id: "dataMask", bands: 1 }}
    ]
  }};
}}
function evaluatePixel(s) {{
  const cloudOrShadow = [3, 8, 9, 10, 11].includes(s.SCL);
  const value = {expressions[index_type]};
  const valid = s.dataMask * (!cloudOrShadow && Number.isFinite(value) ? 1 : 0);
  return {{ index: [valid ? value : NaN], dataMask: [valid] }};
}}"""

    request_body = {
        "input": {
            "bounds": {
                "geometry": polygon,
                "properties": {"crs": "http://www.opengis.net/def/crs/EPSG/0/4326"},
            },
            "data": [{
                "type": "sentinel-2-l2a",
                "dataFilter": {"maxCloudCoverage": 80, "mosaickingOrder": "leastCC"},
            }],
        },
        "aggregation": {
            "timeRange": {"from": f"{from_dt}T00:00:00Z", "to": f"{to_dt}T23:59:59Z"},
            "aggregationInterval": {"of": "P5D"},
            "lastIntervalBehavior": "SHORTEN",
            "evalscript": evalscript,
            "resx": 10,
            "resy": 10,
        },
        "calculations": {"index": {"statistics": {"default": {"percentiles": {"k": [10, 50, 90]}}}}},
    }

    async with httpx.AsyncClient(timeout=90) as client:
        response = await client.post(
            "https://sh.dataspace.copernicus.eu/statistics/v1",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json", "Accept": "application/json"},
            json=request_body,
        )
    if response.status_code != 200:
        log.warning("Sentinel plot statistics returned HTTP %s", response.status_code)
        raise HTTPException(502, f"Sentinel statistics request failed ({response.status_code})")
    result = response.json()
    return {"ok": True, "data": result.get("data", [])}
