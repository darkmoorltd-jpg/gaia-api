"""Downloader for the public Digital Earth Africa mirror of CGLS-LC100 Collection 3."""
from __future__ import annotations
import hashlib,math,xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote
from typing import Any
import httpx
BUCKET_URL="https://deafrica-input-datasets.s3.af-south-1.amazonaws.com/"
class CGLSAssetError(ValueError):pass
def tile_for_polygon(geometry:dict[str,Any])->str:
 if not isinstance(geometry,dict) or geometry.get("type")!="Polygon":raise CGLSAssetError("A GeoJSON Polygon is required.")
 pts=[p for ring in geometry.get("coordinates",[]) for p in ring[:-1]]
 if not pts:raise CGLSAssetError("Polygon coordinates are missing.")
 cells=set()
 for p in pts:
  lon,lat=float(p[0]),float(p[1])
  if not(-180<=lon<=180 and -90<=lat<=90):raise CGLSAssetError("Polygon coordinate outside WGS84.")
  west=math.floor(lon/20)*20
  north=math.ceil(lat/20)*20
  cells.add((west,north))
 if len(cells)!=1:raise CGLSAssetError("Parcel crosses a 20-degree CGLS tile boundary; multi-tile mosaicking is required.")
 west,north=next(iter(cells))
 return f"{'W' if west<0 else 'E'}{abs(west):03d}{'N' if north>=0 else 'S'}{abs(north):02d}"
async def _keys(client:httpx.AsyncClient,year:int)->list[str]:
 prefix=f"cgls_landcover/{year}/"; token=None; found=[]
 for _ in range(10):
  params={"list-type":"2","prefix":prefix}
  if token:params["continuation-token"]=token
  try:r=await client.get(BUCKET_URL,params=params,timeout=45)
  except (httpx.TimeoutException,httpx.NetworkError) as e:raise RuntimeError(f"DE Africa CGLS catalogue unavailable: {type(e).__name__}") from e
  if r.status_code in (408,429,500,502,503,504):raise RuntimeError(f"DE Africa catalogue temporary HTTP {r.status_code}")
  if r.status_code!=200:raise CGLSAssetError(f"DE Africa public CGLS catalogue returned HTTP {r.status_code}")
  root=ET.fromstring(r.text)
  ns={"s3":"http://s3.amazonaws.com/doc/2006-03-01/"}
  found.extend(el.text for el in root.findall(".//s3:Contents/s3:Key",ns) if el.text)
  truncated=(root.findtext("s3:IsTruncated",default="false",namespaces=ns)=="true")
  token=root.findtext("s3:NextContinuationToken",namespaces=ns)
  if not truncated:break
  if not token:raise CGLSAssetError("CGLS catalogue pagination token missing.")
 else:raise CGLSAssetError("CGLS catalogue exceeded safe pagination limit.")
 return found
async def download_cgls_pair(client:httpx.AsyncClient,geometry:dict[str,Any],directory:Path)->tuple[str,str,dict[str,Any]]:
 tile=tile_for_polygon(geometry);directory.mkdir(parents=True,exist_ok=True);output=[]
 for year,mode in ((2015,"2015-base"),(2019,"2019-nrt")):
  keys=await _keys(client,year)
  matches=[k for k in keys if tile in k and "Discrete-Classification-map" in k and k.lower().endswith(".tif")]
  matches=[k for k in matches if "v3.0.1" in k and mode in k]
  if len(matches)!=1:raise CGLSAssetError(f"Expected one CGLS Collection 3 discrete map for {tile} {mode}; found {len(matches)}.")
  key=matches[0];url=BUCKET_URL+quote(key,safe="/");path=directory/f"cgls_{year}_{tile}.tif";digest=hashlib.sha256();size=0
  try:
   async with client.stream("GET",url,timeout=httpx.Timeout(300,connect=20)) as response:
    if response.status_code in (408,429,500,502,503,504):raise RuntimeError(f"CGLS asset temporary HTTP {response.status_code}")
    if response.status_code!=200:raise CGLSAssetError(f"CGLS asset download failed HTTP {response.status_code}")
    with path.open("wb") as out:
     async for chunk in response.aiter_bytes(1024*1024):
      size+=len(chunk)
      if size>1200*1024*1024:raise CGLSAssetError("CGLS tile exceeds 1.2 GB safety limit.")
      digest.update(chunk);out.write(chunk)
  except Exception:
   path.unlink(missing_ok=True);raise
  if size<1024*1024:path.unlink(missing_ok=True);raise CGLSAssetError("CGLS GeoTIFF download is unexpectedly small.")
  output.append((str(path),{"uri":url,"object_key":key,"sha256":digest.hexdigest(),"bytes":size,"tile":tile,"year":year,"collection":"v3.0.1"}))
 return output[0][0],output[1][0],{"baseline":output[0][1],"recent":output[1][1]}
