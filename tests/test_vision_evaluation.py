import tempfile
import unittest
from pathlib import Path

from cyclistics.vision_evaluation import classification_metrics, evaluate, lane_candidates


def candidate(ident="frame:0", bbox=None, confidence=0.9, label="truck"):
    return dict(schema="cyclistics.observation.v1", observation_id=ident,
                source="roboflow", observed_at_utc="2026-11-14T16:30:00Z",
                object_class=label, confidence=confidence,
                bbox_norm_xyxy=bbox or [0.3, 0.2, 0.5, 0.8],
                lane_overlap=None, segment_id=None)


class VisionEvaluationTests(unittest.TestCase):
    def test_lane_region_and_threshold(self):
        rows = [candidate(), candidate("outside", [0.7, 0.2, 0.9, 0.8]),
                candidate("low", confidence=0.2), candidate("person", label="person")]
        self.assertEqual(lane_candidates(rows, [0.2, 0.6, 0.6, 1], ["truck"]),
                         ["frame:0"])
        self.assertIsNone(rows[0]["lane_overlap"])

    def test_invalid_roi(self):
        with self.assertRaises(ValueError):
            lane_candidates([], [0.7, 0.6, 0.2, 1], ["truck"])

    def test_duplicate_candidates(self):
        with self.assertRaises(ValueError):
            lane_candidates([candidate(), candidate()], [0, 0, 1, 1], ["truck"])

    def test_confusion_matrix(self):
        m = classification_metrics([(True, True), (False, True),
                                    (False, False), (True, False)])
        self.assertEqual([m[k] for k in ("tp", "fp", "tn", "fn")], [1, 1, 1, 1])
        self.assertEqual(m["precision"], 0.5)
        self.assertEqual(m["recall"], 0.5)
        self.assertEqual(m["f1"], 0.5)

    def test_undefined_metric(self):
        self.assertIsNone(classification_metrics([(False, False)])["precision"])

    def test_evaluate_with_injected_mock(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "a.jpg").write_bytes(b"mock-a")
            (root / "b.jpg").write_bytes(b"mock-b")
            def frame(ident, blocked):
                return dict(frame_id=ident, image=ident + ".jpg", blocked=blocked,
                            authorized=True, lane_roi=[0, 0, 1, 1],
                            observed_at_utc="2026-11-14T16:30:00Z")
            manifest = dict(model_id="mock/1", vehicle_classes=["truck"],
                            confidence=0.5, frames=[frame("a", True), frame("b", False)])
            def infer(path, **kwargs):
                return [candidate("a:0")] if path.name == "a.jpg" else []
            result = evaluate(manifest, directory=root, infer=infer)
            self.assertEqual(result["metrics"]["accuracy"], 1)
            self.assertFalse(result["field_validated"])
            manifest["frames"][1]["authorized"] = False
            with self.assertRaises(ValueError):
                evaluate(manifest, directory=root, infer=infer)


if __name__ == "__main__":
    unittest.main()
