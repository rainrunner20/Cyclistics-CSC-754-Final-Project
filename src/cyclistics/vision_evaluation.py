"""Evaluate a vehicle detector plus a manually defined lane region.

A bounding-box bottom-center inside a rectangular image ROI is a heuristic,
not proof of obstruction, segmentation, or a measurement of blockage duration.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from .observation_contract import validate_observation
from .roboflow_adapter import infer_image_candidates


def _unit(value):
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError("Expected a normalized coordinate or confidence in [0, 1]")
    return float(value)


def lane_candidates(rows, roi, classes, confidence=0.5):
    """Return candidate IDs whose bottom-center is inside the configured ROI."""
    if not isinstance(roi, list) or len(roi) != 4:
        raise ValueError("ROI must be [xmin, ymin, xmax, ymax]")
    left, top, right, bottom = map(_unit, roi)
    if left >= right or top >= bottom:
        raise ValueError("Invalid lane ROI")
    confidence = _unit(confidence)
    if (not isinstance(classes, list) or not classes
            or any(not isinstance(c, str) or not c.strip() for c in classes)):
        raise ValueError("Supply nonempty vehicle class names")
    if not isinstance(rows, list):
        raise ValueError("Expected candidate list")
    labels = {c.strip().casefold() for c in classes}
    selected = []
    seen = set()
    for raw in rows:
        row = validate_observation(raw)
        ident = row["observation_id"]
        if ident in seen:
            raise ValueError("Duplicate candidate ID")
        seen.add(ident)
        x1, _, x2, y2 = row["bbox_norm_xyxy"]
        if (row["object_class"].casefold() in labels
                and row["confidence"] >= confidence
                and left <= (x1 + x2) / 2 <= right and top <= y2 <= bottom):
            selected.append(ident)
    return selected


def classification_metrics(pairs):
    """Frame-level confusion matrix; undefined ratios are null, not zero."""
    if not pairs:
        raise ValueError("At least one labeled frame is required")
    tp = fp = tn = fn = 0
    for actual, predicted in pairs:
        if type(actual) is not bool or type(predicted) is not bool:
            raise ValueError("Labels and predictions must be boolean")
        tp += actual and predicted
        fp += not actual and predicted
        tn += not actual and not predicted
        fn += actual and not predicted
    def ratio(a, b):
        return a / b if b else None
    return dict(tp=tp, fp=fp, tn=tn, fn=fn, precision=ratio(tp, tp + fp),
                recall=ratio(tp, tp + fn), f1=ratio(2 * tp, 2 * tp + fp + fn),
                accuracy=ratio(tp + tn, len(pairs)), frames=len(pairs))


def evaluate(manifest, *, directory, infer=infer_image_candidates):
    """Run real hosted inference on separately labeled, authorized frames."""
    if not isinstance(manifest, dict):
        raise ValueError("Manifest must be a JSON object")
    model = manifest["model_id"]
    classes = manifest["vehicle_classes"]
    confidence = manifest["confidence"]
    frames = manifest["frames"]
    if not isinstance(model, str) or not model.strip():
        raise ValueError("Model ID/version required")
    if not isinstance(frames, list) or not frames:
        raise ValueError("Supply at least one labeled frame")
    prepared = []
    seen_ids, seen_hashes = set(), set()
    for frame in frames:
        ident = frame["frame_id"]
        if not isinstance(ident, str) or not ident.strip() or ident in seen_ids:
            raise ValueError("Frame IDs must be unique and nonempty")
        if frame.get("authorized") is not True or type(frame["blocked"]) is not bool:
            raise ValueError("Explicit authorization and independent boolean label required")
        path = Path(directory) / frame["image"]
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest in seen_hashes:
            raise ValueError("Duplicate image bytes in evaluation set")
        lane_candidates([], frame["lane_roi"], classes, confidence)
        seen_ids.add(ident)
        seen_hashes.add(digest)
        prepared.append((frame, path, digest))
    results = []
    for frame, path, digest in prepared:
        candidates = infer(path, model_id=model, api_key=None,
                           observed_at_utc=frame["observed_at_utc"], frame_id=frame["frame_id"])
        selected = lane_candidates(candidates, frame["lane_roi"], classes, confidence)
        results.append(dict(frame_id=frame["frame_id"], image_sha256=digest,
                            actual=frame["blocked"], predicted=bool(selected),
                            lane_roi=frame["lane_roi"], selected_ids=selected,
                            candidates=candidates))
    return dict(model_id=model, confidence=confidence, vehicle_classes=classes,
                method="vehicle box bottom-center within manually specified rectangular ROI",
                metrics=classification_metrics([(r["actual"], r["predicted"]) for r in results]),
                frames=results, field_validated=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--allow-hosted-inference", action="store_true",
                        help="Authorize sending all listed images to Roboflow")
    args = parser.parse_args()
    if not args.allow_hosted_inference:
        parser.error("Hosted inference transmits images; explicit permission is required")
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    report = evaluate(manifest, directory=args.manifest.parent)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(report["metrics"], indent=2))
    print("Frame-level detection plus ROI heuristic only; no field validation.")


if __name__ == "__main__":
    main()
