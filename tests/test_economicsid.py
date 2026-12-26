import os
import unittest
from unittest.mock import patch
from fastapi import HTTPException

from pydantic import ValidationError
from app.routers.economicsid import EnterpriseAnalysis, InvestmentAnalysis, MarketPriceObservation, CostBenchmarkObservation, RiskInput, calculate, require_ingestion_key, require_economic_reviewer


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

    def test_gross_margin_excludes_fixed_costs(self):
        out = calculate(self.request(
            costs=[
                {"category": "seed", "item": "Seed", "quantity": 1, "unit": "lot", "unit_cost": 10000},
                {"category": "machinery", "item": "Equipment hire", "quantity": 1, "unit": "lot",
                 "unit_cost": 20000, "cost_behavior": "fixed"},
            ],
            fixed_costs=5000,
        ))
        self.assertEqual(out["gross_margin"], 1_615_000)
        self.assertEqual(out["fixed_costs"], 25_000)
        self.assertEqual(out["total_cost"], 35_000)
        self.assertEqual(out["net_profit"], 1_590_000)

    def test_incompatible_yield_and_selling_units_rejected(self):
        with self.assertRaises(ValidationError):
            self.request(yield_unit="kg", selling_unit="tonne")

    def test_investment_cashflow_horizon_must_match(self):
        with self.assertRaises(ValidationError):
            InvestmentAnalysis(
                project_name="Irrigation project", sector="crop",
                projection_years=5, discount_rate=0.12, initial_capex=100000,
                annual_net_cashflows=[30000, 30000], currency="NGN",
            )

    def test_risk_category_matches_database_vocabulary(self):
        risk = RiskInput(
            risk_category="market_access", risk_name="Poor road access",
            likelihood_score=4, impact_score=3,
        )
        self.assertEqual(risk.likelihood_score * risk.impact_score, 12)

    def test_market_price_import_requires_explicit_market_level_and_unit(self):
        item = MarketPriceObservation(
            commodity_id="00000000-0000-0000-0000-000000000001",
            source_id="00000000-0000-0000-0000-000000000002",
            market_type="farm_gate", observed_on="2026-06-01",
            price=100, currency="NGN", unit="kg",
            collection_method="official_publication",
        )
        self.assertEqual(item.market_type, "farm_gate")
        self.assertEqual(item.unit, "kg")

    def test_market_price_import_rejects_invalid_currency(self):
        with self.assertRaises(ValidationError):
            MarketPriceObservation(
                commodity_id="00000000-0000-0000-0000-000000000001",
                source_id="00000000-0000-0000-0000-000000000002",
                market_type="retail", observed_on="2026-06-01",
                price=100, currency="1N2", unit="kg",
                collection_method="market_survey",
            )

    def test_cost_benchmark_import_uses_database_category_vocabulary(self):
        item = CostBenchmarkObservation(
            source_id="00000000-0000-0000-0000-000000000002",
            cost_category="fertilizer", item_name="NPK 15:15:15",
            observed_on="2026-06-01", amount=45000,
            currency="NGN", unit="50kg_bag",
        )
        self.assertEqual(item.cost_category, "fertilizer")
        self.assertEqual(item.unit, "50kg_bag")

    def test_cost_benchmark_import_rejects_unknown_category(self):
        with self.assertRaises(ValidationError):
            CostBenchmarkObservation(
                source_id="00000000-0000-0000-0000-000000000002",
                cost_category="fake_category", item_name="Test",
                observed_on="2026-06-01", amount=1,
                currency="NGN", unit="bag",
            )

    def test_ingestion_key_fails_closed_when_not_configured(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(HTTPException) as error:
                require_ingestion_key("anything")
            self.assertEqual(error.exception.status_code, 403)

    def test_ingestion_key_requires_exact_secret(self):
        with patch.dict(os.environ, {"ECONOMICSID_INGESTION_KEY": "correct-secret"}, clear=True):
            require_ingestion_key("correct-secret")
            with self.assertRaises(HTTPException):
                require_ingestion_key("wrong-secret")

    def test_reviewer_allowlist_fails_closed_when_empty(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(HTTPException) as error:
                require_economic_reviewer("00000000-0000-0000-0000-000000000001")
            self.assertEqual(error.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
