"""SoilID SoilGrids Nigeria raster ingestion worker.

Run with a reviewed JSON manifest. Requires a private Supabase Storage bucket.
No values, scale factors, CRS, or units are inferred when source metadata is absent.
"""
from __future__ import annotations
import argparse, hashlib, json, os, re, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from pystac import Item, Asset, MediaType, Link

import numpy as np
import requests
import rasterio
from rasterio.windows import from_bounds
from rasterio.warp import transform_bounds

BASE = "https://files.isric.org/soilgrids/latest/data"
DOC = "https://docs.isric.org/globaldata/soilgrids/SoilGrids_faqs_01.html"
LICENSE = "https://creativecommons.org/licenses/by/4.0/"
ATTRIBUTION = "Poggio et al. (2021), SoilGrids 2.0, ISRIC - World Soil Information; CC BY 4.0."
DEPTHS = {"0-5cm": (0,5), "5-15cm": (5,15), "15-30cm": (15,30),
          "30-60cm": (30,60), "60-100cm": (60,100), "100-200cm": (100,200)}
# ISRIC's published mapped units and integer-to-conventional conversion divisors.
UNITS = {"bdod": ("kg/dm3",100), "cec": ("cmol(c)/kg",10),
         "clay": ("percent",10), "silt": ("percent",10), "sand": ("percent",10),
         "nitrogen": ("g/kg",100), "soc": ("g/kg",10), "phh2o": ("pH",10)}
STATS = {"Q05":"Q05", "Q0.05":"Q05", "Q0.5":"Q50", "Q50":"Q50",
         "Q0.95":"Q95", "Q95":"Q95", "mean":"mean"}

def sha256_file(path: Path) -> str:
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024), b""): h.update(chunk)
    return h.hexdigest()

def discover_manifest(session=requests):
    """Discover actual advertised VRT names; do not fabricate layer availability."""
    found={}
    for prop in UNITS:
        url=f"{BASE}/{prop}/"
        r=session.get(url, timeout=45); r.raise_for_status()
        found[prop]=sorted(set(re.findall(r"href=['\"]([^'\"]+\.vrt)['\"]",r.text)))
    return {"source":"ISRIC SoilGrids WebDAV","base_url":BASE,
            "discovered_at":datetime.now(timezone.utc).isoformat(),"vrt_files":found}

def validate_quantile_order(arrays, nodata=None):
    """arrays keyed Q05/Q50/Q95; returns counts and raises on any valid-cell inversion."""
    if not all(k in arrays for k in ("Q05","Q50","Q95")):
        return {"status":"partial","reason":"quantile_triplet_incomplete"}
    a,b,c=(np.asarray(arrays[k],dtype="float64") for k in ("Q05","Q50","Q95"))
    valid=np.isfinite(a)&np.isfinite(b)&np.isfinite(c)
    if nodata is not None: valid &= (a!=nodata)&(b!=nodata)&(c!=nodata)
    bad=valid & ((a>b)|(b>c))
    count=int(valid.sum())
    if int(bad.sum()): raise ValueError(f"quantile ordering failed: {int(bad.sum())} cells")
    return {"status":"passed","valid_cells":count,"violations":0}

def validate_texture(arrays, nodata=None, tolerance=3.0):
    """Check sand+silt+clay in published percent units; never silently renormalize."""
    if not all(k in arrays for k in ("sand","silt","clay")):
        return {"status":"partial","reason":"texture_triplet_incomplete"}
    a,b,c=(np.asarray(arrays[k],dtype="float64") for k in ("sand","silt","clay"))
    valid=np.isfinite(a)&np.isfinite(b)&np.isfinite(c)
    if nodata is not None: valid &= (a!=nodata)&(b!=nodata)&(c!=nodata)
    err=np.abs((a+b+c)-100.0)
    bad=valid & (err>tolerance)
    n=int(valid.sum())
    if n and float(bad.sum())/n > 0.01:
        raise ValueError(f"texture closure failed: {int(bad.sum())}/{n} cells exceed {tolerance} pp")
    return {"status":"passed" if n else "partial","valid_cells":n,
            "max_abs_closure_error_pp":float(np.nanmax(err[valid])) if n else None,
            "cells_over_tolerance":int(bad.sum())}


def validate_grouped_qa(layers):
    """Run QA across matching property/depth groups.

    layers maps (property_code, depth_label, statistic_code) to arrays already
    converted to conventional units. Incomplete groups remain partial.
    """
    report={}
    groups={}
    for (prop,depth,stat),arr in layers.items():
        groups.setdefault((prop,depth),{})[stat]=arr
    for (prop,depth),stats in groups.items():
        if all(s in stats for s in ("Q05","Q50","Q95")):
            report[f"{prop}/{depth}/quantiles"]=validate_quantile_order(
                {s:stats[s] for s in ("Q05","Q50","Q95")})
        else:
            report[f"{prop}/{depth}/quantiles"]={"status":"partial","reason":"quantile_triplet_incomplete"}
    for depth in sorted({d for _,d,_ in layers}):
        stats_by_property={}
        for (prop,d,stat),arr in layers.items():
            if d==depth and stat=="Q50": stats_by_property[prop]=arr
        if all(p in stats_by_property for p in ("sand","silt","clay")):
            report[f"texture/{depth}"]=validate_texture(
                {p:stats_by_property[p] for p in ("sand","silt","clay")})
        else:
            report[f"texture/{depth}"]={"status":"partial","reason":"sand_silt_clay_triplet_incomplete"}
    return report

def inspect_and_clip(url, output, aoi, expected_resolution_m=250):
    """Extract Nigeria bounds while retaining source CRS/grid; no reprojection/resampling."""
    vsi="/vsicurl/"+url
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".vrt,.tif,.tiff"):
        with rasterio.open(vsi) as src:
            if not src.crs: raise ValueError("source raster has no CRS")
            if src.count != 1: raise ValueError("expected single-band soil property layer")
            bounds=transform_bounds("EPSG:4326",src.crs,*aoi,densify_pts=41)
            win=from_bounds(*bounds,transform=src.transform).round_offsets().round_lengths()
            win=win.intersection(rasterio.windows.Window(0,0,src.width,src.height))
            if win.width<=0 or win.height<=0: raise ValueError("Nigeria AOI has no raster intersection")
            data=src.read(1,window=win,masked=False)
            nodata=src.nodata
            valid=np.isfinite(data)
            if nodata is not None: valid &= data!=nodata
            if not valid.any(): raise ValueError("Nigeria subset contains no valid cells")
            rx,ry=abs(src.transform.a),abs(src.transform.e)
            if src.crs.is_geographic:
                expected_deg=expected_resolution_m/111320.0
                tolerance=max(0.00001,expected_deg*0.03)
                if abs(rx-expected_deg)>tolerance or abs(ry-expected_deg)>tolerance:
                    raise ValueError(f"unexpected geographic pixel size {rx} x {ry}; expected ~{expected_deg} degrees for nominal {expected_resolution_m} m")
            else:
                axis=src.crs.axis_info
                unit_to_m=float(axis[0].unit_conversion_factor) if axis else 1.0
                expected_native=expected_resolution_m/unit_to_m
                if abs(rx-expected_native)>max(1,expected_native*0.02) or abs(ry-expected_native)>max(1,expected_native*0.02):
                    raise ValueError(f"unexpected projected pixel size {rx} x {ry}; expected ~{expected_native} native units")
            scales=src.scales or (1.0,)
            offsets=src.offsets or (0.0,)
            scale=float(scales[0]); offset=float(offsets[0])
            tags=src.tags(1)
            # ISRIC documents conversion divisors, while GeoTIFF band scale is often 1.
            # Use the documented divisor as stored integer -> conventional unit factor.
            profile=src.profile.copy()
            profile.update(driver="GTiff",height=int(win.height),width=int(win.width),
                           transform=rasterio.windows.transform(win,src.transform),
                           compress="DEFLATE",tiled=True,bigtiff="IF_SAFER")
            with rasterio.open(output,"w",**profile) as dst:
                dst.write(data,1); dst.update_tags(1,**tags)
            native_bounds=list(rasterio.windows.bounds(win,src.transform))
            wgs84_bounds=transform_bounds(src.crs,"EPSG:4326",*native_bounds,densify_pts=21)
            return {"crs":src.crs.to_string(),"pixel_x":rx,"pixel_y":ry,
                    "width":int(win.width),"height":int(win.height),
                    "nodata":str(nodata) if nodata is not None else None,
                    "geotransform":list(rasterio.windows.transform(win,src.transform))[:6],
                    "band_scale":scale,"band_offset":offset,
                    "valid_fraction":float(valid.sum()/valid.size),
                    "native_bounds":native_bounds,"bounds_wgs84":list(wgs84_bounds)}


def stac_item(row, stac_href):
    ring=row["coverage_geojson"]["coordinates"][0]
    xs=[p[0] for p in ring]; ys=[p[1] for p in ring]
    item=Item(id=row["asset_key"].replace("/","-"), geometry=row["coverage_geojson"],
              bbox=[min(xs),min(ys),max(xs),max(ys)],
              datetime=datetime.fromisoformat(row["processed_at"].replace("Z","+00:00")),
              properties={"title":row["asset_key"],"platform":"ISRIC SoilGrids 2.0",
                          "license":"CC-BY-4.0","proj:code":row["native_crs"],
                          "gsd":250,
                          "soil:property":row["property_code"],"soil:statistic":row["statistic_code"],
                          "soil:depth_top_cm":row["depth_top_cm"],"soil:depth_bottom_cm":row["depth_bottom_cm"],
                          "gaia:evidence_status":"mapped_estimate","gaia:sha256":row["sha256"],
                          "gaia:scale_factor":row["scale_factor"],"gaia:offset":row["offset_value"],
                          "gaia:nodata":row["nodata_value"],"providers":[{"name":"ISRIC - World Soil Information"}]})
    item.add_asset("data",Asset(href=row["object_uri"],media_type=MediaType.GEOTIFF,
                                roles=["data"],extra_fields={"file:size":row["byte_size"],
                                "checksum:multihash":"1220"+row["sha256"]}))
    item.add_link(Link("self",stac_href,media_type=MediaType.JSON))
    return item.to_dict()

def verify_object(base,key,bucket,obj,expected_sha,expected_size):
    url=f"{base}/storage/v1/object/authenticated/{quote(bucket)}/{quote(obj,safe='/')}"
    h={"apikey":key,"Authorization":f"Bearer {key}"}
    r=requests.get(url,headers=h,stream=True,timeout=300); r.raise_for_status()
    digest=hashlib.sha256(); size=0
    for chunk in r.iter_content(1024*1024):
        if chunk: digest.update(chunk); size+=len(chunk)
    actual=digest.hexdigest()
    if actual != expected_sha or size != expected_size:
        raise RuntimeError(f"immutable object read-back mismatch: sha={actual}, bytes={size}")
    return {"verified":True,"sha256":actual,"byte_size":size}

def api_headers(key):
    return {"apikey":key,"Authorization":f"Bearer {key}","Content-Type":"application/json"}


def verify_private_bucket(base,key,bucket,session=requests):
    """Fail closed unless the configured Storage bucket exists and is private."""
    url=f"{base}/storage/v1/bucket/{quote(bucket,safe='')}"
    headers={"apikey":key,"Authorization":f"Bearer {key}"}
    response=session.get(url,headers=headers,timeout=30)
    response.raise_for_status()
    metadata=response.json()
    if metadata.get("id") != bucket and metadata.get("name") != bucket:
        raise RuntimeError("Storage bucket response does not match configured bucket")
    if metadata.get("public") is not False:
        raise RuntimeError(f"Storage bucket {bucket!r} is not confirmed private; refusing ingestion")
    return {"bucket":bucket,"private":True}

def upsert_source(base,key):
    row={"source_key":"isric_soilgrids_2","source_name":"SoilGrids 2.0",
         "publisher":"ISRIC - World Soil Information","source_domain":"soil",
         "source_type":"modelled_raster","licence_name":"CC BY 4.0",
         "licence_url":LICENSE,"terms_url":DOC,"spatial_resolution":"nominal 250 m",
         "verification_status":"verified","permitted_use":"Regional and national screening; not farm-level decisions",
         "metadata":{"attribution":ATTRIBUTION,"distribution":BASE,"access_method":"WebDAV VRT"}}
    h=api_headers(key); h["Prefer"]="resolution=merge-duplicates,return=representation"
    r=requests.post(f"{base}/rest/v1/env_intel.source_registry?on_conflict=source_key",
                    headers=h,json=row,timeout=30); r.raise_for_status()
    rows=r.json()
    if not rows: raise RuntimeError("source registry upsert returned no row")
    return rows[0]["id"]

def upload_private(base,key,bucket,obj,path):
    url=f"{base}/storage/v1/object/{quote(bucket)}/{quote(obj,safe='/')}"
    h={"apikey":key,"Authorization":f"Bearer {key}","Content-Type":"image/tiff",
       "x-upsert":"false"}
    with path.open("rb") as f: r=requests.post(url,headers=h,data=f,timeout=300)
    if r.status_code == 409: return False
    r.raise_for_status()
    return True

def register_asset(base,key,row):
    # Private env_intel tables are never exposed directly; use the narrowly
    # granted service_role RPC which enforces DB-level duplicate protection.
    r=requests.post(f"{base}/rest/v1/rpc/gaia_soil_register_raster_asset",
                    headers=api_headers(key),json={"p_asset":row},timeout=30)
    r.raise_for_status()
    return r.json()

def run(manifest_path):
    base=os.environ["SUPABASE_URL"].rstrip("/")
    key=os.environ["SUPABASE_SERVICE_KEY"]
    bucket=os.environ["SOILID_STORAGE_BUCKET"]
    if not bucket: raise RuntimeError("SOILID_STORAGE_BUCKET is required; bucket must be private")
    manifest=json.loads(Path(manifest_path).read_text())
    session=requests.Session()
    bucket_check=verify_private_bucket(base,key,bucket,session=session)
    results=[]
    grouped_arrays={}
    for item in manifest["layers"]:
        prop=item["property"]; depth=item["depth"]; stat=STATS[item["statistic"]]
        if prop not in UNITS or depth not in DEPTHS: raise ValueError(f"unsupported layer {item}")
        source_stat={"Q05":"Q0.05","Q50":"Q0.5","Q95":"Q0.95"}.get(stat,stat)
        filename=f"{prop}_{depth}_{source_stat}.vrt"
        source_url=f"{BASE}/{prop}/{filename}"
        with tempfile.TemporaryDirectory() as td:
            tif=Path(td)/"nigeria.tif"
            meta=inspect_and_clip(source_url,tif,manifest.get("aoi_wgs84",[-0.5,4.0,15.0,14.0]))
            digest=sha256_file(tif); size=tif.stat().st_size
            unit,divisor=UNITS[prop]
            with rasterio.open(tif) as clipped:
                values=clipped.read(1).astype("float64")
                if clipped.nodata is not None: values[values==clipped.nodata]=np.nan
                grouped_arrays[(prop,depth,stat)]=values*(meta["band_scale"]/divisor)+(meta["band_offset"]/divisor)
            object_key=f"soilid/derived/nigeria/soilgrids-2/{prop}/{depth}/{stat}/{digest}.tif"
            uploaded=upload_private(base,key,bucket,object_key,tif)
            readback=verify_object(base,key,bucket,object_key,digest,size)
            # A conflict on immutable object path is acceptable only if content hash matches its path.
            row={"dataset_key":"isric_soilgrids_2",
                 "dataset_version":manifest.get("dataset_version","latest"),
                 "asset_key":f"{prop}/{depth}/{stat}/{digest}","asset_role":"nigeria_subset",
                 "property_code":prop,"statistic_code":stat,
                 "depth_top_cm":DEPTHS[depth][0],"depth_bottom_cm":DEPTHS[depth][1],
                 "native_crs":meta["crs"],"pixel_size_x":meta["pixel_x"],
                 "pixel_size_y":meta["pixel_y"],"raster_width":meta["width"],
                 "raster_height":meta["height"],"nodata_value":meta["nodata"],
                 "scale_factor":meta["band_scale"]/divisor,"offset_value":meta["band_offset"]/divisor,"unit":unit,
                 "source_uri":source_url,"object_uri":f"supabase://{bucket}/{object_key}",
                 "sha256":digest,"byte_size":size,"media_type":"image/tiff",
                 "coverage_geojson":{"type":"Polygon","coordinates":[[
                     [meta["bounds_wgs84"][0],meta["bounds_wgs84"][1]],[meta["bounds_wgs84"][2],meta["bounds_wgs84"][1]],
                     [meta["bounds_wgs84"][2],meta["bounds_wgs84"][3]],[meta["bounds_wgs84"][0],meta["bounds_wgs84"][3]],
                     [meta["bounds_wgs84"][0],meta["bounds_wgs84"][1]]]]},
                 "processed_at":datetime.now(timezone.utc).isoformat(),
                 "evidence_status":"mapped_estimate","qa_status":"partial",
                 "qa_report":{"metadata":meta,"layer_checks":"single-layer checks only; quantile/texture group checks require companion layers",
                              "upload_created":uploaded,"object_readback":readback},
                 "processing_version":"soilid-raster-worker-0.1.0",
                 "metadata":{"attribution":ATTRIBUTION,"licence":"CC BY 4.0",
                             "conversion_divisor":divisor,"isric_layer_documentation":DOC,
                             "source_band_scale":meta["band_scale"],"source_band_offset":meta["band_offset"],
                             "source_release":"latest alias; pin a dated release before production"}}
            stac=stac_item(row, f"{base}/storage/v1/object/authenticated/{bucket}/{object_key}.stac.json")
            stac_bytes=json.dumps(stac,sort_keys=True,separators=(",",":")).encode()
            stac_key=object_key+".stac.json"
            stac_path=Path(td)/"item.stac.json"; stac_path.write_bytes(stac_bytes)
            stac_sha=sha256_file(stac_path)
            stac_created=upload_private(base,key,bucket,stac_key,stac_path)
            stac_readback=verify_object(base,key,bucket,stac_key,stac_sha,stac_path.stat().st_size)
            row["metadata"]["stac_item_key"]=stac_key
            row["metadata"]["stac_sha256"]=stac_sha
            row["qa_report"]["stac_readback"]=stac_readback
            registered=register_asset(base,key,row)
            results.append({"asset":row["asset_key"],"registration":registered,"sha256":digest,"object_readback":readback,"stac_readback":stac_readback,
                            "property":prop,"depth":depth,"statistic":stat})
    grouped_qa=validate_grouped_qa(grouped_arrays)
    for result in results:
        prop,depth,stat=result["property"],result["depth"],result["statistic"]
        if prop in ("sand","silt","clay"):
            relevant=grouped_qa.get(f"texture/{depth}",{"status":"partial"})
        else:
            relevant=grouped_qa.get(f"{prop}/{depth}/quantiles",{"status":"partial"})
        qa_status="passed" if relevant.get("status")=="passed" else "partial"
        asset_id=(result.get("registration") or {}).get("asset_id")
        if not asset_id:
            raise RuntimeError(f"registration did not return asset_id for {result['asset']}")
        qa_payload={"grouped_validation":grouped_qa,"asset_validation":relevant,
                    "qa_scope":"Nigeria subset; SoilGrids modelled estimate",
                    "stac_and_object_readback":"passed"}
        q=requests.post(f"{base}/rest/v1/rpc/gaia_soil_update_raster_qa",
                        headers=api_headers(key),
                        json={"p_asset_id":asset_id,"p_qa_report":qa_payload,"p_qa_status":qa_status},
                        timeout=30)
        q.raise_for_status()
        result["grouped_qa"]=grouped_qa
        result["database_qa_update"]=q.json()
    return {"storage_preflight":bucket_check,"assets":results}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--manifest",required=True)
    args=p.parse_args()
    print(json.dumps(run(args.manifest),indent=2))
