"""Tests for the reviewed-vision workflow; fixtures are synthetic."""
import unittest
from cyclistics.observation_contract import OBSERVATION_SCHEMA
from cyclistics.review_vision_candidate import review_candidate
from cyclistics.v2_event_bridge import event_from_reviewed_observation, validate_events


class ReviewedVisionTests(unittest.TestCase):
    def setUp(self):
        self.candidate = {
            "schema": OBSERVATION_SCHEMA,
            "observation_id": "test-frame:0",
            "source": "roboflow",
            "observed_at_utc": "2026-11-14T16:30:00Z",
            "object_class": "truck",
            "confidence": 0.9,
            "bbox_norm_xyxy": [0.2, 0.3, 0.6, 0.7],
            "lane_overlap": None,
            "segment_id": None,
        }

    def review(self, rows=None, **kwargs):
        options = dict(observation_id="test-frame:0", segment_id="test-segment",
                       approved=True)
        options.update(kwargs)
        return review_candidate([self.candidate] if rows is None else rows,
                                **options)

    def test_review_then_replay(self):
        reviewed = self.review()
        self.assertTrue(reviewed["lane_overlap"])
        self.assertIsNone(self.candidate["lane_overlap"])
        events = event_from_reviewed_observation(
            reviewed, approved=True, start_tick=12, duration_s=8,
            scenario_id="test-scenario")
        ordered = validate_events(list(events))
        self.assertEqual([row["simulated_time_s"] for row in ordered], [12, 20])

    def test_requires_approval(self):
        with self.assertRaises(ValueError):
            self.review(approved=False)

    def test_requires_unique_candidate(self):
        with self.assertRaises(ValueError):
            self.review([self.candidate, self.candidate])

    def test_unknown_candidate(self):
        with self.assertRaises(ValueError):
            self.review(observation_id="missing")

    def test_rejects_non_roboflow_source(self):
        with self.assertRaises(ValueError):
            self.review([dict(self.candidate, source="synthetic_fixture")])

    def test_requires_segment(self):
        with self.assertRaises(ValueError):
            self.review(segment_id=" ")

    def test_rejects_already_reviewed(self):
        with self.assertRaises(ValueError):
            self.review([dict(self.candidate, lane_overlap=False)])


if __name__ == "__main__":
    unittest.main()
