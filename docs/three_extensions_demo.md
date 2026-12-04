# Cyclistics: three extensions, one demonstration

The original single-lane sensitivity study stays unchanged. The aim here is to
show how a real image could inform a hypothetical mixed-traffic experiment
and how its result could be placed on a map.

## 1. Roboflow: find an object and review the lane

Choose an authorized street image, record its actual timestamp and segment,
and select an object-detection model. Use a held-out collection of both clear
and obstructed scenes to evaluate performance. A pretrained model is enough
for an initial inference demonstration; don't call it a model trained by us.

From the repository root (PowerShell):

```powershell
python -m pip install -e .
python -m pip install inference-sdk
# Set ROBOFLOW_API_KEY locally, without committing or sharing the key.
python -m cyclistics.roboflow_adapter --image "$env:CYCLISTICS_IMAGE" --model-id "$env:CYCLISTICS_MODEL" --observed-at-utc "$env:CYCLISTICS_CAPTURE_UTC" --frame-id frame-01 --output outputs/v2_candidates.json
Get-Content outputs/v2_candidates.json
```

Set those three CYCLISTICS environment variables to the real image path,
model ID/version and capture timestamp before running. Examine the original
image and its predicted bounding boxes; a truck detection alone does not
prove the truck is in the bicycle lane. If you can confirm occupation, select
the corresponding observation ID and checked segment:

```powershell
python -m cyclistics.review_vision_candidate --input outputs/v2_candidates.json --observation-id frame-01:0 --segment-id "$env:CYCLISTICS_SEGMENT" --confirm-lane-occupation --start-tick 45 --duration-s 120 --scenario-id reviewed-image-demo --outdir outputs/reviewed_replay
```

Replace frame-01:0 with the actual selected candidate. Do not use the
confirmation flag for unclear or unobstructed scenes. The 45-second start
and 120-second duration are illustrative simulation choices, not measurements
from a still image. The command creates a reviewed observation and a replay
CSV. Save the model/version, image permission, detection confidence and
review decision in your evidence notes. Keep private images and credentials
out of Git.

For an initial ML evaluation, label a small independent set of scenes as
blocked or clear, report true/false positives and negatives and precision
and recall. Distinguish object-detection performance from manual lane
review; automated lane classification is not implemented here.

## 2. NetLogo: test the effect on cyclists

Open netlogo/Cyclistics_Mixed_Traffic_v2.nlogo in NetLogo 6.3.0. Use the
reviewed replay CSV with the existing run-v2-replay command (provide its
correct absolute path using forward slashes). Keep demand, horizon and seed
fixed for a comparison, then compare merging enabled and disabled using
the model's existing controls and experiment exports. Check queue counts,
departures, merges, and the TTC-like exposure counter. Record the settings
and retain the actual outputs. These are hypothetical model responses, not
observed cyclist delays or collision predictions.

## 3. ArcGIS: show the geographic context

Use a source-backed WGS84 location for the checked street segment and a
mean queue measurement from the actual simulation run, with data_status
set to simulated. Prepare a JSON list using the existing v2_geojson
contract (see v2_integrations_quickstart.md); use event_type scenario_result
and the actual simulation time. Run:

```powershell
python -m cyclistics.v2_geojson --input outputs/my_checked_locations.json --output outputs/reviewed_scenario.geojson
python -m http.server 8000 --directory web
```

Open http://localhost:8000 and import the generated GeoJSON. Confirm the
marker, scenario filter, time slider, source label and queue units. A
real geographic location does not make a synthetic queue a field observation.
Keep a screenshot of the actual running viewer.

## Acceptance checklist

- [ ] Real authorized image and actual Roboflow inference output.
- [ ] Independent labeled evaluation set and reported errors; no claims of automated lane classification without an actual classifier.
- [ ] Reviewed candidate exported as a scenario; replay in real NetLogo and save results.
- [ ] Source-backed location and real simulation result displayed in the running ArcGIS viewer.
- [ ] Record what worked and what failed, with no API keys, private images or invented results.

The new review command bridges existing components; it does not implement
live synchronization, automatic lane segmentation, a trained model, or
field validation. Keep those distinctions in the presentation.

## Batch ML evaluation (extension)

Create a private JSON manifest outside the repository or under the ignored
outputs directory. Each frame must have an independently assigned blocked/clear
label, a real image capture timestamp, and permission for hosted inference.
The following is a schema example only: replace every illustrative value with
actual checked inputs, and include both blocked and clear scenes.

```json
{
  "model_id": "your-model/1",
  "vehicle_classes": ["car", "truck", "bus"],
  "confidence": 0.5,
  "frames": [
    {
      "frame_id": "example-01",
      "image": "path-relative-to-manifest.jpg",
      "observed_at_utc": "2026-11-14T16:30:00Z",
      "authorized": true,
      "blocked": true,
      "lane_roi": [0.2, 0.55, 0.6, 1.0]
    }
  ]
}
```

The lane ROI is a manually configured rectangular region in normalized image
coordinates [xmin, ymin, xmax, ymax], with the origin at the upper left.
A vehicle is flagged when its bounding-box bottom-center falls inside this
region and its confidence meets the threshold. This is a simple geometry
heuristic, not a trained lane-segmentation model; perspective, moving vehicles,
occlusion and poor ROI placement can cause errors. Do not interpret the score
as object-detection mAP. Use separate development and held-out frames,
avoid near-identical frames across sets, and fix the classes, ROI procedure and
threshold before evaluating. Record how labels were assigned and the class
balance. A small pilot of 20–40 varied authorized images is a starting point,
not a guarantee of adequate statistical power.

```powershell
python -m cyclistics.vision_evaluation --manifest outputs/vision_manifest.json --output outputs/vision_evaluation.json --allow-hosted-inference
```

The CLI sends images to Roboflow using the locally configured API key and
writes frame-level true/false positives/negatives, precision, recall, F1,
accuracy, candidate boxes and image hashes. Undefined ratios are null.
Use a reviewed candidate, not the automated flag alone, to trigger replay.
No actual image evaluation has been completed by adding this code.

## Export the exact replay for the map

Stop the NetLogo go loop and choose run length and demand settings. Ensure
the run length reaches the final scheduled event and the outputs folder exists.
In NetLogo Command Center (replace the path with your actual CSV):

```text
run-v2-replay-export "../outputs/reviewed_replay/netlogo_obstruction_events.csv"
```

This new command runs the replay and writes outputs/v2_metrics.csv and
outputs/v2_trajectories.csv using the existing v2 export procedure. Copy those
files into a uniquely named run directory immediately, because another run
overwrites them. Repeat with the same seed/demand/horizon and merging disabled
versus enabled; retain both output sets and record the settings.

Create a separate JSON location object with keys segment_id, longitude,
latitude, and location_source. Match the segment ID in simulation_events.json,
verify the actual WGS84 coordinates against an authoritative source, and record
that source. Then, from the repository root:

```powershell
python -m cyclistics.replay_map --metrics outputs/v2_metrics.csv --events outputs/reviewed_replay/simulation_events.json --location outputs/checked_segment.json --output outputs/reviewed_scenario.geojson --confirm-matched-run
python -m http.server 8000 --directory web
```

The map exporter checks the segment ID, conservation flag and horizon and
records hashes of the three input files. The operator must confirm the metrics
belong to that replay; the hashes alone do not establish that association.
Open localhost:8000, import the GeoJSON, verify the marker and filters, and
save a screenshot. This remains a simulated result at a real location.

## Remaining boundaries

The original v1 study is unchanged. Real Roboflow inference and held-out
evaluation need authorized images, model access and an API key. The newly
added NetLogo export command needs a real runtime test. ArcGIS needs checked
coordinates and a browser rendering test. Offline replay does not establish
live two-way synchronization; keep live coupling as future work unless
implemented and tested separately.
