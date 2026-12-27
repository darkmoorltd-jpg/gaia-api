import unittest
from types import SimpleNamespace
import numpy as np

from app.services.bioid_landmarks import _read_blendshape_scores, _yaw_from_matrix, LandmarkRejected


class BioIDLandmarkSignalTests(unittest.TestCase):
    def test_identity_matrix_has_zero_yaw(self):
        self.assertAlmostEqual(_yaw_from_matrix(np.eye(4)), 0.0, places=6)

    def test_invalid_matrix_rejected(self):
        with self.assertRaises(LandmarkRejected):
            _yaw_from_matrix(np.zeros((3, 3)))

    def test_blink_score_averages_both_eyes(self):
        categories = [
            SimpleNamespace(category_name="eyeBlinkLeft", score=0.8),
            SimpleNamespace(category_name="eyeBlinkRight", score=0.6),
        ]
        self.assertAlmostEqual(_read_blendshape_scores(categories), 0.7)

    def test_missing_eye_signal_rejected(self):
        with self.assertRaises(LandmarkRejected):
            _read_blendshape_scores([SimpleNamespace(category_name="eyeBlinkLeft", score=0.8)])


if __name__ == "__main__":
    unittest.main()
