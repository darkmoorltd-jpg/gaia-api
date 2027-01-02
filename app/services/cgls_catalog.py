"""Downloader for Digital Earth Africa's public CGLS-LC100 annual Africa rasters."""
from __future__ import annotations
import hashlib,xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote
import httpx
BUCKET_URL="https://deafrica-input-datasets.s3.af-south-1.amazonaws.com/"
class CGLSAssetError(ValueError):pass
async def _keys(client:httpx.AsyncClient,year:int)->list[str]:
 if year not in (2015,2019):raise CGLSAssetError("The current CGLS adapter supports the 2015 and 2019 Africa epochs.")
 prefix=f"cgls_landcover/{year}/";token=None;found=[]
 for _ in range(10):
  params={"list-type":"2","prefix":prefix}
  if token:params["continuation-token"]=token
  try:r=await client.get(BUCKET_URL,params=params,timeout=45)
  except (httpx.TimeoutException,httpx.NetworkError) as e:raise RuntimeError(f"DE Africa CGLS catalogue unavailable: {type(e).__name__}") from e
  if r.status_code in (408,429,500,502,503,504):raise RuntimeError(f"DE Africa catalogue temporary HTTP {r.status_code}")
  if r.status_code!=200:raise CGLSAssetError(f"DE Africa public CGLS catalogue returned HTTP {r.status_code}")
  root=ET.fromstring(r.text);ns={"s3":"http://s3.amazonaws.com/doc/2006-03-01/"}
  found.extend(el.text for el in root.findall(".//s3:Contents/s3:Key",ns) if el.text)
  truncated=root.findtext("s3:IsTruncated",default="false",namespaces=ns)=="true"
  token=root.findtext("s3:NextContinuationToken",namespaces=ns)
  if not truncated:break
  if not token:raise CGLSAssetError("CGLS catalogue pagination token missing.")
 else:raise CGLSAssetError("CGLS catalogue exceeded safe pagination limit.")
 return found
def classification_key(keys:list[str],year:int)->str:
 expected=f"cgls_landcover/{year}/cgls_landcover_{year}_classification.tif"
 matches=[k for k in keys if k==expected]
 if len(matches)!=1:raise CGLSAssetError(f"Expected one Africa CGLS classification raster for {year}; found {len(matches)}.")
 return matches[0]
async def _download(client:httpx.AsyncClient,key:str,year:int,directory:Path)->tuple[str,dict]:
 url=BUCKET_URL+quote(key,safe="/");path=directory/f"cgls_{year}_classification.tif";digest=hashlib.sha256();size=0
 try:
  async with client.stream("GET",url,timeout=httpx.Timeout(600,connect=30)) as response:
   if response.status_code in (408,429,500,502,503,504):raise RuntimeError(f"CGLS asset temporary HTTP {response.status_code}")
   if response.status_code!=200:raise CGLSAssetError(f"CGLS asset download failed HTTP {response.status_code}")
   with path.open("wb") as out:
    async for chunk in response.aiter_bytes(1024*1024):
     size+=len(chunk)
     if size>1500*1024*1024:raise CGLSAssetError("CGLS Africa raster exceeds 1.5 GB safety limit.")
     digest.update(chunk);out.write(chunk)
 except Exception:
  path.unlink(missing_ok=True);raise
 if size<1024*1024:path.unlink(missing_ok=True);raise CGLSAssetError("CGLS GeoTIFF download is unexpectedly small.")
 return str(path),{"uri":url,"object_key":key,"sha256":digest.hexdigest(),"bytes":size,"year":year,"collection":"v3.0.1","coverage":"Africa"}
async def download_cgls_pair(client:httpx.AsyncClient,geometry:dict,directory:Path)->tuple[str,str,dict]:
 if not isinstance(geometry,dict) or geometry.get("type")!="Polygon":raise CGLSAssetError("A GeoJSON Polygon is required.")
 directory.mkdir(parents=True,exist_ok=True);assets=[]
 for year in (2015,2019):
  key=classification_key(await _keys(client,year),year)
  assets.append(await _download(client,key,year,directory))
 return assets[0][0],assets[1][0],{"baseline":assets[0][1],"recent":assets[1][1]}
