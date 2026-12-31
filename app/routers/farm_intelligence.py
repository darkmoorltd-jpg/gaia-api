import os
import re
import requests
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
from app.services.auth import verify_supabase_token

router = APIRouter(prefix="/farm-intelligence", tags=["farm-intelligence"])
SUPABASE_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co").rstrip("/")
SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
DEEPSEEK_KEY = os.environ.get("DEEPSEEK_API_KEY", "")

class ReasonRequest(BaseModel):
    farm_id: str
    plot_id: str | None = None
    question: str = Field(default="Give me an evidence-based farm status and the most important next actions.", min_length=3, max_length=1800)

def db_get(table: str, params: dict):
    if not SUPABASE_URL or not SERVICE_KEY:
        raise HTTPException(503, "farm_data_service_unavailable")
    try:
        response = requests.get(
            f"{SUPABASE_URL}/rest/v1/{table}",
            headers={"apikey": SERVICE_KEY, "Authorization": f"Bearer {SERVICE_KEY}"},
            params=params, timeout=8,
        )
    except requests.RequestException:
        raise HTTPException(503, "farm_data_service_unavailable")
    if response.status_code >= 400:
        raise HTTPException(503, "farm_data_query_failed")
    return response.json()

@router.post("/reason")
def reason_about_farm(payload: ReasonRequest, authorization: str | None = Header(default=None)):
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "unauthorized")
    token = authorization.split(" ", 1)[1].strip()
    try:
        claims = verify_supabase_token(token)
        user_id = claims.get("sub")
        if not user_id or not re.fullmatch(r"[0-9a-fA-F-]{36}", user_id):
            raise ValueError("missing subject")
    except Exception:
        raise HTTPException(401, "unauthorized")

    if not re.fullmatch(r"[0-9a-fA-F-]{36}", payload.farm_id):
        raise HTTPException(400, "valid_farm_id_required")
    if payload.plot_id and not re.fullmatch(r"[0-9a-fA-F-]{36}", payload.plot_id):
        raise HTTPException(400, "invalid_plot_id")

    # All privileged reads occur only after caller identity is verified and farm access is proven.
    farms = db_get("farms", {
        "select": "id,user_id,name,crop,area_hectares,area_acres,centroid_lat,centroid_lng,state,lga,community,ward,country_code",
        "id": f"eq.{payload.farm_id}", "limit": "1",
    })
    farm = farms[0] if farms else None
    access_type = "owner" if farm and farm.get("user_id") == user_id else None

    agent_link = None
    if not access_type:
        links = db_get("farmer_farms", {
            "select": "id,farmer_user_id,created_by_agent,name,satellite_farm_id,satellite_plot_id,boundary_status,is_archived,polygon_area_hectares,centroid_lat,centroid_lon,enterprise_category,enterprise_subcategory,country_code,state,lga,community,ward",
            "satellite_farm_id": f"eq.{payload.farm_id}",
            "farmer_user_id": "not.is.null", "created_by_agent": f"eq.{user_id}", "is_archived": "eq.false", "limit": "1",
        })
        active_agent = db_get("agents", {
            "select": "user_id,status", "user_id": f"eq.{user_id}", "status": "eq.active", "limit": "1",
        })
        if links and active_agent and links[0].get("created_by_agent") == user_id:
            agent_link = links[0]
            access_type = "active_registering_agent"
    if not access_type:
        raise HTTPException(404, "farm_not_found_or_access_denied")

    if not farm and agent_link:
        farm = {
            "id": payload.farm_id, "name": agent_link.get("name"),
            "crop": agent_link.get("enterprise_subcategory") or agent_link.get("enterprise_category"),
            "area_hectares": agent_link.get("polygon_area_hectares"),
            "centroid_lat": agent_link.get("centroid_lat"), "centroid_lng": agent_link.get("centroid_lon"),
            "state": agent_link.get("state"), "lga": agent_link.get("lga"),
            "community": agent_link.get("community"), "ward": agent_link.get("ward"),
            "country_code": agent_link.get("country_code"),
        }

    effective_plot_id = payload.plot_id
    if agent_link and not effective_plot_id:
        effective_plot_id = agent_link.get("satellite_plot_id")

    plot = None
    if effective_plot_id:
        plots = db_get("farm_plots", {
            "select": "id,farm_id,plot_name,area_hectares,crop,soil_ph,soil_organic_carbon,soil_nitrogen,soil_sand_pct,soil_clay_pct,soil_silt_pct,soil_texture_class,soil_cec,soil_bulk_density,soil_quality_score,soil_grids_json,soil_grids_fetched_at",
            "id": f"eq.{effective_plot_id}", "farm_id": f"eq.{payload.farm_id}", "limit": "1",
        })
        if not plots:
            raise HTTPException(404, "plot_not_found_or_access_denied")
        plot = plots[0]

    farmer_user_id = agent_link.get("farmer_user_id") if agent_link else user_id\n    crop_records = db_get("farmer_crops", {\n        "select": "crop,planting_date,expected_yield,season",\n        "user_id": f"eq.{farmer_user_id}", "order": "planting_date.desc", "limit": "20",\n    })\n\n    weather_rows = db_get("farm_weather_cache", {
        "select": "current_weather,daily_forecast,fetched_at,fetch_source",
        "farm_id": f"eq.{payload.farm_id}", "limit": "1",
    })
    weather = weather_rows[0] if weather_rows else None

    # Activity and environmental evidence are restricted to the selected canonical farm.
    activities = db_get("farm_journal", {
        "select": "content,tags,created_at", "farm_id": f"eq.{payload.farm_id}",
        "order": "created_at.desc", "limit": "15",
    })
    readings = db_get("farm_environment_readings", {
        "select": "reading_type,value,unit,source,captured_at",
        "farm_id": f"eq.{payload.farm_id}", "order": "captured_at.desc", "limit": "20",
    })
    alerts = db_get("farm_alerts", {
        "select": "alert_type,severity,title,body,triggered_at,acknowledged_at",
        "farm_id": f"eq.{payload.farm_id}", "order": "triggered_at.desc", "limit": "10",
    })

    # Satellite evidence is intentionally withheld for agent-linked farms unless the boundary is approved.
    satellite = []
    if not agent_link or agent_link.get("boundary_status") == "approved":
        sat_params = {
            "select": "captured_date,index_type,mean_value,min_value,max_value,cloud_pct,healthy_pct,moderate_pct,stressed_pct,bare_pct,water_pct,source,plot_id",
            "farm_id": f"eq.{payload.farm_id}", "order": "captured_date.desc", "limit": "24",
        }
        if effective_plot_id:
            sat_params["plot_id"] = f"eq.{effective_plot_id}"
        satellite = db_get("farm_satellite_snapshots", sat_params)

    context = {
        "farm": {k: farm.get(k) for k in ("id","name","crop","area_hectares","area_acres","centroid_lat","centroid_lng","state","lga","community","ward","country_code")},
        "plot": plot,
        "weather": weather,
        "soil_provenance": "Plot soil fields are stored records; soil_grids_json may be model/provider-derived and must not be represented as lab-measured.",
        "activities": activities,
        "environmental_readings": readings,
        "alerts": alerts,
        "satellite_snapshots": satellite,
        "evidence_status": {
            "weather": "cached provider data" if weather else "missing",
            "soil": "available" if plot and any(plot.get(k) is not None for k in ("soil_ph","soil_organic_carbon","soil_nitrogen","soil_grids_json")) else "missing",
            "satellite": "available" if satellite else "missing_or_not_authorised",
            "activities": "available" if activities else "none_recorded",
        },
    }

    if not DEEPSEEK_KEY:
        raise HTTPException(503, "reasoning_provider_not_configured")
    system_prompt = """You are GAIA, an agricultural decision-support system. Use only the supplied farm records as farm-specific evidence.
Never invent measurements, crop stages, operations, rainfall observations, or results. Distinguish measured, farmer-reported, provider-derived, and model-estimated evidence whenever provenance is available. Weather forecasts are not observations. Missing data is unknown, never zero. Treat satellite indices as indicators, not diagnoses. Do not prescribe exact fertiliser or pesticide rates without adequate crop, stage, soil and local label evidence. Give prioritised actions, rationale, uncertainty and the next data needed. Output Markdown with headings: Farm Status, Evidence Available, Risks & Unknowns, Recommended Next Actions, Data Needed. This is decision support, not a replacement for a qualified local agronomist."""
    try:
        response = requests.post(
            "https://api.deepseek.com/chat/completions",
            headers={"Authorization": f"Bearer {DEEPSEEK_KEY}", "Content-Type": "application/json"},
            json={"model": "deepseek-reasoner", "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Farmer question: {payload.question}\nVerified selected-farm context:\n{__import__('json').dumps(context, default=str)}"},
            ], "max_tokens": 2200, "stream": False},
            timeout=(5, 25),
        )
    except requests.Timeout:
        raise HTTPException(504, "reasoning_timeout")
    except requests.RequestException:
        raise HTTPException(502, "reasoning_provider_unavailable")
    if response.status_code == 429:
        raise HTTPException(429, "reasoning_rate_limited")
    if response.status_code >= 400:
        raise HTTPException(502, "reasoning_provider_unavailable")
    try:
        answer = response.json()["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError):
        raise HTTPException(502, "invalid_reasoning_response")
    if not isinstance(answer, str) or not answer.strip():
        raise HTTPException(502, "empty_reasoning_response")
    return {
        "ok": True, "answer": answer, "model": "deepseek-reasoner",
        "generated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
        "access_type": access_type,
        "evidence": context["evidence_status"],
        "plot_id": effective_plot_id,
        "disclaimer": "GAIA decision support. Validate high-impact field actions with a qualified local agronomist.",
    }
