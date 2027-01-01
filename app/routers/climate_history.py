"""Authenticated historical climate and anomaly read API."""
from __future__ import annotations
import os, logging, statistics
from collections import defaultdict
from datetime import date, datetime, timezone
from typing import Optional
import httpx
from fastapi import APIRouter, Header, HTTPException, Query
from app.services.auth import verify_supabase_token

log=logging.getLogger("gaia.climate_history")
router=APIRouter(tags=["Climate Intelligence"])
URL=os.environ.get("SUPABASE_URL","").rstrip("/")
KEY=os.environ.get("SUPABASE_SERVICE_KEY","")
VARIABLES={
"T2M":{"name":"Mean air temperature","category":"temperature"},
"T2M_MAX":{"name":"Maximum air temperature","category":"temperature"},
"T2M_MIN":{"name":"Minimum air temperature","category":"temperature"},
"PRECTOTCORR":{"name":"Precipitation","category":"rainfall"},
"RH2M":{"name":"Relative humidity","category":"humidity"},
"WS2M":{"name":"Wind speed","category":"wind"},
"ALLSKY_SFC_SW_DWN":{"name":"Downward shortwave solar radiation","category":"solar_radiation"},
}
MAX_DAYS=1826
def _auth(value):
    if not value or not value.startswith("Bearer "): raise HTTPException(401,"Missing Bearer token")
    try: user=verify_supabase_token(value.split(" ",1)[1].strip())
    except Exception: raise HTTPException(401,"Invalid or expired token")
    if not user or not user.get("sub"): raise HTTPException(401,"Token subject is missing")
def _period(start,end):
    if start>end: raise HTTPException(422,"start_date must not be after end_date")
    if end>datetime.now(timezone.utc).date(): raise HTTPException(422,"end_date cannot be in the future")
    if (end-start).days>MAX_DAYS: raise HTTPException(422,"Maximum historical query window is five years")
def _vars(raw):
    if not raw:return list(VARIABLES)
    values=list(dict.fromkeys(x.strip().upper() for x in raw.split(",") if x.strip()))
    unknown=sorted(set(values)-set(VARIABLES))
    if unknown: raise HTTPException(422,"Unsupported climate variable code(s): "+", ".join(unknown))
    if not values: raise HTTPException(422,"At least one variable is required")
    return values
async def _get(table,params):
    if not URL or not KEY: raise HTTPException(503,"Climate database is not configured")
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            r=await c.get(URL+"/rest/v1/"+table,headers={"apikey":KEY,"Authorization":"Bearer "+KEY},params=params)
        if r.status_code>=400:
            log.error("Climate REST query failed: HTTP %s",r.status_code)
            raise HTTPException(503,"Climate data query unavailable")
        data=r.json()
        if not isinstance(data,list): raise HTTPException(502,"Invalid climate database response")
        return data
    except HTTPException: raise
    except httpx.TimeoutException: raise HTTPException(504,"Climate data query timed out")
    except Exception:
        log.exception("Climate query failed"); raise HTTPException(503,"Climate data query unavailable")
async def _location(cid):
    if not cid.startswith("CID-") or len(cid)>64: raise HTTPException(400,"Invalid ClimateID")
    rows=await _get("climate_locations",{"select":"id,climate_id,label,country_code,admin1_code,admin2_code,latitude,longitude,spatial_support,spatial_resolution_m","climate_id":"eq."+cid,"limit":"1"})
    if not rows: raise HTTPException(404,"ClimateID not found")
    return rows[0]
async def _rows(lid,start,end,codes):
    rows=await _get("climate_observations",{"select":"id,source_id,variable_code,value,unit,observed_at,method,quality_status,uncertainty,uncertainty_unit,metadata","climate_location_id":"eq."+lid,"observed_at":"gte."+start.isoformat()+"T00:00:00Z","and":"(observed_at.lte."+end.isoformat()+"T23:59:59Z)","variable_code":"in.("+",".join(codes)+")","order":"observed_at.asc,variable_code.asc","limit":"5001"})
    if len(rows)>5000: raise HTTPException(422,"More than 5,000 records; narrow date range or variable selection")
    return rows
@router.get("/api/v1/climate/{climate_id}/history")
async def climate_history(climate_id:str,start_date:date=Query(...),end_date:date=Query(...),variables:Optional[str]=Query(None),authorization:Optional[str]=Header(None)):
    _auth(authorization); _period(start_date,end_date); codes=_vars(variables); loc=await _location(climate_id)
    rows=await _rows(loc["id"],start_date,end_date,codes)
    ids=sorted({x["source_id"] for x in rows if x.get("source_id")})
    sources=await _get("source_registry",{"select":"id,source_key,source_name,publisher,verification_status,metadata","id":"in.("+",".join(ids)+")"}) if ids else []
    sm={x["id"]:x for x in sources}
    for row in rows:
        code=row["variable_code"]; row["variable"]=VARIABLES[code]; row["source"]=sm.get(row.get("source_id"))
        row["evidence_class"]=(row.get("metadata") or {}).get("evidence_class","unspecified")
    return {"ok":True,"climate_id":climate_id,"location":loc,"period":{"start":start_date.isoformat(),"end":end_date.isoformat()},"variables":codes,"count":len(rows),"observations":rows,"evidence_note":"NASA POWER values are gridded source-derived estimates, not farm weather-station measurements."}
@router.get("/api/v1/climate/{climate_id}/anomalies")
async def climate_anomalies(climate_id:str,start_date:date=Query(...),end_date:date=Query(...),baseline_start:date=Query(...),baseline_end:date=Query(...),variables:Optional[str]=Query(None),authorization:Optional[str]=Header(None)):
    _auth(authorization); _period(start_date,end_date); _period(baseline_start,baseline_end)
    if baseline_start>start_date or baseline_end>=start_date: raise HTTPException(422,"Baseline must end before assessment period starts")
    if (baseline_end-baseline_start).days<364: raise HTTPException(422,"Baseline must cover at least 365 calendar days")
    codes=_vars(variables); loc=await _location(climate_id)
    base=await _rows(loc["id"],baseline_start,baseline_end,codes); target=await _rows(loc["id"],start_date,end_date,codes)
    groups=defaultdict(list)
    for x in base:
        try: groups[(x["variable_code"],datetime.fromisoformat(x["observed_at"].replace("Z","+00:00")).month)].append(float(x["value"]))
        except (ValueError,TypeError,KeyError): continue
    result=[]
    for x in target:
        code=x["variable_code"]; month=datetime.fromisoformat(x["observed_at"].replace("Z","+00:00")).month; values=groups[(code,month)]
        if len(values)<30:
            result.append({**x,"anomaly_status":"insufficient_baseline","baseline_sample_count":len(values)}); continue
        mean=statistics.fmean(values); sd=statistics.pstdev(values); z=(float(x["value"])-mean)/sd if sd else None
        status="no_variability" if z is None else "unusually_high" if z>=2 else "unusually_low" if z<=-2 else "within_baseline_range"
        result.append({**x,"variable":VARIABLES[code],"baseline_month_mean":mean,"baseline_month_stddev":sd,"baseline_sample_count":len(values),"anomaly_z_score":round(z,3) if z is not None else None,"anomaly_status":status})
    return {"ok":True,"climate_id":climate_id,"assessment_period":{"start":start_date.isoformat(),"end":end_date.isoformat()},"baseline_period":{"start":baseline_start.isoformat(),"end":baseline_end.isoformat()},"method":"Calendar-month baseline z-score; population standard deviation; ±2 threshold; minimum 30 samples per variable/month.","count":len(result),"anomalies":result,"caveat":"Statistical anomaly screening only; not a drought, flood or agricultural impact declaration."}
