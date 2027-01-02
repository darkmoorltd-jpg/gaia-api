import unittest
from unittest.mock import patch
from app.services.dynamic_world import CLASS_NAMES, DynamicWorldError, analyse_dynamic_world_timeseries
class TestDynamicWorldContract(unittest.TestCase):
 def test_nine_class_schema(self):
  self.assertEqual(len(CLASS_NAMES),9)
  self.assertEqual(CLASS_NAMES[4],"crops")
 def test_rejects_bad_period_before_auth(self):
  with self.assertRaises(DynamicWorldError):
   analyse_dynamic_world_timeseries({"type":"Polygon","coordinates":[]},start_year=2020,end_year=2020)
 def test_requires_gee_credentials(self):
  with patch.dict("os.environ",{},clear=True):
   with self.assertRaises(DynamicWorldError):
    analyse_dynamic_world_timeseries({"type":"Polygon","coordinates":[[[7,9],[7.1,9],[7.1,9.1],[7,9.1],[7,9]]]})
