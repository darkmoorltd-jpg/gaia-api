import unittest

import numpy as np
from PIL import Image

from app.main import compute_quality


class OrganSpecificCaptureQualityTests(unittest.TestCase):
    @staticmethod
    def checkerboard(size=512):
        grid = (np.indices((size, size)).sum(axis=0) % 2 * 255).astype(np.uint8)
        return Image.fromarray(grid, mode="L").convert("RGB")

    def test_quality_result_records_selected_organ_and_thresholds(self):
        result = compute_quality(self.checkerboard(), "ear_kernel_closeup")
        self.assertEqual(result["organ"], "ear")
        self.assertEqual(result["view_tag"], "ear_kernel_closeup")
        self.assertEqual(result["requirements"]["min_sharpness"], 45)
        self.assertTrue(result["ok"])

    def test_root_wash_view_rejects_insufficient_resolution(self):
        result = compute_quality(self.checkerboard(300), "root_washed")
        self.assertFalse(result["ok"])
        self.assertTrue(any("resolution too low" in issue.lower() for issue in result["issues"]))

    def test_unknown_view_falls_back_to_leaf_profile(self):
        result = compute_quality(self.checkerboard(), "unrecognised_view")
        self.assertEqual(result["organ"], "leaf")
        self.assertEqual(result["view_tag"], "unrecognised_view")

    def test_quality_gate_does_not_claim_to_verify_organ_identity(self):
        result = compute_quality(self.checkerboard(), "tassel_full")
        self.assertTrue(any("do not verify" in item.lower() for item in result["limitations"]))


if __name__ == "__main__":
    unittest.main()
