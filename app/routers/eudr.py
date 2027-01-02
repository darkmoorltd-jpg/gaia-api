import os
import io
import base64
import hashlib
from pathlib import Path
import requests
from datetime import datetime, timedelta
from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import StreamingResponse

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from PIL import Image, ImageDraw

from app.services.earth_geometry import GeometryValidationError, validate_polygon_geometry

router = APIRouter()

GOOGLE_MAPS_KEY = os.getenv("GOOGLE_MAPS_API_KEY", "")
SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY", "")
SENTINEL_CLIENT_ID = os.getenv("SENTINEL_CLIENT_ID", "")
SENTINEL_CLIENT_SECRET = os.getenv("SENTINEL_CLIENT_SECRET", "")


def _hg_headers():
    return {"apikey": SUPABASE_SERVICE_KEY, "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}"}


def _fetch_batch(batch_code: str):
    url = f"{SUPABASE_URL}/rest/v1/batches?batch_code=eq.{batch_code}&select=*"
    r = requests.get(url, headers=_hg_headers(), timeout=15)
    if r.status_code != 200 or not r.json():
        raise HTTPException(404, "Batch not found")
    return r.json()[0]


def _fetch_farmer(farmer_id: str):
    url = f"{SUPABASE_URL}/rest/v1/user_profiles?user_id=eq.{farmer_id}&select=first_name,last_name,state,lga,phone"
    r = requests.get(url, headers=_hg_headers(), timeout=15)
    return r.json()[0] if r.json() else {}


def _fetch_events(batch_id: str):
    url = f"{SUPABASE_URL}/rest/v1/batch_events?batch_id=eq.{batch_id}&order=created_at.asc"
    r = requests.get(url, headers=_hg_headers(), timeout=15)
    return r.json() if r.status_code == 200 else []



def _resolve_authenticated_user(authorization: str | None) -> str:
    """Validate the caller's Supabase access token without trusting client claims."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "A valid Supabase user access token is required.")
    if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
        raise HTTPException(503, "Authentication service is not configured.")
    try:
        response = requests.get(
            f"{SUPABASE_URL}/auth/v1/user",
            headers={
                "apikey": SUPABASE_SERVICE_KEY,
                "Authorization": authorization,
            },
            timeout=10,
        )
        if response.status_code != 200:
            raise HTTPException(401, "Supabase access token is invalid or expired.")
        user_id = response.json().get("id")
        if not user_id:
            raise HTTPException(401, "Supabase did not return an authenticated user.")
        return str(user_id)
    except requests.RequestException as exc:
        raise HTTPException(503, "Unable to verify the Supabase user session.") from exc

def _fetch_latest_baseline(batch_id: str):
    """Return the newest immutable JRC baseline assessment for a batch."""
    if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
        return None
    try:
        response = requests.get(
            f"{SUPABASE_URL}/rest/v1/eudr_forest_baseline_assessments",
            headers=_hg_headers(),
            params={
                "batch_id": f"eq.{batch_id}",
                "select": "*",
                "order": "assessed_at.desc",
                "limit": "1",
            },
            timeout=15,
        )
        if response.status_code >= 400:
            raise RuntimeError(f"Baseline evidence lookup failed ({response.status_code}).")
        rows = response.json()
        return rows[0] if rows else None
    except (requests.RequestException, ValueError) as exc:
        raise HTTPException(503, "EUDR baseline evidence is temporarily unavailable.") from exc


def _fetch_forest_snapshots(farm_id: str | None):
    """Load the latest post-cutoff GLAD snapshots for the batch's source farm."""
    if not farm_id or not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
        return []
    try:
        response = requests.get(
            f"{SUPABASE_URL}/rest/v1/forest_observation_snapshots",
            headers=_hg_headers(),
            params={
                "farm_id": f"eq.{farm_id}",
                "query_end_date": "gte.2021-01-01",
                "select": "id,dataset,dataset_version,query_start_date,query_end_date,is_complete,truncated_at_limit,alert_count,high_count,nominal_count,low_count,unknown_count,observed_at,comparison_status",
                "order": "observed_at.desc",
                "limit": "3",
            },
            timeout=15,
        )
        if response.status_code >= 400:
            raise RuntimeError(f"Forest timeline lookup failed ({response.status_code}).")
        return response.json()
    except (requests.RequestException, ValueError) as exc:
        raise HTTPException(503, "Post-cutoff forest evidence is temporarily unavailable.") from exc


def _centroid(polygon):
    if not polygon:
        return None
    return (sum(p["lat"] for p in polygon) / len(polygon),
            sum(p["lon"] for p in polygon) / len(polygon))


def _polygon_bbox(polygon, pad=0.003):
    lats = [p["lat"] for p in polygon]
    lons = [p["lon"] for p in polygon]
    return (min(lons) - pad, min(lats) - pad, max(lons) + pad, max(lats) + pad)


def _google_maps_static(lat, lon, size=600, zoom=17):
    if not GOOGLE_MAPS_KEY:
        return None
    try:
        r = requests.get(
            "https://maps.googleapis.com/maps/api/staticmap",
            params={"center": f"{lat},{lon}", "zoom": zoom, "size": f"{size}x{size}",
                    "maptype": "satellite", "scale": 2, "key": GOOGLE_MAPS_KEY},
            timeout=20,
        )
        if r.status_code == 200:
            return Image.open(io.BytesIO(r.content)).convert("RGB")
        print(f"Google Maps: {r.status_code}")
    except Exception as e:
        print(f"Google Maps failed: {e}")
    return None


def _sentinel_token():
    if not SENTINEL_CLIENT_ID or not SENTINEL_CLIENT_SECRET:
        return None
    try:
        creds = base64.b64encode(f"{SENTINEL_CLIENT_ID}:{SENTINEL_CLIENT_SECRET}".encode()).decode()
        r = requests.post(
            "https://services.sentinel-hub.com/oauth/token",
            headers={"Authorization": f"Basic {creds}", "Content-Type": "application/x-www-form-urlencoded"},
            data={"grant_type": "client_credentials"}, timeout=15,
        )
        if r.status_code == 200:
            return r.json().get("access_token")
    except Exception as e:
        print(f"Sentinel auth: {e}")
    return None


def _sentinel_bounds(bbox, polygon=None):
    """Build Sentinel Hub bounds that preserve the saved farm polygon.

    A bounding box is retained for request tiling, while the GeoJSON geometry
    masks pixels outside the actual parcel. GPS-only batches intentionally use
    the bbox because they have no surveyed polygon.
    """
    bounds = {
        "bbox": bbox,
        "properties": {"crs": "http://www.opengis.net/def/crs/EPSG/0/4326"},
    }
    if polygon is None:
        return bounds
    if not isinstance(polygon, list) or len(polygon) < 3:
        raise ValueError("Farm polygon must contain at least three vertices.")
    ring = []
    for point in polygon:
        if not isinstance(point, dict):
            raise ValueError("Farm polygon vertices must be latitude/longitude objects.")
        if isinstance(point.get("lat"), bool) or isinstance(point.get("lon"), bool):
            raise ValueError("Farm polygon coordinates cannot be boolean values.")
        try:
            lat, lon = float(point["lat"]), float(point["lon"])
        except (KeyError, TypeError, ValueError):
            raise ValueError("Farm polygon contains an invalid coordinate.")
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError("Farm polygon coordinate is outside WGS84 bounds.")
        ring.append([lon, lat])
    if len({(p[0], p[1]) for p in ring}) < 3:
        raise ValueError("Farm polygon must contain at least three distinct vertices.")
    if ring[0] != ring[-1]:
        ring.append(ring[0])
    geometry = {"type": "Polygon", "coordinates": [ring]}
    try:
        validate_polygon_geometry(geometry)
    except GeometryValidationError as exc:
        raise ValueError(f"Farm polygon failed canonical geometry validation: {exc}") from exc
    bounds["geometry"] = geometry
    return bounds


def _sentinel_image(bbox, date_from, date_to, size=600, polygon=None):
    token = _sentinel_token()
    if not token:
        return None
    evalscript = """
    //VERSION=3
    function setup() { return { input: ["B04","B03","B02"], output: { bands: 3 } }; }
    function evaluatePixel(s) {
        return [Math.min(1, s.B04*2.5), Math.min(1, s.B03*2.5), Math.min(1, s.B02*2.5)];
    }
    """
    payload = {
        "input": {
            "bounds": _sentinel_bounds(bbox, polygon),
            "data": [{"type": "sentinel-2-l2a", "dataFilter": {"timeRange": {"from": f"{date_from}T00:00:00Z", "to": f"{date_to}T23:59:59Z"}, "maxCloudCoverage": 30, "mosaickingOrder": "leastCC"}}],
        },
        "output": {"width": size, "height": size, "responses": [{"identifier": "default", "format": {"type": "image/png"}}]},
        "evalscript": evalscript,
    }
    try:
        r = requests.post(
            "https://services.sentinel-hub.com/api/v1/process",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json=payload, timeout=45,
        )
        if r.status_code == 200:
            return Image.open(io.BytesIO(r.content)).convert("RGB")
        print(f"Sentinel img: {r.status_code} {r.text[:150]}")
    except Exception as e:
        print(f"Sentinel img failed: {e}")
    return None


def _sentinel_ndvi(bbox, date_from, date_to, polygon=None):
    """Fetch average NDVI using Sentinel Statistical API."""
    token = _sentinel_token()
    if not token:
        return None
    payload = {
        "input": {
            "bounds": _sentinel_bounds(bbox, polygon),
            "data": [{"type": "sentinel-2-l2a", "dataFilter": {"timeRange": {"from": f"{date_from}T00:00:00Z", "to": f"{date_to}T23:59:59Z"}, "maxCloudCoverage": 30}}],
        },
        "aggregation": {
            "timeRange": {"from": f"{date_from}T00:00:00Z", "to": f"{date_to}T23:59:59Z"},
            "aggregationInterval": {"of": "P30D"},
            "evalscript": """
                //VERSION=3
                function setup() { return { input: ["B04","B08"], output: [{ id: "ndvi", bands: 1 }, { id: "dataMask", bands: 1 }] }; }
                function evaluatePixel(s) {
                    let ndvi = (s.B08 - s.B04) / (s.B08 + s.B04 + 0.001);
                    return { ndvi: [ndvi], dataMask: [s.dataMask] };
                }
            """,
            "resx": 10, "resy": 10,
        },
        "calculations": {"default": {}},
    }
    try:
        r = requests.post(
            "https://services.sentinel-hub.com/api/v1/statistics",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json=payload, timeout=45,
        )
        if r.status_code == 200:
            data = r.json()
            means = []
            for interval in data.get("data", []):
                stats = interval.get("outputs", {}).get("ndvi", {}).get("bands", {}).get("B0", {}).get("stats", {})
                if "mean" in stats:
                    means.append(stats["mean"])
            return sum(means) / len(means) if means else None
        print(f"Sentinel stats: {r.status_code}")
    except Exception as e:
        print(f"Sentinel stats failed: {e}")
    return None


def _draw_polygon(img, polygon, bbox):
    if not polygon or not bbox:
        return img
    W, H = img.size
    lon_min, lat_min, lon_max, lat_max = bbox
    draw = ImageDraw.Draw(img, "RGBA")

    def to_px(p):
        x = (p["lon"] - lon_min) / (lon_max - lon_min) * W
        y = (lat_max - p["lat"]) / (lat_max - lat_min) * H
        return (x, y)

    pts = [to_px(p) for p in polygon]
    draw.polygon(pts, fill=(0, 255, 136, 60), outline=(0, 255, 136, 255), width=4)
    for x, y in pts:
        draw.ellipse([x-6, y-6, x+6, y+6], fill=(0, 255, 136, 255), outline=(255, 255, 255, 255), width=2)
    return img


def _eudr_compliance_status(_baseline_ndvi, _current_ndvi):
    """NDVI alone cannot establish EUDR compliance or the 31 Dec 2020 forest baseline."""
    return "NOT_ASSESSED"


def _generate_pdf(batch, farmer, events, baseline=None, forest_snapshots=None) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    W, H = A4

    # ===== HEADER =====
    c.setFillColor(HexColor("#1b5e20"))
    c.rect(0, H - 90, W, 90, fill=1, stroke=0)
    c.setFillColor(HexColor("#ffffff"))
    c.setFont("Helvetica-Bold", 20)
    c.drawString(40, H - 50, "EUDR LAND-USE SCREENING REPORT")
    c.setFont("Helvetica", 9)
    c.drawString(40, H - 66, "Preliminary satellite screening only · Not a compliance determination")
    c.setFont("Helvetica-Bold", 12)
    c.drawRightString(W - 40, H - 50, batch.get("batch_code", ""))
    c.setFont("Helvetica", 8)
    c.drawRightString(W - 40, H - 66, f"Issued {datetime.now().strftime('%d %b %Y')}")

    # ===== BATCH DETAILS =====
    y = H - 115
    c.setFillColor(HexColor("#000000"))
    c.setFont("Helvetica-Bold", 12)
    c.drawString(40, y, "Batch Details")
    y -= 18
    details = [
        ("Crop", batch.get("crop_name", "")),
        ("Quantity", f"{batch.get('quantity_kg', 0)} kg"),
        ("Grade", batch.get("quality_grade", "")),
        ("Harvest Date", str(batch.get("harvest_date", ""))),
    ]
    if farmer:
        details.append(("Farmer", f"{farmer.get('first_name','')} {farmer.get('last_name','')}".strip()))
        details.append(("Location", f"{farmer.get('lga','')}, {farmer.get('state','')}"))
    c.setFont("Helvetica", 9)
    for k, v in details:
        c.setFont("Helvetica-Bold", 9)
        c.drawString(40, y, k + ":")
        c.setFont("Helvetica", 9)
        c.drawString(120, y, str(v))
        y -= 13

    # ===== GEO DATA =====
    polygon = batch.get("farm_polygon")
    gps_lat = batch.get("gps_lat")
    gps_lon = batch.get("gps_lon")

    if not polygon and gps_lat and gps_lon:
        lat, lon = gps_lat, gps_lon
        bbox = (lon - 0.003, lat - 0.003, lon + 0.003, lat + 0.003)
        polygon = []
    elif polygon:
        lat, lon = _centroid(polygon)
        bbox = _polygon_bbox(polygon)
    else:
        c.setFont("Helvetica-Oblique", 9)
        c.drawString(40, y, "No GPS data recorded for this batch.")
        c.showPage(); c.save()
        buf.seek(0)
        return buf.read()

    # ===== CURRENT SATELLITE =====
    y -= 20
    c.setFont("Helvetica-Bold", 12)
    c.drawString(40, y, "Farm Polygon — Current Satellite")
    y -= 12

    # Try Google Maps first, fall back to Sentinel
    img_cur = _google_maps_static(lat, lon, size=600, zoom=17)
    source = "Google Maps · Maxar"
    if img_cur is None:
        today = datetime.now()
        img_cur = _sentinel_image(bbox, (today - timedelta(days=60)).strftime("%Y-%m-%d"), today.strftime("%Y-%m-%d"), size=600, polygon=polygon)
        source = "Sentinel-2 L2A · ESA Copernicus"

    if img_cur:
        img_cur = _draw_polygon(img_cur, polygon, bbox)
        iw, ih = img_cur.size
        pw = W - 80
        ph = pw * ih / iw
        if ph > 300:
            ph = 300; pw = ph * iw / ih
        imgbuf = io.BytesIO()
        img_cur.save(imgbuf, format="PNG")
        imgbuf.seek(0)
        c.drawImage(ImageReader(imgbuf), 40, y - ph, width=pw, height=ph)
        c.setFont("Helvetica-Oblique", 7)
        c.drawString(40, y - ph - 10, f"Source: {source}")
        c.drawString(40, y - ph - 19, f"Polygon: {len(polygon or [])} vertices · {batch.get('farm_area_hectares', 0)} ha")
        y = y - ph - 30

    # ===== PAGE 2: 10-YEAR FOREST COVER =====
    c.showPage()
    c.setFillColor(HexColor("#1b5e20"))
    c.rect(0, H - 60, W, 60, fill=1, stroke=0)
    c.setFillColor(HexColor("#ffffff"))
    c.setFont("Helvetica-Bold", 15)
    c.drawString(40, H - 35, "Historical Vegetation Proxy — Not the EUDR Cut-off Assessment")
    c.setFont("Helvetica", 8)
    c.drawString(40, H - 50, "EUDR cut-off: 31 Dec 2020 · This report does not establish the required land status")

    y = H - 85
    c.setFillColor(HexColor("#000000"))
    c.setFont("Helvetica", 9)
    c.drawString(40, y, "NDVI is a vegetation-greenness proxy, not a forest-cover map or proof of deforestation. Sentinel-2 · 10m.")
    y -= 30

    # Fetch 2015 baseline + current
    today = datetime.now()
    img_2015 = _sentinel_image(bbox, "2015-01-01", "2015-12-31", size=600, polygon=polygon)
    ndvi_2015 = _sentinel_ndvi(bbox, "2015-01-01", "2015-12-31", polygon=polygon)

    img_now = _sentinel_image(bbox, (today - timedelta(days=90)).strftime("%Y-%m-%d"), today.strftime("%Y-%m-%d"), size=600, polygon=polygon)
    ndvi_now = _sentinel_ndvi(bbox, (today - timedelta(days=90)).strftime("%Y-%m-%d"), today.strftime("%Y-%m-%d"), polygon=polygon)

    cw = (W - 100) / 2
    ch = cw

    # ===== 2015 =====
    c.setFont("Helvetica-Bold", 11)
    c.drawString(40, y, "2015 — Historical NDVI proxy")
    c.setFont("Helvetica", 8)
    c.setFillColor(HexColor("#666666"))
    c.drawString(40, y - 11, "Not an authoritative forest baseline")
    c.setFillColor(HexColor("#000000"))

    if img_2015:
        img_2015 = _draw_polygon(img_2015, polygon, bbox)
        b15 = io.BytesIO(); img_2015.save(b15, format="PNG"); b15.seek(0)
        c.drawImage(ImageReader(b15), 40, y - 25 - ch, width=cw, height=ch)
    else:
        c.setFont("Helvetica-Oblique", 8)
        c.drawString(40, y - 60, "Sentinel-2 not available for 2015")

    if ndvi_2015 is not None:
        c.setFont("Helvetica", 8)
        c.drawString(40, y - 30 - ch, f"Mean NDVI proxy: {ndvi_2015:.3f}")

    # ===== TODAY =====
    c.setFont("Helvetica-Bold", 11)
    c.drawString(W/2 + 10, y, f"{today.year} — Current")
    c.setFont("Helvetica", 8)
    c.setFillColor(HexColor("#666666"))
    c.drawString(W/2 + 10, y - 11, "Recent vegetation signal only")
    c.setFillColor(HexColor("#000000"))

    if img_now:
        img_now = _draw_polygon(img_now, polygon, bbox)
        bn = io.BytesIO(); img_now.save(bn, format="PNG"); bn.seek(0)
        c.drawImage(ImageReader(bn), W/2 + 10, y - 25 - ch, width=cw, height=ch)
    else:
        c.setFont("Helvetica-Oblique", 8)
        c.drawString(W/2 + 10, y - 60, "Sentinel-2 not available")

    if ndvi_now is not None:
        c.setFont("Helvetica", 8)
        c.drawString(W/2 + 10, y - 30 - ch, f"Mean NDVI proxy: {ndvi_now:.3f}")

    # ===== EUDR GOVERNANCE GATE =====
    yv = y - ch - 75
    c.setFont("Helvetica-Bold", 12)
    c.drawString(40, yv, "EUDR Compliance Status")
    yv -= 20
    status = _eudr_compliance_status(ndvi_2015, ndvi_now)
    c.setFillColor(HexColor("#b45309"))
    c.setFont("Helvetica-Bold", 15)
    c.drawString(40, yv, status)
    c.setFillColor(HexColor("#000000"))
    c.setFont("Helvetica", 9)
    c.drawString(40, yv - 18, "No automated compliant / non-compliant decision is made from NDVI.")
    c.drawString(40, yv - 32, "Required: authoritative forest-cover evidence at 31 Dec 2020 and plot-level")
    c.drawString(40, yv - 46, "post-cut-off land-use / deforestation assessment, with traceable provenance.")
    c.drawString(40, yv - 60, "This screening report must not be used as an EUDR certificate or export approval.")

    # ===== FOOTER =====
    c.setFillColor(HexColor("#1b5e20"))
    c.rect(0, 0, W, 28, fill=1, stroke=0)
    c.setFillColor(HexColor("#ffffff"))
    c.setFont("Helvetica", 7)
    c.drawString(40, 11, "GAIA · Darkmoor Ltd · Preliminary EUDR Screening — Not a Certificate")
    c.drawRightString(W - 40, 11, f"Page 2/3 · {datetime.now().strftime('%d %b %Y')}")

    # ===== PAGE 3: AUTHORITATIVE BASELINE AND POST-CUTOFF EVIDENCE =====
    c.showPage()
    c.setFillColor(HexColor("#1b5e20"))
    c.rect(0, H - 60, W, 60, fill=1, stroke=0)
    c.setFillColor(HexColor("#ffffff"))
    c.setFont("Helvetica-Bold", 14)
    c.drawString(40, H - 35, "Forest Baseline & Post-cutoff Disturbance Evidence")
    c.setFont("Helvetica", 8)
    c.drawString(40, H - 50, "Evidence summary only · No automated EUDR compliance determination")
    y3 = H - 88
    c.setFillColor(HexColor("#000000"))
    c.setFont("Helvetica-Bold", 11)
    c.drawString(40, y3, "JRC Global Forest Cover 2020 — Version 4")
    y3 -= 20
    c.setFont("Helvetica", 9)
    if baseline:
        payload = baseline.get("result_payload") or {}
        source = payload.get("source") or {}
        lines = [
            f"Assessment status: {baseline.get('status', 'unknown')}",
            f"Dataset version: {baseline.get('dataset_version', 'not recorded')}",
            f"Forest pixels: {payload.get('forest_pixel_count', 'not available')}",
            f"Non-forest pixels: {payload.get('non_forest_pixel_count', 'not available')}",
            f"NoData pixels: {payload.get('nodata_pixel_count', 'not available')}",
            f"Valid pixel coverage: {payload.get('valid_pixel_coverage_pct', 'not available')}%",
            f"Forest area estimate (ha): {payload.get('forest_area_ha_estimate', 'not available')}",
            f"Source SHA-256: {baseline.get('source_sha256_hex', 'not recorded')}",
            f"Geometry SHA-256: {baseline.get('geometry_sha256_hex', 'not recorded')}",
            f"Assessed at: {baseline.get('assessed_at', 'not recorded')}",
        ]
        for line in lines:
            c.drawString(40, y3, line[:120])
            y3 -= 14
    else:
        c.drawString(40, y3, "No JRC GFC2020 V4 parcel assessment is stored for this batch.")
        y3 -= 14
        c.drawString(40, y3, "The 2020 forest baseline remains unavailable and NOT_ASSESSED.")
        y3 -= 14
    y3 -= 14
    c.setFont("Helvetica-Bold", 11)
    c.drawString(40, y3, "GLAD post-cutoff disturbance observations")
    y3 -= 20
    c.setFont("Helvetica", 9)
    snapshots = forest_snapshots or []
    if snapshots:
        for snapshot in snapshots:
            complete = bool(snapshot.get("is_complete")) and not bool(snapshot.get("truncated_at_limit"))
            lines = [
                f"Dataset: {snapshot.get('dataset', 'GLAD')} · version: {snapshot.get('dataset_version', 'unknown')}",
                f"Window: {snapshot.get('query_start_date')} to {snapshot.get('query_end_date')}",
                f"Alerts returned: {snapshot.get('alert_count', 0)} · high: {snapshot.get('high_count', 0)} · nominal: {snapshot.get('nominal_count', 0)} · low: {snapshot.get('low_count', 0)} · unknown: {snapshot.get('unknown_count', 0)}",
                f"Snapshot completeness: {'COMPLETE FOR THIS QUERY WINDOW' if complete else 'INCOMPLETE / TRUNCATED'} · observed: {snapshot.get('observed_at', 'unknown')}",
            ]
            for line in lines:
                c.drawString(40, y3, line[:125])
                y3 -= 14
            y3 -= 7
    else:
        c.drawString(40, y3, "No GLAD disturbance snapshot is stored for this source farm.")
        y3 -= 14
    y3 -= 8
    c.setFont("Helvetica-Bold", 9)
    c.drawString(40, y3, "Interpretation limits")
    y3 -= 15
    c.setFont("Helvetica", 8)
    cautions = [
        "GLAD alerts are remote-sensing disturbance signals, not confirmed deforestation events.",
        "A zero-alert result applies only to its stated query window and does not prove no disturbance.",
        "A recent query window cannot establish the full post-31-Dec-2020 history.",
        "JRC GFC2020 V4 is a risk-assessment input, not a legal certificate or binding decision.",
        "Final EUDR due diligence requires complete geolocation, land-use history and operator assessment.",
    ]
    for line in cautions:
        c.drawString(40, y3, line)
        y3 -= 13
    c.setFillColor(HexColor("#1b5e20"))
    c.rect(0, 0, W, 28, fill=1, stroke=0)
    c.setFillColor(HexColor("#ffffff"))
    c.setFont("Helvetica", 7)
    c.drawString(40, 11, "GAIA · Darkmoor Ltd · Evidence screening — Not a compliance certificate")
    c.drawRightString(W - 40, 11, f"Page 3/3 · {datetime.now().strftime('%d %b %Y')}")

    c.save()
    buf.seek(0)
    return buf.read()



@router.post("/logistics/eudr/{batch_code}/baseline/process")
async def process_eudr_forest_baseline(
    batch_code: str,
    authorization: str | None = Header(default=None),
):
    """Owner-authenticated JRC baseline processor; never makes a legal verdict."""
    authenticated_user_id = _resolve_authenticated_user(authorization)

    raster_path = os.getenv("JRC_GFC2020_V4_RASTER_PATH", "").strip()
    source_uri = os.getenv("JRC_GFC2020_V4_SOURCE_URI", "").strip()
    # JRC's GFC2020 binary raster uses 1 for forest and 0 for non-forest/absence.
    # Keep the values configurable so a future source encoding change fails visibly.
    non_forest_raw = os.getenv("JRC_GFC2020_V4_NON_FOREST_VALUES", "0").strip()
    forest_raw = os.getenv("JRC_GFC2020_V4_FOREST_VALUES", "1").strip()
    if not raster_path or not source_uri or not source_uri.startswith("https://"):
        raise HTTPException(503, "JRC GFC2020 V4 raster path and official HTTPS source URI are not configured.")
    try:
        forest_values = {int(value.strip()) for value in forest_raw.split(",") if value.strip()}
        non_forest_values = {int(value.strip()) for value in non_forest_raw.split(",") if value.strip()}
    except ValueError as exc:
        raise HTTPException(503, "JRC raster class-code configuration must contain comma-separated integers.") from exc

    batch = _fetch_batch(batch_code)
    if not batch.get("farmer_id"):
        raise HTTPException(422, "Batch has no canonical owner; baseline cannot be attributed safely.")
    if str(batch["farmer_id"]) != authenticated_user_id:
        raise HTTPException(403, "Only the batch owner may request its forest baseline assessment.")
    raw_polygon = batch.get("farm_polygon")
    if isinstance(raw_polygon, dict) and raw_polygon.get("type") == "Polygon":
        geometry = raw_polygon
        try:
            validate_polygon_geometry(geometry)
        except GeometryValidationError as exc:
            raise HTTPException(422, f"Batch polygon failed validation: {exc}") from exc
    elif isinstance(raw_polygon, list) and len(raw_polygon) >= 3:
        try:
            bbox = _polygon_bbox(raw_polygon, pad=0)
            geometry = _sentinel_bounds(bbox, raw_polygon)["geometry"]
        except (ValueError, GeometryValidationError) as exc:
            raise HTTPException(422, f"Batch polygon failed validation: {exc}") from exc
    else:
        raise HTTPException(422, "A surveyed farm polygon is required; GPS-only points are insufficient for parcel baseline assessment.")

    farm_id = batch.get("source_farm_id")
    if farm_id:
        farm_response = requests.get(
            f"{SUPABASE_URL}/rest/v1/farms",
            headers=_hg_headers(),
            params={"id": f"eq.{farm_id}", "select": "id,user_id", "limit": "1"},
            timeout=15,
        )
        if farm_response.status_code >= 400:
            raise HTTPException(503, "Unable to verify the canonical farm owner.")
        farms = farm_response.json()
        if not farms or str(farms[0].get("user_id") or "") != str(batch["farmer_id"]):
            raise HTTPException(403, "Batch owner does not match the canonical source farm owner.")

    path = Path(raster_path)
    if not path.is_file():
        raise HTTPException(503, "Configured JRC baseline raster is not present on this API instance.")
    digest = hashlib.sha256()
    try:
        with path.open("rb") as source_file:
            for chunk in iter(lambda: source_file.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError as exc:
        raise HTTPException(503, "Unable to read configured JRC baseline raster.") from exc
    source_checksum = "sha256:" + digest.hexdigest()

    from app.services.jrc_gfc2020 import ForestBaselineError, analyse_forest_baseline

    try:
        result = analyse_forest_baseline(
            path,
            geometry,
            forest_values=forest_values,
            non_forest_values=non_forest_values,
            source_name="European Commission Joint Research Centre",
            source_version="V4",
            source_checksum=source_checksum,
        )
    except ForestBaselineError as exc:
        raise HTTPException(422, str(exc)) from exc

    status_map = {
        "SCREENED": "screened",
        "INCOMPLETE_COVERAGE": "incomplete_coverage",
        "NO_VALID_DATA": "no_valid_data",
        "UNCLASSIFIED_VALUES": "unclassified_values",
    }
    evidence_metadata = {
        "dataset": "JRC GFC2020 V4",
        "dataset_reference": "https://developers.google.com/earth-engine/datasets/catalog/JRC_GFC2020_V4",
        "dataset_doi": "10.2905/JRC.3KATEH8",
        "map_class_forest_value": 1,
        "configured_forest_values": sorted(forest_values),
        "configured_non_forest_values": sorted(non_forest_values),
        "result": result,
        "legal_status": "NOT_ASSESSED",
    }
    rpc_payload = {
        "p_batch_id": batch["id"],
        "p_farm_id": farm_id,
        "p_owner_id": batch["farmer_id"],
        "p_dataset_version": "V4",
        "p_source_uri": source_uri,
        "p_source_sha256_hex": digest.hexdigest(),
        "p_geometry_sha256_hex": result["polygon_sha256"],
        "p_processing_version": "gaia-jrc-gfc2020-1.1.0",
        "p_status": status_map[result["status"]],
        "p_result_payload": result,
        "p_evidence_metadata": evidence_metadata,
    }
    try:
        persisted = requests.post(
            f"{SUPABASE_URL}/rest/v1/rpc/persist_eudr_forest_baseline_assessment",
            headers={**_hg_headers(), "Content-Type": "application/json"},
            json=rpc_payload,
            timeout=30,
        )
        if persisted.status_code >= 400:
            raise RuntimeError(f"Supabase evidence persistence failed ({persisted.status_code}).")
        assessment_id = persisted.json()
    except (requests.RequestException, ValueError, RuntimeError) as exc:
        raise HTTPException(503, "JRC analysis completed but evidence persistence failed; no assessment was accepted.") from exc

    return {
        "assessment_id": assessment_id,
        "batch_code": batch_code,
        "dataset": "JRC GFC2020 V4",
        "status": result["status"],
        "legal_status": "NOT_ASSESSED",
        "result": result,
        "evidence_persisted": True,
    }

@router.get("/logistics/eudr/{batch_code}/pdf")
async def eudr_pdf(batch_code: str):
    batch = _fetch_batch(batch_code)
    farmer = _fetch_farmer(batch["farmer_id"])
    events = _fetch_events(batch["id"])
    baseline = _fetch_latest_baseline(batch["id"])
    forest_snapshots = _fetch_forest_snapshots(batch.get("source_farm_id"))
    pdf = _generate_pdf(batch, farmer, events, baseline, forest_snapshots)
    return StreamingResponse(
        io.BytesIO(pdf), media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="EUDR_{batch_code}.pdf"'},
    )
