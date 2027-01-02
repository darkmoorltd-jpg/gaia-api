"""NASA POWER monthly parcel climate estimates; centroid grid-cell, not zonal."""
from __future__ import annotations
import calendar,hashlib,json,math
from datetime import date
from typing import Any
import httpx
from shapely.geometry import shape
NASA_POWER_MONTHLY_URL="https://power.larc.nasa.gov/api/temporal/monthly/point"
PARAMETERS="T2M,T2M_MAX,T2M_MIN,PRECTOTCORR,ALLSKY_SFC_SW_DWN,RH2M,WS2M"
class ClimateDataError(ValueError): pass
def parcel_centroid(g:dict[str,Any])->tuple[float,float]:
    """Return an interior representative point so concave parcels do not sample outside."""
    try:
        polygon=shape(g)
        if polygon.geom_type!="Polygon" or polygon.is_empty or not polygon.is_valid:
            raise ClimateDataError("A valid saved GeoJSON Polygon is required.")
        point=polygon.representative_point()
        lon,lat=float(point.x),float(point.y)
    except ClimateDataError:
        raise
    except Exception as exc:
        raise ClimateDataError("Polygon geometry could not be converted to a representative point.") from exc
    if not(math.isfinite(lon) and math.isfinite(lat) and -180<=lon<=180 and -90<=lat<=90):
        raise ClimateDataError("Representative point is outside WGS84.")
    return lon,lat

async def analyse_parcel_climate(client:httpx.AsyncClient,geometry:dict[str,Any],*,start_year:int=2015,end_year:int|None=None)->dict[str,Any]:
    today=date.today(); latest_complete_year=today.year-1 if today.month>=4 else today.year-2; end_year=end_year or latest_complete_year
    if start_year<1984 or end_year>latest_complete_year or start_year>end_year or end_year-start_year>30: raise ClimateDataError("Use completed years between 1984 and last year; maximum 30 years.")
    lon,lat=parcel_centroid(geometry)
    params={"parameters":PARAMETERS,"community":"AG","longitude":f"{lon:.6f}","latitude":f"{lat:.6f}","start":str(start_year),"end":str(end_year),"format":"JSON"}
    try: response=await client.get(NASA_POWER_MONTHLY_URL,params=params,timeout=90)
    except (httpx.TimeoutException,httpx.NetworkError) as e: raise RuntimeError(f"NASA POWER unavailable: {type(e).__name__}") from e
    if response.status_code in (408,429,500,502,503,504): raise RuntimeError(f"NASA POWER temporary HTTP {response.status_code}")
    if response.status_code!=200: raise ClimateDataError(f"NASA POWER rejected request HTTP {response.status_code}")
    raw=response.json(); pd=raw.get("properties",{}).get("parameter",{})
    if not isinstance(pd,dict): raise ClimateDataError("NASA POWER response lacks parameter time series.")
    parsed={}
    for name in PARAMETERS.split(","):
        parsed[name]={}
        for k,v in (pd.get(name,{}) or {}).items():
            try:
                n=float(v)
                if math.isfinite(n) and n>-900: parsed[name][str(k)]=n
            except (ValueError,TypeError): pass
    keys=sorted(k for k in set().union(*(set(v) for v in parsed.values())) if len(k)==6 and k[4:6] in {f"{m:02d}" for m in range(1,13)})
    if not keys: raise ClimateDataError("NASA POWER returned no usable monthly records.")
    rows=[{"month":k,**{n:parsed[n].get(k) for n in parsed}} for k in keys]
    for row in rows:
        if row["PRECTOTCORR"] is not None:
            row["PRECTOTCORR_monthly_total_mm"]=round(row["PRECTOTCORR"]*calendar.monthrange(int(row["month"][:4]),int(row["month"][4:6]))[1],2)
    annual={}
    month_climatology={}
    for month in range(1,13):
        mrows=[r for r in rows if int(r["month"][4:6])==month]
        rain_m=[r["PRECTOTCORR_monthly_total_mm"] for r in mrows if r.get("PRECTOTCORR_monthly_total_mm") is not None]
        temp_m=[r["T2M"] for r in mrows if r["T2M"] is not None]
        month_climatology[f"{month:02d}"]={"mean_precipitation_total_mm":round(sum(rain_m)/len(rain_m),2) if rain_m else None,"mean_temperature_c":round(sum(temp_m)/len(temp_m),2) if temp_m else None,"years_with_rainfall_data":len(rain_m),"years_with_temperature_data":len(temp_m)}
    for y in sorted({k[:4] for k in keys}):
        yr=[r for r in rows if r["month"].startswith(y)]
        rain=[r["PRECTOTCORR_monthly_total_mm"] for r in yr if r.get("PRECTOTCORR_monthly_total_mm") is not None]
        temp=[r["T2M"] for r in yr if r["T2M"] is not None]
        annual[y]={"precipitation_total_mm":round(sum(rain),2) if rain else None,"mean_temperature_c":round(sum(temp)/len(temp),2) if temp else None,"months_with_rainfall_data":len(rain),"months_with_temperature_data":len(temp)}
    rain=[r["PRECTOTCORR"] for r in rows if r["PRECTOTCORR"] is not None]; temp=[r["T2M"] for r in rows if r["T2M"] is not None]
    solar=[r["ALLSKY_SFC_SW_DWN"] for r in rows if r["ALLSKY_SFC_SW_DWN"] is not None]
    season_groups={}
    for row in rows:
        year=int(row["month"][:4]); month=int(row["month"][4:6])
        if month in (12,1,2): season="DJF"; season_year=year+1 if month==12 else year
        elif month in (3,4,5): season="MAM"; season_year=year
        elif month in (6,7,8): season="JJA"; season_year=year
        else: season="SON"; season_year=year
        season_groups.setdefault(f"{season_year}-{season}",[]).append(row)
    seasonal={}
    for label,group in sorted(season_groups.items()):
        rain_s=[r["PRECTOTCORR_monthly_total_mm"] for r in group if r.get("PRECTOTCORR_monthly_total_mm") is not None]
        temp_s=[r["T2M"] for r in group if r["T2M"] is not None]
        seasonal[label]={"precipitation_total_mm":round(sum(rain_s),2) if len(rain_s)==3 else None,"mean_temperature_c":round(sum(temp_s)/len(temp_s),2) if len(temp_s)==3 else None,"valid_rainfall_months":len(rain_s),"valid_temperature_months":len(temp_s)}
    digest=hashlib.sha256(json.dumps(raw,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
    full=sum(1 for v in annual.values() if v["months_with_rainfall_data"]>=10 and v["months_with_temperature_data"]>=10)
    return {"engine":"climate","source":"NASA POWER Monthly Point API","source_url":NASA_POWER_MONTHLY_URL,"community":"AG","parameters":list(parsed),"period":{"start_year":start_year,"end_year":end_year},"parcel_location":{"longitude":round(lon,6),"latitude":round(lat,6)},"spatial_method":"polygon_representative_point_to_nearest_POWER_grid_cell","nominal_grid_resolution":"approximately_0.5_x_0.625_degree_for_meteorological_parameters; approximately_1_degree_for_solar_parameters","spatial_limitation":"Representative grid-cell time series, not parcel-wide zonal statistics; small parcels can share a grid cell.","monthly_records":rows,"annual_summaries":annual,"seasonal_summaries":seasonal,"monthly_climatology":month_climatology,"summary":{"mean_daily_precipitation_rate_mm_day":round(sum(rain)/len(rain),3) if rain else None,"mean_temperature_c":round(sum(temp)/len(temp),2) if temp else None,"mean_all_sky_solar_radiation":round(sum(solar)/len(solar),2) if solar else None,"valid_month_count":len(keys),"complete_year_count":full},"quality_status":"valid" if full>=max(1,(end_year-start_year+1)*.8) else "partial","source_response_sha256":digest,"interpretation_warning":"Gridded meteorological estimate, not a farm weather-station measurement or crop-specific forecast."}
