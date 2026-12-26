import unittest

from app.routers.economicsid import EnterpriseAnalysis, CostLine, calculate


class EconomicsIDCalculationTests(unittest.TestCase):
    def request(self, **overrides):
        data = {
            "commodity_name": "Maize",
            "country": "Nigeria",
            "area": 1,
            "area_unit": "hectare",
            "expected_yield": 2500,
            "expected_price": 650,
            "currency": "NGN",
            "costs": [
                {"category": "seed", "item": "Seed", "quantity": 1, "unit": "lot", "unit_cost": 45000},
                {"category": "labour", "item": "Labour", "quantity": 1, "unit": "lot", "unit_cost": 60000},
            ],
        }
        data.update(overrides)
        return EnterpriseAnalysis(**data)

    def test_revenue_cost_and_profit(self):
        out = calculate(self.request())
        self.assertEqual(out["expected_revenue"], 1_625_000)
        self.assertEqual(out["total_cost"], 105_000)
        self.assertEqual(out["net_profit"], 1_520_000)

    def test_break_even_yield_and_price(self):
        out = calculate(self.request())
        self.assertEqual(out["break_even_yield"], round(105_000 / 650, 2))
        self.assertEqual(out["break_even_price"], 42)

    def test_acre_conversion(self):
        out = calculate(self.request(area=2, area_unit="acre"))
        self.assertAlmostEqual(out["area_hectares"], 0.8094, places=3)

    def test_npv_not_inferred_without_cashflows(self):
        out = calculate(self.request())
        self.assertIsNone(out["npv"])
        self.assertIsNone(out["irr_percent"])
        self.assertIsNone(out["payback_period_years"])

    def test_explicit_cashflows_enable_investment_metrics(self):
        out = calculate(self.request(
            discount_rate=0.10,
            project_years=2,
            annual_net_cashflows=[80000, 80000],
        ))
        self.assertIsNotNone(out["npv"])
        self.assertIsNotNone(out["irr_percent"])
        self.assertIsNotNone(out["payback_period_years"])


if __name__ == "__main__":
    unittest.main()
