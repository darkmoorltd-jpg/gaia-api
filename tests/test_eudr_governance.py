import unittest

from app.routers.eudr import _eudr_compliance_status


class EudrGovernanceTests(unittest.TestCase):
    def test_high_ndvi_cannot_create_compliant_verdict(self):
        self.assertEqual(_eudr_compliance_status(0.82, 0.80), "NOT_ASSESSED")

    def test_low_or_declining_ndvi_cannot_create_legal_noncompliance_verdict(self):
        self.assertEqual(_eudr_compliance_status(0.75, 0.20), "NOT_ASSESSED")

    def test_missing_satellite_observations_remain_not_assessed(self):
        self.assertEqual(_eudr_compliance_status(None, None), "NOT_ASSESSED")


if __name__ == "__main__":
    unittest.main()
