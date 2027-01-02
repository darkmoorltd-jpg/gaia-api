import hashlib
import tempfile
import unittest
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin

from app.services.jrc_gfc2020 import ForestBaselineError, analyse_forest_baseline


POLYGON = {
    "type": "Polygon",
    "coordinates": [[[3.0, 6.0], [3.002, 6.0], [3.002, 6.002], [3.0, 6.002], [3.0, 6.0]]],
}


class JrcGfc2020Tests(unittest.TestCase):
    def checksum(self, path):
        digest = hashlib.sha256()
        with open(path, "rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
        return "sha256:" + digest.hexdigest()

    def make_raster(self, array, nodata=255):
        temp = tempfile.NamedTemporaryFile(suffix=".tif", delete=False)
        temp.close()
        path = Path(temp.name)
        with rasterio.open(
            path, "w", driver="GTiff", height=array.shape[0], width=array.shape[1],
            count=1, dtype=array.dtype, crs="EPSG:4326",
            transform=from_origin(2.999, 6.003, 0.001, 0.001), nodata=nodata,
        ) as dst:
            dst.write(array, 1)
        self.addCleanup(path.unlink, missing_ok=True)
        return path

    def analyse(self, path, **kwargs):
        return analyse_forest_baseline(
            path, POLYGON, forest_values={1}, non_forest_values={0},
            source_name="JRC GFC2020", source_version="V4",
            source_checksum=self.checksum(path), **kwargs,
        )

    def test_counts_forest_nonforest_and_preserves_provenance(self):
        path = self.make_raster(np.array([[1, 1, 0], [1, 0, 0], [0, 0, 1]], dtype="uint8"))
        result = self.analyse(path)
        self.assertEqual(result["forest_pixel_count"] + result["non_forest_pixel_count"], result["valid_pixel_count"])
        self.assertEqual(result["source"]["version"], "V4")
        self.assertEqual(result["legal_status"], "NOT_ASSESSED")
        self.assertEqual(len(result["polygon_sha256"]), 64)

    def test_complete_coverage_allows_an_explicit_area_estimate(self):
        path = self.make_raster(np.array([[1, 1, 0], [1, 0, 0], [0, 0, 1]], dtype="uint8"))
        result = self.analyse(path)
        self.assertEqual(result["status"], "SCREENED")
        self.assertIsNotNone(result["forest_area_ha_estimate"])

    def test_nodata_is_not_counted_as_non_forest(self):
        path = self.make_raster(np.array([[1, 255, 0], [1, 255, 0], [0, 0, 1]], dtype="uint8"))
        result = self.analyse(path)
        self.assertGreater(result["nodata_pixel_count"], 0)
        self.assertIsNone(result["forest_area_ha_estimate"])
        self.assertEqual(result["status"], "INCOMPLETE_COVERAGE")

    def test_requires_explicit_forest_and_non_forest_class_codes(self):
        path = self.make_raster(np.ones((3, 3), dtype="uint8"))
        with self.assertRaises(ForestBaselineError):
            analyse_forest_baseline(
                path, POLYGON, forest_values=set(), non_forest_values={0},
                source_name="JRC", source_version="V4", source_checksum=self.checksum(path),
            )

    def test_missing_source_provenance_is_rejected(self):
        path = self.make_raster(np.ones((3, 3), dtype="uint8"))
        with self.assertRaises(ForestBaselineError):
            analyse_forest_baseline(
                path, POLYGON, forest_values={1}, non_forest_values={0},
                source_name="JRC", source_version="V4", source_checksum="",
            )

    def test_boolean_class_code_is_rejected(self):
        path = self.make_raster(np.ones((3, 3), dtype="uint8"))
        with self.assertRaises(ForestBaselineError):
            analyse_forest_baseline(
                path, POLYGON, forest_values={True}, non_forest_values={0},
                source_name="JRC", source_version="V4", source_checksum=self.checksum(path),
            )

    def test_malformed_checksum_is_rejected(self):
        path = self.make_raster(np.ones((3, 3), dtype="uint8"))
        with self.assertRaises(ForestBaselineError):
            analyse_forest_baseline(
                path, POLYGON, forest_values={1}, non_forest_values={0},
                source_name="JRC", source_version="V4", source_checksum="sha256:synthetic",
            )

    def test_undocumented_raster_values_are_not_assumed_non_forest(self):
        path = self.make_raster(np.array([[1, 0, 0], [0, 2, 0], [0, 0, 1]], dtype="uint8"))
        result = self.analyse(path)
        self.assertEqual(result["status"], "UNCLASSIFIED_VALUES")
        self.assertEqual(result["unclassified_pixel_count"], 1)
        self.assertIsNone(result["forest_area_ha_estimate"])

    def test_forest_and_non_forest_class_sets_must_not_overlap(self):
        path = self.make_raster(np.ones((3, 3), dtype="uint8"))
        with self.assertRaises(ForestBaselineError):
            analyse_forest_baseline(
                path, POLYGON, forest_values={1}, non_forest_values={1},
                source_name="JRC", source_version="V4", source_checksum=self.checksum(path),
            )

    def test_raster_checksum_must_match_file_bytes(self):
        path = self.make_raster(np.ones((3, 3), dtype="uint8"))
        with self.assertRaisesRegex(ForestBaselineError, "does not match"):
            analyse_forest_baseline(
                path, POLYGON, forest_values={1}, non_forest_values={0},
                source_name="JRC", source_version="V4", source_checksum="sha256:" + "a" * 64,
            )

    def test_single_tile_must_cover_the_entire_parcel(self):
        temp = tempfile.NamedTemporaryFile(suffix=".tif", delete=False)
        temp.close()
        path = Path(temp.name)
        with rasterio.open(
            path, "w", driver="GTiff", height=3, width=3, count=1,
            dtype="uint8", crs="EPSG:4326",
            transform=from_origin(3.001, 6.003, 0.001, 0.001), nodata=255,
        ) as dst:
            dst.write(np.ones((3, 3), dtype="uint8"), 1)
        self.addCleanup(path.unlink, missing_ok=True)
        with self.assertRaisesRegex(ForestBaselineError, "does not fully cover"):
            self.analyse(path)

    def test_missing_raster_is_rejected(self):
        with self.assertRaises(ForestBaselineError):
            analyse_forest_baseline(
                "/not/a/real/tile.tif", POLYGON, forest_values={1}, non_forest_values={0},
                source_name="JRC", source_version="V4", source_checksum="sha256:" + "b" * 64,
            )


if __name__ == "__main__":
    unittest.main()
