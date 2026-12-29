"""Synthetic evidence tests; no remote calls or model weights."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import cv2
import numpy as np
from PIL import Image


from vector_engine import source_evidence as evidence


class SourceEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "plan.png"
        self.image = np.full((240, 320, 3), 255, dtype=np.uint8)
        cv2.line(self.image, (10, 140), (70, 140), (0, 0, 0), 5)
        cv2.line(self.image, (130, 140), (300, 140), (0, 0, 0), 5)
        cv2.line(self.image, (70, 140), (70, 80), (0, 0, 0), 2)
        cv2.ellipse(self.image, (70, 140), (60, 60), 0, 270, 360, (0, 0, 0), 2)
        cv2.rectangle(self.image, (190, 35), (250, 105), (0, 0, 0), 2)
        cv2.line(self.image, (190, 55), (250, 55), (0, 0, 0), 2)
        cv2.putText(self.image, "BED", (180, 195), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 1)
        Image.fromarray(self.image).save(self.path)
        self.plan = {"image_size_px": [320, 240],
            "walls": [{"id": "w1", "start_px": [10, 140], "end_px": [300, 140], "thickness_px": 5}],
            "doors": [{"id": "d1", "center_px": [100, 140], "width_px": 60,
                       "bbox_px": [70, 137, 130, 143], "wall_id": "w1"}]}
        self.provider = {"base_url": "https://provider.invalid/v1", "api_key": "test-secret", "vision_model": "test"}

    def vision_furniture(self):
        return {"doors": [], "furniture": [{"id": "bed1", "label": "bed", "confidence": 0.96,
            "polylines_px": [[[190, 35], [250, 35], [250, 105], [190, 105], [190, 35]],
                             [[190, 55], [250, 55]]], "evidence": "Bed outline with pillow separator."}]}

    def test_local_door_requires_actual_leaf_and_arc(self):
        original = copy.deepcopy(self.plan)
        with patch.object(evidence, "_request_vision", side_effect=AssertionError("network forbidden")):
            result = evidence.extract_source_hints(self.path, self.plan, provider=self.provider)
        door = result["doors"][0]
        self.assertEqual(door["door_type"], "single", result)
        self.assertLess(np.linalg.norm(np.array(door["hinge_px"]) - [70, 140]), 5)
        self.assertLess(np.linalg.norm(np.array(door["leaf_tip_px"]) - [70, 80]), 6)
        self.assertGreaterEqual(door["evidence"]["swing_arc_support"], 0.78)
        self.assertEqual(self.plan, original)
        self.assertEqual(result["furniture"], [])
        self.assertTrue(result["furniture_candidates"])
        self.assertTrue(all(c["evidence"]["semantic_class_verified"] is False for c in result["furniture_candidates"]))

    def test_leaf_without_arc_does_not_invent_swing(self):
        blank = np.full_like(self.image, 255)
        cv2.line(blank, (70, 140), (70, 80), (0, 0, 0), 2)
        Image.fromarray(blank).save(self.path)
        result = evidence.extract_source_hints(self.path, self.plan)
        self.assertEqual(result["doors"][0]["door_type"], "unknown")
        self.assertIsNone(result["doors"][0]["hinge_px"])

    def test_mismatched_canvas_refuses_all_geometry_and_network(self):
        self.plan["image_size_px"] = [640, 480]
        with patch.object(evidence, "_request_vision", side_effect=AssertionError("network forbidden")):
            result = evidence.extract_source_hints(self.path, self.plan, enable_vision=True, provider=self.provider)
        self.assertEqual(result["doors"], [])
        self.assertEqual(result["furniture_candidates"], [])
        self.assertIn("mapping refused", result["warnings"][0])

    def test_vision_furniture_only_after_opt_in_and_source_support(self):
        with patch.object(evidence, "_request_vision", return_value=self.vision_furniture()) as remote:
            result = evidence.extract_source_hints(self.path, self.plan, enable_vision=True, provider=self.provider)
        remote.assert_called_once()
        self.assertEqual(len(result["furniture"]), 1, result)
        self.assertEqual(result["furniture"][0]["label"], "bed")
        self.assertGreaterEqual(result["furniture"][0]["evidence"]["minimum_line_support"], 0.86)

    def test_reject_out_of_bounds_nan_text_and_unsupported_lines(self):
        variants = []
        outside = self.vision_furniture()
        outside["furniture"][0]["polylines_px"][0][0] = [-1, 35]
        variants.append(outside)
        nonfinite = self.vision_furniture()
        nonfinite["furniture"][0]["polylines_px"][0][0] = [float("nan"), 35]
        variants.append(nonfinite)
        invented = self.vision_furniture()
        invented["furniture"][0]["polylines_px"] = [[[10, 10], [50, 10], [50, 50], [10, 50], [10, 10]]]
        variants.append(invented)
        annotation = self.vision_furniture()
        annotation["furniture"][0]["label"] = "text"
        variants.append(annotation)
        for response in variants:
            with self.subTest(response=response), patch.object(evidence, "_request_vision", return_value=response):
                result = evidence.extract_source_hints(self.path, self.plan, provider=self.provider, enable_vision=True)
            self.assertEqual(result["furniture"], [])

    def test_unknown_opening_cannot_be_created_by_vision(self):
        payload = {"doors": [{"opening_id": "nonexistent", "hinge_px": [70, 140],
            "leaf_tip_px": [70, 80], "door_type": "single", "confidence": 0.99}], "furniture": []}
        with patch.object(evidence, "_request_vision", return_value=payload):
            result = evidence.extract_source_hints(self.path, self.plan, provider=self.provider, enable_vision=True)
        self.assertEqual([d["opening_id"] for d in result["doors"]], ["d1"])

    def test_bad_json_and_no_secret_leak(self):
        for text in ("not JSON", "[]", "```", '{"doors": null}', '{"furniture": [NaN]}'):
            with self.subTest(text=text), self.assertRaises((ValueError, json.JSONDecodeError)):
                evidence._parse_vision_json(text)
        self.assertEqual(evidence._parse_vision_json('```json\n{"doors": [], "furniture": []}\n```')["doors"], [])
        with patch.object(evidence, "_request_vision", side_effect=ValueError("test-secret")):
            result = evidence.extract_source_hints(self.path, self.plan, provider=self.provider, enable_vision=True)
        self.assertNotIn("test-secret", json.dumps(result))
        self.assertEqual(result["doors"][0]["door_type"], "single")
        self.assertEqual(result["vision_status"], "failed")

    def test_incomplete_provider_never_calls_network(self):
        with patch.object(evidence, "_request_vision", side_effect=AssertionError("network forbidden")):
            result = evidence.extract_source_hints(self.path, self.plan, provider={}, enable_vision=True)
        self.assertTrue(any("incomplete" in w for w in result["warnings"]))

    def test_actual_request_contract_with_mocked_transport(self):
        class Response:
            status_code = 200

            def json(self):
                return {"choices": [{"message": {"content": '{"doors": [], "furniture": []}'}}]}

        with patch("requests.post", return_value=Response()) as post:
            result = evidence.extract_source_hints(self.path, self.plan, provider=self.provider, enable_vision=True)
        self.assertEqual(result["vision_status"], "completed")
        self.assertEqual(post.call_args.args[0], "https://provider.invalid/v1/chat/completions")
        self.assertEqual(post.call_args.kwargs["json"]["response_format"], {"type": "json_object"})
        self.assertFalse(post.call_args.kwargs["allow_redirects"])
        self.assertNotIn("test-secret", json.dumps(result))

    def test_vision_cannot_add_unsupported_sliding_or_double_leaf(self):
        for kind in ("sliding", "double"):
            payload = {"doors": [{"opening_id": "d1", "hinge_px": [70, 140], "leaf_tip_px": [70, 80],
                "door_type": kind, "confidence": 0.99}], "furniture": []}
            with patch.object(evidence, "_request_vision", return_value=payload):
                result = evidence.extract_source_hints(self.path, self.plan, provider=self.provider, enable_vision=True)
            self.assertEqual(result["doors"][0]["door_type"], "unknown")
            self.assertTrue(any("additional leaf/track evidence" in w for w in result["warnings"]))


if __name__ == "__main__":
    unittest.main()
