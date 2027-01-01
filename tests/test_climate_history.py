import unittest
from datetime import date
from fastapi import HTTPException
from app.routers.climate_history import _period,_vars,VARIABLES,_calculate_anomalies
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

class ClimateAnomalyCalculationTests(unittest.TestCase):
 def test_calendar_month_baseline_detects_high_outlier(self):
  base=[{"variable_code":"T2M","observed_at":f"2020-{(i%12)+1:02d}-10T00:00:00+00:00","value":20} for i in range(30)]
  # Use a common calendar month so the minimum sample gate is exercised.
  base=[{"variable_code":"T2M","observed_at":f"2020-{(i%5)+1:02d}-10T00:00:00+00:00","value":20} for i in range(30)]
  base=[{"variable_code":"T2M","observed_at":f"2020-{1:02d}-{(i%28)+1:02d}T00:00:00+00:00","value":20+(i%2)*0.1} for i in range(30)]
  target=[{"variable_code":"T2M","observed_at":"2025-01-15T00:00:00+00:00","value":30}]
  result=_calculate_anomalies(base,target)
  self.assertEqual(len(result),1)
  self.assertEqual(result[0]["anomaly_status"],"unusually_high")
  self.assertEqual(result[0]["baseline_sample_count"],30)
 def test_insufficient_baseline_is_explicit(self):
  base=[{"variable_code":"T2M","observed_at":"2024-01-01T00:00:00+00:00","value":20}]
  target=[{"variable_code":"T2M","observed_at":"2025-01-01T00:00:00+00:00","value":30}]
  result=_calculate_anomalies(base,target)
  self.assertEqual(result[0]["anomaly_status"],"insufficient_baseline")
