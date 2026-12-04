"""Turn a manually reviewed Roboflow candidate into a hypothetical replay."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .observation_contract import validate_observation
from .v2_event_bridge import build_replay_package, event_from_reviewed_observation


def review_candidate(candidates: list[dict], *, observation_id: str,
                     segment_id: str, approved: bool) -> dict:
    """Select one candidate only after a human confirms lane occupation."""
    if approved is not True:
        raise ValueError("Explicit confirmation of lane occupation is required")
    if not isinstance(candidates, list):
        raise ValueError("Expected a list of detection candidates")
    rows = [validate_observation(row) for row in candidates]
    matches = [row for row in rows if row["observation_id"] == observation_id]
    if len(matches) != 1:
        raise ValueError("Select exactly one observation by its unique ID")
    item = matches[0]
    if item["source"] != "roboflow":
        raise ValueError("This workflow accepts Roboflow candidates only")
    if item["lane_overlap"] is not None or item["segment_id"] is not None:
        raise ValueError("Expected an unreviewed adapter output")
    if not isinstance(segment_id, str) or not segment_id.strip():
        raise ValueError("A checked street segment identifier is required")
    # This records the human decision, not an automated ML classification.
    return validate_observation(dict(item, lane_overlap=True,
                                     segment_id=segment_id))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--observation-id", required=True)
    parser.add_argument("--segment-id", required=True)
    parser.add_argument("--confirm-lane-occupation", action="store_true")
    parser.add_argument("--start-tick", type=int, required=True)
    parser.add_argument("--duration-s", type=int, required=True)
    parser.add_argument("--scenario-id", required=True)
    parser.add_argument("--outdir", type=Path, required=True)
    args = parser.parse_args()
    candidates = json.loads(args.input.read_text(encoding="utf-8"))
    item = review_candidate(
        candidates, observation_id=args.observation_id,
        segment_id=args.segment_id, approved=args.confirm_lane_occupation,
    )
    events = event_from_reviewed_observation(
        item, approved=args.confirm_lane_occupation,
        start_tick=args.start_tick, duration_s=args.duration_s,
        scenario_id=args.scenario_id,
    )
    manifest = build_replay_package(list(events), args.outdir)
    (args.outdir / "reviewed_observation.json").write_text(
        json.dumps(item, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"Created {manifest['event_count']} hypothetical scenario events.")
    print("Human-reviewed object detection; duration is a chosen simulation input.")


if __name__ == "__main__":
    main()
