"""Authenticated CLIMATE-2 historical and anomaly API backed by production RPC."""
from __future__ import annotations
import os, logging, statistics, math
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
VARIABLES={"T2M":{"name":"Mean air temperature","category":"temperature","unit":"°C"},"T2M_MAX":{"name":"Maximum air temperature","category":"temperature","unit":"°C"},"T2M_MIN":{"name":"Minimum air temperature","category":"temperature","unit":"°C"},"PRECTOTCORR":{"name":"Precipitation","category":"rainfall","unit":"mm/day"},"RH2M":{"name":"Relative humidity","category":"humidity","unit":"%"},"WS2M":{"name":"Wind speed","category":"wind","unit":"m/s"},"ALLSKY_SFC_SW_DWN":{"name":"Downward shortwave solar radiation","category":"solar_radiation","unit":"kWh/m²/day"}}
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
async def _history(cid,start,end,codes):
 if not URL or not KEY: raise HTTPException(503,"Climate database is not configured")
 try:
  async with httpx.AsyncClient(timeout=20) as c:
   r=await c.post(URL+"/rest/v1/rpc/gaia_climate_get_history",headers={"apikey":KEY,"Authorization":"Bearer "+KEY,"Content-Type":"application/json"},json={"p_climate_id":cid,"p_start_date":start.isoformat(),"p_end_date":end.isoformat(),"p_variable_codes":codes})
  if r.status_code==404: raise HTTPException(503,"Production climate history RPC is unavailable")
  if r.status_code>=400:
   log.error("Climate history RPC HTTP %s",r.status_code)
   if r.status_code==400: raise HTTPException(422,"Invalid climate history request")
   raise HTTPException(503,"Climate history query unavailable")
  data=r.json()
  if not isinstance(data,dict): raise HTTPException(502,"Invalid climate history response")
  if data.get("error")=="climate_id_not_found": raise HTTPException(404,"ClimateID not found")
  if data.get("ok") is not True or not isinstance(data.get("observations"),list) or len(data["observations"])>5000: raise HTTPException(502,"Climate history response failed integrity validation")
  return data
 except HTTPException: raise
 except httpx.TimeoutException: raise HTTPException(504,"Climate data query timed out")
 except Exception:
  log.exception("Climate history RPC request failed"); raise HTTPException(503,"Climate data query unavailable")
def _enrich(rows):
 out=[]
 for row in rows:
  code=row.get("variable_code")
  if code in VARIABLES: out.append({**row,"variable":VARIABLES[code],"evidence_class":(row.get("metadata") or {}).get("evidence_class","unspecified")})
 return out
@router.get("/api/v1/climate/{climate_id}/history")
async def climate_history(climate_id:str,start_date:date=Query(...),end_date:date=Query(...),variables:Optional[str]=Query(None),authorization:Optional[str]=Header(None)):
 _auth(authorization); _period(start_date,end_date); codes=_vars(variables); data=await _history(climate_id,start_date,end_date,codes); rows=_enrich(data["observations"])
 return {"ok":True,"climate_id":climate_id,"location":data["location"],"period":{"start":start_date.isoformat(),"end":end_date.isoformat()},"variables":codes,"count":len(rows),"observations":rows,"evidence_note":"NASA POWER values are gridded source-derived estimates, not farm weather-station measurements."}
def _calculate_anomalies(base_rows,target_rows):
 groups=defaultdict(list)
 for row in base_rows:
  try:
   value=float(row["value"])
   if not math.isfinite(value): continue
   month=datetime.fromisoformat(row["observed_at"].replace("Z","+00:00")).month
   groups[(row["variable_code"],month)].append(value)
  except (ValueError,TypeError,KeyError): continue
 results=[]
 for row in target_rows:
  code=row.get("variable_code")
  if code not in VARIABLES: continue
  try:
   value=float(row["value"])
   if not statistics.isfinite(value): continue
   month=datetime.fromisoformat(row["observed_at"].replace("Z","+00:00")).month
  except (ValueError,TypeError,KeyError): continue
  vals=groups[(code,month)]
  if len(vals)<30:
   results.append({**row,"variable":VARIABLES[code],"anomaly_status":"insufficient_baseline","baseline_sample_count":len(vals)})
   continue
  mean=statistics.fmean(vals); sd=statistics.pstdev(vals); z=(value-mean)/sd if sd else None
  status="no_variability" if z is None else "unusually_high" if z>=2 else "unusually_low" if z<=-2 else "within_baseline_range"
  results.append({**row,"variable":VARIABLES[code],"baseline_month_mean":mean,"baseline_month_stddev":sd,"baseline_sample_count":len(vals),"anomaly_z_score":round(z,3) if z is not None else None,"anomaly_status":status})
 return results
@router.get("/api/v1/climate/{climate_id}/anomalies")
async def climate_anomalies(climate_id:str,start_date:date=Query(...),end_date:date=Query(...),baseline_start:date=Query(...),baseline_end:date=Query(...),variables:Optional[str]=Query(None),authorization:Optional[str]=Header(None)):
 _auth(authorization); _period(start_date,end_date); _period(baseline_start,baseline_end)
 if baseline_start>start_date or baseline_end>=start_date: raise HTTPException(422,"Baseline must end before assessment period starts")
 if (baseline_end-baseline_start).days<364: raise HTTPException(422,"Baseline must cover at least 365 calendar days")
 codes=_vars(variables); results=[]; location=None
 # The production RPC caps each response at 5,000 rows. Query each variable
 # independently so a multi-variable five-year baseline cannot overflow it.
 for code in codes:
  base=await _history(climate_id,baseline_start,baseline_end,[code])
  target=await _history(climate_id,start_date,end_date,[code])
  if location is None: location=target["location"]
  results.extend(_calculate_anomalies(base["observations"],target["observations"]))
 return {"ok":True,"climate_id":climate_id,"location":location,"assessment_period":{"start":start_date.isoformat(),"end":end_date.isoformat()},"baseline_period":{"start":baseline_start.isoformat(),"end":baseline_end.isoformat()},"variables":codes,"method":"Calendar-month baseline z-score; population standard deviation; ±2 threshold; minimum 30 daily samples per variable/month. Each variable is queried independently to respect the database RPC response cap.","count":len(results),"anomalies":results,"caveat":"Statistical anomaly screening only; not a drought, flood or agricultural impact declaration."}
