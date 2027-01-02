"""Bounded GitHub Actions queue consumer for NASA POWER and land-use jobs."""
from __future__ import annotations
import asyncio,hashlib,json,logging,os,socket,tempfile
from datetime import datetime,timezone,timedelta
from pathlib import Path
from typing import Any
import httpx
from app.services.nasa_power import analyse_parcel_climate,ClimateDataError
from app.services.land_use_change import analyse_land_cover_change,LandUseDataError
from app.services.earth_geometry import validate_polygon_geometry,GeometryValidationError
from app.services.cgls_catalog import download_cgls_pair,CGLSAssetError
from app.services.dynamic_world import analyse_dynamic_world_timeseries,DynamicWorldError
logging.basicConfig(level=os.getenv("LOG_LEVEL","INFO").upper()); log=logging.getLogger("gaia.earth.land_climate")
SUPABASE_URL=os.environ["SUPABASE_URL"].rstrip("/"); SERVICE_KEY=os.environ["SUPABASE_SERVICE_KEY"]
WORKER_ID=os.getenv("LAND_CLIMATE_WORKER_ID",f"{socket.gethostname()}-land-climate"); BATCH_SIZE=max(1,min(5,int(os.getenv("LAND_CLIMATE_BATCH_SIZE","2"))))
CGLS_CACHE_DIR=tempfile.TemporaryDirectory(prefix="gaia-cgls-batch-")
CGLS_ASSET_CACHE=None
class JobError(Exception):
    def __init__(self,code:str,message:str,retryable:bool=False): super().__init__(message); self.code=code; self.retryable=retryable
def hdr(prefer=None):
    h={"apikey":SERVICE_KEY,"Authorization":f"Bearer {SERVICE_KEY}","Content-Type":"application/json","Accept":"application/json"}
    if prefer:h["Prefer"]=prefer
    return h
async def rest(c,method,path,params=None,payload=None,prefer=None):
    try:r=await c.request(method,f"{SUPABASE_URL}/rest/v1/{path}",headers=hdr(prefer),params=params,json=payload)
    except (httpx.TimeoutException,httpx.NetworkError) as e:raise JobError("upstream_unavailable",type(e).__name__,True) from e
    if r.status_code in (408,429,500,502,503,504):raise JobError("upstream_error",f"HTTP {r.status_code}",True)
    if r.status_code>=400:raise JobError("database_rejected",f"HTTP {r.status_code}")
    return r.json() if r.content else []
async def claim(c): 
    rows=await rest(c,"POST","rpc/claim_land_climate_jobs",payload={"p_worker_id":WORKER_ID,"p_batch_size":BATCH_SIZE})
    return rows if isinstance(rows,list) else []
async def geometry(c,j):
    farms=await rest(c,"GET","farms",{"select":"id,user_id,boundary","id":f"eq.{j['farm_id']}","limit":"1"})
    if not farms or str(farms[0].get("user_id"))!=str(j["owner_id"]):raise JobError("farm_owner_mismatch","Farm is missing or not owned by job owner")
    g=farms[0].get("boundary")
    if j.get("plot_id"):
        plots=await rest(c,"GET","farm_plots",{"select":"id,farm_id,polygon","id":f"eq.{j['plot_id']}","farm_id":f"eq.{j['farm_id']}","limit":"1"})
        if not plots:raise JobError("plot_not_found","Plot does not belong to farm")
        g=plots[0].get("polygon")
    try:validate_polygon_geometry(g)
    except (GeometryValidationError,TypeError) as e:raise JobError("invalid_geometry",str(e)) from e
    return g
async def process(c,j):
    g=await geometry(c,j); p=j.get("request_payload") or {}; engine=j["engine"]
    if engine=="climate":
        try: result=await analyse_parcel_climate(c,g,start_year=int(p.get("start_year",2015)),end_year=int(p["end_year"]) if p.get("end_year") else None)
        except ClimateDataError as e:raise JobError("climate_invalid",str(e)) from e
        evidence=[{"evidence_type":"nasa_power_monthly_climate","source_name":"NASA POWER Monthly Point API","source_record_id":None,"acquisition_at":datetime.now(timezone.utc).isoformat(),"spatial_resolution_m":None,"valid_pixel_percentage":None,"source_version":"NASA POWER API; GAIA adapter v1","metadata":{"period":result["period"],"parameters":result["parameters"],"parcel_location":result["parcel_location"],"spatial_method":result["spatial_method"],"source_response_sha256":result["source_response_sha256"]}}]
    elif engine=="land_use":
        if p.get("dataset")=="dynamic_world":
            try:
                result=await asyncio.to_thread(analyse_dynamic_world_timeseries,g,
                    start_year=int(p.get("start_year",2020)),end_year=int(p.get("end_year",2026)),
                    confidence_threshold=float(p.get("confidence_threshold",0.60)))
            except DynamicWorldError as e:raise JobError("dynamic_world_invalid_or_not_configured",str(e)) from e
            evidence=[{"evidence_type":"dynamic_world_annual_land_cover","source_name":"Google / WRI Dynamic World V1","source_record_id":None,
                "acquisition_at":datetime.now(timezone.utc).isoformat(),"spatial_resolution_m":10,
                "valid_pixel_percentage":None,"source_version":"GOOGLE/DYNAMICWORLD/V1",
                "metadata":{"period":result["period"],"method":result["method"],"limitations":result["limitations"]}}]
        else:
            if int(p.get("baseline_year",2015))!=2015 or int(p.get("recent_year",2019))!=2019:raise JobError("land_use_years_unsupported","CGLS adapter currently compares validated 2015 base and 2019 near-real-time epochs only.")
            global CGLS_ASSET_CACHE
            try:
                if CGLS_ASSET_CACHE is None:
                    CGLS_ASSET_CACHE=await download_cgls_pair(c,g,Path(CGLS_CACHE_DIR.name))
                bp,rp,asset_meta=CGLS_ASSET_CACHE
                result=await asyncio.to_thread(analyse_land_cover_change,bp,rp,g,baseline_year=2015,recent_year=2019)
                result["source_assets"]=asset_meta
            except CGLSAssetError as e:raise JobError("cgls_assets_unavailable",str(e)) from e
            except LandUseDataError as e:raise JobError("land_use_invalid",str(e)) from e
            evidence=[{"evidence_type":"copernicus_cgls_lc100_change","source_name":"Copernicus CGLS-LC100 Collection 3 land-cover maps","source_record_id":None,"acquisition_at":datetime.now(timezone.utc).isoformat(),"spatial_resolution_m":100,"valid_pixel_percentage":result["valid_coverage_pct"],"source_version":f"CGLS-LC100 Collection 3 {result['baseline']['year']} / {result['recent']['year']}","metadata":{"baseline":result["baseline"],"recent":result["recent"],"source_assets":result["source_assets"],"class_schema":result["class_schema"],"temporal_warning":result["temporal_warning"]}}]
    else:raise JobError("unsupported_engine",engine)
    json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False)
    await rest(c,"POST","earth_intelligence_results",{"on_conflict":"job_id"},{"job_id":str(j["id"]),"engine":engine,"schema_version":"1.0.0","result_payload":result,"confidence":None,"quality_status":result["quality_status"]},"resolution=merge-duplicates,return=minimal")
    await rest(c,"DELETE","earth_intelligence_evidence",{"job_id":f"eq.{j['id']}"} ,prefer="return=minimal")
    for e in evidence:
        raw=json.dumps(e,sort_keys=True,separators=(",",":"),allow_nan=False)
        e.update({"job_id":str(j["id"]),"processed_at":datetime.now(timezone.utc).isoformat(),"content_sha256":hashlib.sha256(raw.encode()).hexdigest()})
        await rest(c,"POST","earth_intelligence_evidence",payload=e,prefer="return=minimal")
    done=await rest(c,"PATCH","earth_intelligence_jobs",{"id":f"eq.{j['id']}","status":"eq.running","locked_by":f"eq.{WORKER_ID}"},{"status":"succeeded","completed_at":datetime.now(timezone.utc).isoformat(),"updated_at":datetime.now(timezone.utc).isoformat(),"locked_at":None,"locked_by":None,"error_code":None,"error_message":None},"return=representation")
    if not done:raise JobError("lease_lost","Job lease lost before completion",True)
async def fail(c,j,e):
    n=int(j.get("attempts") or 1); maximum=int(j.get("max_attempts") or 4); terminal=(not e.retryable or n>=maximum)
    patch={"status":"failed","error_code":e.code[:100],"error_message":str(e)[:1000],"updated_at":datetime.now(timezone.utc).isoformat(),"locked_at":None,"locked_by":None}
    if terminal:patch.update({"attempts":maximum,"available_at":"2099-01-01T00:00:00Z","completed_at":datetime.now(timezone.utc).isoformat()})
    else:patch["available_at"]=(datetime.now(timezone.utc)+timedelta(seconds=min(1800,30*2**max(0,n-1)))).isoformat()
    await rest(c,"PATCH","earth_intelligence_jobs",{"id":f"eq.{j['id']}","status":"eq.running","locked_by":f"eq.{WORKER_ID}"},patch,"return=minimal")
    log.error("job=%s engine=%s error=%s terminal=%s",j["id"],j.get("engine"),e.code,terminal)
async def main():
    async with httpx.AsyncClient(timeout=httpx.Timeout(120,connect=15)) as c:
        jobs=await claim(c); log.info("claimed=%s",len(jobs))
        for j in jobs:
            try:await process(c,j);log.info("completed job=%s engine=%s",j["id"],j["engine"])
            except JobError as e:await fail(c,j,e)
            except Exception as e:log.exception("unexpected job=%s",j.get("id"));await fail(c,j,JobError("unexpected_worker_error",type(e).__name__,True))
if __name__=="__main__":
    if not SUPABASE_URL or not SERVICE_KEY:raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_KEY are required")
    asyncio.run(main())
