import unittest

from cyclistics.replay_map import build_map
from cyclistics.v2_event_bridge import event_from_reviewed_observation


class ReplayMapTests(unittest.TestCase):
    def setUp(self):
        self.events = list(event_from_reviewed_observation(dict(
            schema="cyclistics.observation.v1", observation_id="fixture",
            source="synthetic_fixture", observed_at_utc="2026-11-14T16:30:00Z",
            object_class="truck", confidence=0.9, bbox_norm_xyxy=[0, 0, 1, 1],
            lane_overlap=True, segment_id="test-segment"),
            approved=True, start_tick=45, duration_s=120, scenario_id="test-scenario"))
        self.location = dict(segment_id="test-segment", longitude=0.5, latitude=0.5,
                             location_source="unit test coordinate only")
        self.metrics = [dict(horizon_s="300", conservation_ok="true", mean_bike_queue="2.5")]

    def test_map_preserves_units_and_source(self):
        feature = build_map(self.metrics, self.events, self.location)["features"][0]
        self.assertEqual(feature["properties"]["mean_queue_cyclists"], 2.5)
        self.assertEqual(feature["properties"]["simulated_time_s"], 300)
        self.assertEqual(feature["properties"]["data_status"], "simulated")
        self.assertEqual(feature["geometry"]["coordinates"], [0.5, 0.5])

    def test_wrong_segment(self):
        self.location["segment_id"] = "different"
        with self.assertRaises(ValueError):
            build_map(self.metrics, self.events, self.location)

    def test_unfinished_run(self):
        self.metrics[0]["horizon_s"] = "100"
        with self.assertRaises(ValueError):
            build_map(self.metrics, self.events, self.location)

    def test_failed_conservation(self):
        self.metrics[0]["conservation_ok"] = "false"
        with self.assertRaises(ValueError):
            build_map(self.metrics, self.events, self.location)


if __name__ == "__main__":
    unittest.main()
