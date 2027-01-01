import unittest
from datetime import date
from fastapi import HTTPException
from app.routers.climate_history import _period,_vars,VARIABLES
class ClimateHistoryTests(unittest.TestCase):
 def test_all_required_variable_families(self):
  self.assertEqual({v["category"] for v in VARIABLES.values()},{"temperature","rainfall","humidity","wind","solar_radiation"})
 def test_defaults(self): self.assertEqual(set(_vars(None)),set(VARIABLES))
 def test_normalize_and_dedupe(self): self.assertEqual(_vars(" t2m,PRECTOTCORR,T2M "),["T2M","PRECTOTCORR"])
 def test_unknown_rejected(self):
  with self.assertRaises(HTTPException): _vars("T2M,FAKE")
 def test_reversed_rejected(self):
  with self.assertRaises(HTTPException): _period(date(2025,2,1),date(2025,1,1))
 def test_six_years_rejected(self):
  with self.assertRaises(HTTPException): _period(date(2019,1,1),date(2025,1,2))
