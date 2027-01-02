"""Consistent multi-year Copernicus CGLS-LC100 Collection 3 change analysis.

Only annual maps from the same CGLS collection/schema are compared. The
processor rejects missing/unknown classes and does not infer legal conversion.
"""
from __future__ import annotations
import hashlib,math
from pathlib import Path
from typing import Any
import numpy as np
import rasterio
from rasterio.mask import mask
from rasterio.features import geometry_mask
from rasterio.warp import transform_geom,transform_bounds
from app.services.earth_geometry import validate_polygon_geometry

CGLS_CLASSES={
111:"closed_forest_evergreen_needleleaf",112:"closed_forest_evergreen_broadleaf",
113:"closed_forest_deciduous_needleleaf",114:"closed_forest_deciduous_broadleaf",
115:"closed_forest_mixed",116:"closed_forest_unknown",
121:"open_forest_evergreen_needleleaf",122:"open_forest_evergreen_broadleaf",
123:"open_forest_deciduous_needleleaf",124:"open_forest_deciduous_broadleaf",
125:"open_forest_mixed",126:"open_forest_unknown",20:"shrubland",
30:"herbaceous_vegetation",40:"cropland",50:"built_up",60:"bare_sparse_vegetation",
70:"snow_ice",80:"permanent_inland_water",90:"herbaceous_wetland",100:"moss_lichen",200:"open_sea"}
class LandUseDataError(ValueError):pass
def _hash(p:Path)->str:
 h=hashlib.sha256()
 with p.open("rb") as f:
  for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
 return h.hexdigest()
def analyse_land_cover_change(baseline_path:str,recent_path:str,geometry:dict[str,Any],*,baseline_year:int=2015,recent_year:int=2019)->dict[str,Any]:
 validate_polygon_geometry(geometry)
 if not (2015<=baseline_year<recent_year<=2019):raise LandUseDataError("CGLS Collection 3 supports comparison years 2015–2019 only.")
 bp,rp=Path(baseline_path),Path(recent_path)
 if not bp.is_file() or not rp.is_file():raise LandUseDataError("Both staged CGLS-LC100 Collection 3 GeoTIFF assets must exist.")
 bh,rh=_hash(bp),_hash(rp)
 with rasterio.open(bp) as b,rasterio.open(rp) as r:
  if not b.count or not r.count or b.crs is None or r.crs is None:raise LandUseDataError("Both rasters require a band and CRS.")
  if b.crs!=r.crs or b.transform!=r.transform or b.width!=r.width or b.height!=r.height:raise LandUseDataError("CGLS epoch rasters must share CRS, grid and extent.")
  ring=geometry["coordinates"][0];west=min(float(p[0]) for p in ring);east=max(float(p[0]) for p in ring);south=min(float(p[1]) for p in ring);north=max(float(p[1]) for p in ring)
  parcel_bounds=transform_bounds("OGC:CRS84",b.crs,west,south,east,north,densify_pts=21)
  rb=b.bounds;tol=1e-9
  if parcel_bounds[0]<rb.left-tol or parcel_bounds[1]<rb.bottom-tol or parcel_bounds[2]>rb.right+tol or parcel_bounds[3]>rb.top+tol:raise LandUseDataError("CGLS Africa raster does not fully cover parcel.")
  geom=transform_geom("OGC:CRS84",b.crs,geometry,precision=12)
  try:bm,b_transform=mask(b,[geom],indexes=1,crop=True,filled=False,all_touched=False);rm,r_transform=mask(r,[geom],indexes=1,crop=True,filled=False,all_touched=False)
  except ValueError as e:raise LandUseDataError("Parcel does not intersect both CGLS rasters.") from e
  bm=bm if bm.ndim==2 else bm[0];rm=rm if rm.ndim==2 else rm[0]
  if bm.shape!=rm.shape or b_transform!=r_transform:raise LandUseDataError("Masked CGLS epochs are not aligned.")
  parcel_pixels=geometry_mask([geom],out_shape=bm.shape,transform=b_transform,invert=True,all_touched=False)
  paired=parcel_pixels&~np.ma.getmaskarray(bm)&~np.ma.getmaskarray(rm)
  total=int(parcel_pixels.sum())
  if not paired.any():raise LandUseDataError("No paired valid CGLS pixels inside parcel.")
  before=bm.data[paired].astype("int64");after=rm.data[paired].astype("int64")
  valid=np.isin(before,list(CGLS_CLASSES))&np.isin(after,list(CGLS_CLASSES))
  unknown=int((~valid).sum());before=before[valid];after=after[valid]
  transitions={}
  for old,new in zip(before.tolist(),after.tolist()):
   key=f"{CGLS_CLASSES[int(old)]}__to__{CGLS_CLASSES[int(new)]}";transitions[key]=transitions.get(key,0)+1
  changed=int((before!=after).sum());stable=len(before)-changed
  before_counts={name:int((before==code).sum()) for code,name in CGLS_CLASSES.items()}
  after_counts={name:int((after==code).sum()) for code,name in CGLS_CLASSES.items()}
  coverage=round(len(before)/total*100,2) if total else 0
  lat=sum(float(p[1]) for p in geometry["coordinates"][0][:-1])/max(1,len(geometry["coordinates"][0])-1)
  pixel_area=abs(b.transform.a*b.transform.e)*(111320**2)*max(.01,math.cos(math.radians(lat))) if b.crs.is_geographic else abs(b.transform.a*b.transform.e)
  complete=coverage>=99.999 and unknown==0
  return {"engine":"land_use","source":"Copernicus Global Land Service CGLS-LC100 Collection 3","collection":"v3.0.1","baseline":{"year":baseline_year,"sha256":bh,"processing_mode":"base" if baseline_year==2015 else "consolidated"},"recent":{"year":recent_year,"sha256":rh,"processing_mode":"near_real_time" if recent_year==2019 else "consolidated"},"class_schema":"FAO LCCS CGLS-LC100 23-class discrete map","class_counts_baseline":before_counts,"class_counts_recent":after_counts,"transition_pixel_counts":transitions,"paired_valid_pixel_count":len(before),"unknown_class_pixel_count":unknown,"valid_coverage_pct":coverage,"stable_pixel_count":stable,"changed_pixel_count":changed,"changed_pixel_percentage":round(changed/len(before)*100,2) if len(before) else None,"indicative_changed_area_ha":round(changed*pixel_area/10000,4) if complete else None,"quality_status":"valid" if complete else "partial","spatial_resolution_m":100,"temporal_warning":"CGLS Collection 3 uses consistent temporal post-processing for 2015–2019. The 2019 map is near-real-time; its change interpretation and confidence differ from consolidated years. Respect the supplied Change Confidence layer where available.","resolution_warning":"100 m pixels are not field-boundary resolution. Small fragmented fields below about 0.5 ha can be difficult to classify; the product documentation specifically notes cropland commission/omission risks in Nigeria and Ghana.", "legal_warning":"Class transitions are screening evidence only; they do not establish ownership, legality, deforestation date, or EUDR compliance."}
