import json
import unittest
from unittest.mock import patch, Mock

from app.services import deepseek_vision


class L5VisualEvidenceTests(unittest.TestCase):
    @patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key"})
    @patch("app.services.deepseek_vision.requests.post")
    def test_unobservable_image_is_reported_as_insufficient_not_diagnosed(self, post):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {
            "usage": {"total_tokens": 12},
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "observations": [{
                            "card_id": "maize:gls",
                            "evidence_for": [],
                            "evidence_against": [],
                            "insufficient": True,
                            "reason": "The uploaded view does not show the affected leaf surface.",
                        }]
                    })
                }
            }],
        }
        post.return_value = response

        result = deepseek_vision.run_l5_visual_evidence(
            image_bytes=b"test-image-bytes",
            crop_key="maize",
            growth_stage="V4_V8",
            view_tag="whole_plant",
            region_code="NG-RI",
            candidates=[{
                "card_id": "maize:gls",
                "common_name": "Gray Leaf Spot",
                "category": "fungal",
                "discriminators": {"for_traits": ["rectangular lesions"]},
            }],
        )

        self.assertEqual(result["mode"], "observation_only_no_diagnosis")
        self.assertEqual(len(result["observations"]), 1)
        self.assertTrue(result["observations"][0]["insufficient"])
        self.assertEqual(result["observations"][0]["evidence_for"], [])
        self.assertNotIn("best_candidate_id", result)
        self.assertNotIn("diagnosis", result)


if __name__ == "__main__":
    unittest.main()
