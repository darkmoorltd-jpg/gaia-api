import unittest
from unittest.mock import AsyncMock,Mock
from app.services.nasa_power import analyse_parcel_climate,ClimateDataError
from app.services.land_use_change import WORLD_COVER_CLASSES
P={"type":"Polygon","coordinates":[[[7,9],[7.1,9],[7.1,9.1],[7,9.1],[7,9]]]}
class TestClimate(unittest.IsolatedAsyncioTestCase):
 async def test_monthly_values_and_provenance(self):
  r=Mock(status_code=200);r.json.return_value={"properties":{"parameter":{"T2M":{"202001":25},"T2M_MAX":{"202001":30},"T2M_MIN":{"202001":20},"PRECTOTCORR":{"202001":100},"ALLSKY_SFC_SW_DWN":{"202001":5},"RH2M":{"202001":70},"WS2M":{"202001":2}}}}
  c=Mock();c.get=AsyncMock(return_value=r);x=await analyse_parcel_climate(c,P,start_year=2020,end_year=2020)
  self.assertEqual(x["summary"]["mean_temperature_c"],25);self.assertEqual(len(x["source_response_sha256"]),64);self.assertIn("not parcel-wide",x["spatial_limitation"])
 async def test_invalid_period_no_network(self):
  c=Mock();c.get=AsyncMock()
  with self.assertRaises(ClimateDataError):await analyse_parcel_climate(c,P,start_year=2050,end_year=2051)
  c.get.assert_not_awaited()
class TestClasses(unittest.TestCase):
 def test_official_class_map(self):
  self.assertEqual(WORLD_COVER_CLASSES[10],"tree_cover");self.assertEqual(WORLD_COVER_CLASSES[40],"cropland");self.assertEqual(len(WORLD_COVER_CLASSES),11)
