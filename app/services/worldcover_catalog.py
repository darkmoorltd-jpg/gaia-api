"""Public ESA WorldCover 3-degree COG tile resolver/downloader."""
from __future__ import annotations
import hashlib,math
from pathlib import Path
from typing import Any
import httpx
import tempfile
WORLD_COVER_BUCKET="https://esa-worldcover.s3.eu-central-1.amazonaws.com"
class WorldCoverTileError(ValueError): pass
def tile_for_polygon(geometry:dict[str,Any])->str:
    if not isinstance(geometry,dict) or geometry.get("type")!="Polygon":raise WorldCoverTileError("A Polygon is required.")
    pts=[p for ring in geometry.get("coordinates",[]) for p in ring[:-1]]
    if not pts:raise WorldCoverTileError("Polygon coordinates are missing.")
    cells={(math.floor(float(p[1])/3)*3,math.floor(float(p[0])/3)*3) for p in pts}
    if len(cells)!=1:raise WorldCoverTileError("Parcel crosses a 3-degree ESA WorldCover tile boundary; multi-tile mosaicking is required.")
    lat,lon=next(iter(cells))
    return f"{'N' if lat>=0 else 'S'}{abs(lat):02d}{'E' if lon>=0 else 'W'}{abs(lon):03d}"
def tile_url(year:int,tile:str)->str:
    if year==2020:version="v100"
    elif year==2021:version="v200"
    else:raise WorldCoverTileError("Automatic ESA WorldCover download supports reference years 2020 and 2021.")
    filename=f"ESA_WorldCover_10m_{year}_{version}_{tile}_Map.tif"
    return f"{WORLD_COVER_BUCKET}/{version}/{year}/map/{filename}"
async def download_worldcover_pair(client:httpx.AsyncClient,geometry:dict[str,Any],directory:Path)->tuple[str,str,dict[str,Any]]:
    tile=tile_for_polygon(geometry); directory.mkdir(parents=True,exist_ok=True); paths=[]; metadata={}
    for year in (2020,2021):
        url=tile_url(year,tile); path=directory/f"worldcover_{year}_{tile}.tif"; digest=hashlib.sha256(); size=0
        try:
            async with client.stream("GET",url,timeout=httpx.Timeout(180,connect=20)) as response:
                if response.status_code==404:raise WorldCoverTileError(f"ESA WorldCover tile is not published: {tile} ({year}).")
                if response.status_code in (408,429,500,502,503,504):raise RuntimeError(f"ESA WorldCover temporary HTTP {response.status_code}.")
                if response.status_code!=200:raise WorldCoverTileError(f"ESA WorldCover rejected tile request: HTTP {response.status_code}.")
                with path.open("wb") as out:
                    async for chunk in response.aiter_bytes(1024*1024):
                        size+=len(chunk)
                        if size>600*1024*1024:raise WorldCoverTileError("WorldCover tile exceeds 600 MB safety limit.")
                        digest.update(chunk);out.write(chunk)
        except (httpx.TimeoutException,httpx.NetworkError) as exc:
            path.unlink(missing_ok=True);raise RuntimeError(f"ESA WorldCover download unavailable: {type(exc).__name__}") from exc
        except Exception:
            path.unlink(missing_ok=True);raise
        if size<1024*1024:
            path.unlink(missing_ok=True);raise WorldCoverTileError("Downloaded WorldCover asset is unexpectedly small or invalid.")
        paths.append(str(path));metadata[str(year)]={"uri":url,"sha256":digest.hexdigest(),"bytes":size,"tile":tile}
    return paths[0],paths[1],metadata
