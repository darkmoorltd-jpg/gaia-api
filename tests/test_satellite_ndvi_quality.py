import unittest

from app.routers.satellite import _summarize_ndvi_pixels


class NdviPixelQualityTests(unittest.TestCase):
    def test_no_data_pixels_are_excluded_from_the_ndvi_mean(self):
        result = _summarize_ndvi_pixels([
            (200, 20, 20),
            (0, 0, 0),
        ])
        self.assertAlmostEqual(result["ndvi"], 0.1)
        self.assertEqual(result["valid_pixel_percentage"], 50.0)
        self.assertEqual(result["unclassified_pixels"], 1)

    def test_all_no_data_pixels_do_not_become_a_bare_score(self):
        with self.assertRaisesRegex(ValueError, "No classifiable NDVI pixels"):
            _summarize_ndvi_pixels([(0, 0, 0), (0, 0, 0)])

    def test_all_classified_pixels_report_full_coverage(self):
        result = _summarize_ndvi_pixels([(0, 200, 30), (200, 20, 20)])
        self.assertEqual(result["valid_pixel_percentage"], 100.0)
        self.assertEqual(result["unclassified_pixels"], 0)


if __name__ == "__main__":
    unittest.main()
