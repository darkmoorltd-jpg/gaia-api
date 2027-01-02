import unittest,tempfile
from pathlib import Path
import numpy as np
import rasterio
from rasterio.transform import from_origin
from unittest.mock import AsyncMock,Mock
from app.services.nasa_power import analyse_parcel_climate,ClimateDataError
from app.services.land_use_change import CGLS_CLASSES,LandUseDataError,analyse_land_cover_change
from app.services.cgls_catalog import classification_key,CGLSAssetError
P={"type":"Polygon","coordinates":[[[7,9],[7.1,9],[7.1,9.1],[7,9.1],[7,9]]]}
class TestClimate(unittest.IsolatedAsyncioTestCase):
 async def test_monthly_values_and_provenance(self):
  r=Mock(status_code=200);r.json.return_value={"properties":{"parameter":{"T2M":{"202001":25},"T2M_MAX":{"202001":30},"T2M_MIN":{"202001":20},"PRECTOTCORR":{"202001":100},"ALLSKY_SFC_SW_DWN":{"202001":5},"RH2M":{"202001":70},"WS2M":{"202001":2}}}}
  c=Mock();c.get=AsyncMock(return_value=r);x=await analyse_parcel_climate(c,P,start_year=2020,end_year=2020)
  self.assertEqual(x["summary"]["mean_temperature_c"],25);self.assertEqual(x["annual_summaries"]["2020"]["precipitation_total_mm"],3100.0);self.assertEqual(len(x["source_response_sha256"]),64);self.assertIn("not parcel-wide",x["spatial_limitation"])
 async def test_invalid_period_no_network(self):
  c=Mock();c.get=AsyncMock()
  with self.assertRaises(ClimateDataError):await analyse_parcel_climate(c,P,start_year=2050,end_year=2051)
  c.get.assert_not_awaited()
class TestCGLS(unittest.TestCase):
 def test_documented_classes(self):
  self.assertEqual(CGLS_CLASSES[40],"cropland");self.assertEqual(CGLS_CLASSES[111],"closed_forest_evergreen_needleleaf");self.assertEqual(len(CGLS_CLASSES),22)
 def test_synthetic_cgls_transition_raster(self):
  with tempfile.TemporaryDirectory() as d:
   transform=from_origin(7.0,9.1,0.001,0.001);profile={"driver":"GTiff","height":100,"width":100,"count":1,"dtype":"uint8","crs":"EPSG:4326","transform":transform,"nodata":255}
   b=Path(d)/"base.tif";r=Path(d)/"recent.tif"
   for path,value in ((b,40),(r,50)):
    with rasterio.open(path,"w",**profile) as ds:ds.write(np.full((100,100),value,dtype=np.uint8),1)
   poly={"type":"Polygon","coordinates":[[[7.01,9.01],[7.09,9.01],[7.09,9.09],[7.01,9.09],[7.01,9.01]]]}
   out=analyse_land_cover_change(str(b),str(r),poly,baseline_year=2015,recent_year=2019)
   self.assertEqual(out["changed_pixel_percentage"],100.0)
   self.assertEqual(out["transition_pixel_counts"]["cropland__to__built_up"],6400)
 def test_nodata_reduces_coverage_and_suppresses_area_estimate(self):
  with tempfile.TemporaryDirectory() as d:
   transform=from_origin(7.0,9.1,0.001,0.001);profile={"driver":"GTiff","height":100,"width":100,"count":1,"dtype":"uint8","crs":"EPSG:4326","transform":transform,"nodata":255}
   b=Path(d)/"base.tif";r=Path(d)/"recent.tif";before=np.full((100,100),40,dtype=np.uint8);after=np.full((100,100),50,dtype=np.uint8);after[10:30,10:90]=255
   with rasterio.open(b,"w",**profile) as ds:ds.write(before,1)
   with rasterio.open(r,"w",**profile) as ds:ds.write(after,1)
   poly={"type":"Polygon","coordinates":[[[7.01,9.01],[7.09,9.01],[7.09,9.09],[7.01,9.09],[7.01,9.01]]]}
   out=analyse_land_cover_change(str(b),str(r),poly,baseline_year=2015,recent_year=2019)
   self.assertEqual(out["valid_coverage_pct"],75.0);self.assertEqual(out["quality_status"],"partial");self.assertIsNone(out["indicative_changed_area_ha"])
 def test_nigeria_africa_asset_key_resolves(self):
  keys=["cgls_landcover/2015/cgls_landcover_2015_classification.tif","cgls_landcover/2015/cgls_landcover_2015_forest_type.tif"]
  self.assertEqual(classification_key(keys,2015),keys[0])
 def test_missing_classification_asset_fails_closed(self):
  with self.assertRaises(CGLSAssetError):classification_key(["cgls_landcover/2015/other.tif"],2015)
 def test_worldcover_cross_version_pair_is_not_accepted(self):
  from app.services.land_use_change import analyse_land_cover_change
  with self.assertRaises(LandUseDataError):analyse_land_cover_change("missing","missing",P,baseline_year=2020,recent_year=2021)
