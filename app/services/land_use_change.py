"""Two-epoch ESA WorldCover categorical change screening; aligned local GeoTIFFs required."""
from __future__ import annotations
import hashlib,math
from pathlib import Path
from typing import Any
import numpy as np
import rasterio
from rasterio.mask import mask
from rasterio.warp import transform_geom
from app.services.earth_geometry import validate_polygon_geometry
WORLD_COVER_CLASSES={10:"tree_cover",20:"shrubland",30:"grassland",40:"cropland",50:"built_up",60:"bare_sparse_vegetation",70:"snow_ice",80:"permanent_water",90:"herbaceous_wetland",95:"mangroves",100:"moss_lichen"}
class LandUseDataError(ValueError): pass
def _hash(p:Path)->str:
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""): h.update(b)
    return h.hexdigest()
def analyse_land_cover_change(baseline_path:str,recent_path:str,geometry:dict[str,Any],*,baseline_year:int=2020,recent_year:int=2021)->dict[str,Any]:
    metrics=validate_polygon_geometry(geometry)
    if baseline_year>=recent_year: raise LandUseDataError("Recent year must follow baseline year.")
    bp,rp=Path(baseline_path),Path(recent_path)
    if not bp.is_file() or not rp.is_file(): raise LandUseDataError("Both configured land-cover GeoTIFF assets must exist.")
    bh,rh=_hash(bp),_hash(rp)
    with rasterio.open(bp) as b,rasterio.open(rp) as r:
        if not b.count or not r.count or b.crs is None or r.crs is None: raise LandUseDataError("Both rasters require a band and CRS.")
        if b.crs!=r.crs or b.transform!=r.transform or b.width!=r.width or b.height!=r.height: raise LandUseDataError("Epoch rasters must share CRS, grid and extent.")
        geom=transform_geom("OGC:CRS84",b.crs,geometry,precision=12)
        try: bm,_=mask(b,[geom],indexes=1,crop=True,filled=False,all_touched=False); rm,_=mask(r,[geom],indexes=1,crop=True,filled=False,all_touched=False)
        except ValueError as e: raise LandUseDataError("Parcel does not intersect both rasters.") from e
        bm=bm if bm.ndim==2 else bm[0]; rm=rm if rm.ndim==2 else rm[0]
        inside=~np.ma.getmaskarray(bm)|~np.ma.getmaskarray(rm); valid=inside&~np.ma.getmaskarray(bm)&~np.ma.getmaskarray(rm)
        total=int(inside.sum())
        if not valid.any(): raise LandUseDataError("No paired valid pixels inside parcel.")
        before=bm.data[valid].astype("int64"); after=rm.data[valid].astype("int64"); allowed=np.array(sorted(WORLD_COVER_CLASSES))
        known=np.isin(before,allowed)&np.isin(after,allowed); unknown=int((~known).sum()); before=before[known]; after=after[known]
        transitions={}
        for x,y in zip(before.tolist(),after.tolist()):
            key=f"{WORLD_COVER_CLASSES[int(x)]}__to__{WORLD_COVER_CLASSES[int(y)]}"; transitions[key]=transitions.get(key,0)+1
        changed=int((before!=after).sum()); stable=len(before)-changed
        base_counts={name:int((before==code).sum()) for code,name in WORLD_COVER_CLASSES.items()}
        recent_counts={name:int((after==code).sum()) for code,name in WORLD_COVER_CLASSES.items()}
        coverage=round(len(before)/total*100,2) if total else 0
        lat=sum(float(p[1]) for p in geometry["coordinates"][0][:-1])/max(1,len(geometry["coordinates"][0])-1)
        px=abs(b.transform.a*b.transform.e)*(111320.0**2)*max(.01,math.cos(math.radians(lat))) if b.crs.is_geographic else abs(b.transform.a*b.transform.e)
        complete=coverage>=99.9 and unknown==0
        return {"engine":"land_use","baseline":{"year":baseline_year,"source":"ESA WorldCover categorical map","sha256":bh},"recent":{"year":recent_year,"source":"ESA WorldCover categorical map","sha256":rh},"class_schema":"ESA WorldCover 11-class map","class_counts_baseline":base_counts,"class_counts_recent":recent_counts,"transition_pixel_counts":transitions,"paired_valid_pixel_count":len(before),"unknown_class_pixel_count":unknown,"valid_coverage_pct":coverage,"stable_pixel_count":stable,"changed_pixel_count":changed,"changed_pixel_percentage":round(changed/len(before)*100,2) if len(before) else None,"indicative_changed_area_ha":round(changed*px/10000,4) if complete else None,"indicative_parcel_area_ha":round(metrics["approximate_area_m2"]/10000,4),"quality_status":"valid" if complete else "partial","source_comparability_warning":"ESA WorldCover 2020 v100 and 2021 v200 use different algorithm versions; apparent transitions can include algorithm differences and are not proof of real conversion.","legal_warning":"Land-cover transitions do not establish ownership, legality, deforestation date or EUDR compliance."}
