"""Map a completed NetLogo run to an independently sourced segment location."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

from .v2_geojson import build_geojson
from .v2_event_bridge import validate_events


def build_map(metrics, events, location):
    ordered = validate_events(events)
    if location["segment_id"] != ordered[0]["segment_id"]:
        raise ValueError("Location must refer to the replay segment")
    if len(metrics) != 1 or metrics[0]["conservation_ok"].lower() != "true":
        raise ValueError("Exactly one completed, conserved NetLogo run required")
    metric = metrics[0]
    horizon = int(metric["horizon_s"])
    if horizon <= 0 or ordered[-1]["simulated_time_s"] > horizon:
        raise ValueError("Replay must fit inside the simulated horizon")
    return build_geojson([dict(
        longitude=location["longitude"], latitude=location["latitude"],
        location_source=location["location_source"],
        scenario_id=ordered[0]["scenario_id"], event_type="scenario_result",
        simulated_time_s=horizon, data_status="simulated",
        mean_queue_cyclists=float(metric["mean_bike_queue"]),
    )])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("metrics", "events", "location", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--confirm-matched-run", action="store_true",
                        help="Confirm the metrics were exported from this exact replay")
    args = parser.parse_args()
    if not args.confirm_matched_run:
        parser.error("Confirm the metrics belong to the selected replay")
    with args.metrics.open(encoding="utf-8-sig", newline="") as f:
        metrics = list(csv.DictReader(f))
    doc = build_map(metrics, json.loads(args.events.read_text(encoding="utf-8")),
                    json.loads(args.location.read_text(encoding="utf-8")))
    doc["cyclistics_provenance"] = {
        "sha256": {key: hashlib.sha256(getattr(args, key).read_bytes()).hexdigest()
                   for key in ("metrics", "events", "location")},
        "run_association": "operator-confirmed, not independently proven",
        "field_validated": False,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(doc, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print("Exported one simulated result marker; source location requires independent verification.")


if __name__ == "__main__":
    main()
