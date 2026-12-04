# Cyclistics V3 — adaptive policy lab (experimental)

This isolated branch preserves V1, V2, their experiments and the original
Java/NetLogo/RoboFlow source. New work is a small **Python cellular network**
(two bike corridors, three blocks, two intermediate junctions), not a
replacement for NetLogo or a field-validated digital twin.

## Run
From the repo root (Python 3.11+):
```powershell
python -m pip install -e .
python -m unittest discover -s tests -p test_v3_lab.py -v
python -m cyclistics.v3_lab --rate 900 --seed 754 --replicates 10
python -m cyclistics.v3_server
```
Open http://127.0.0.1:8000/v3.html. Use Run paired policies or import outputs/v3_lab.json.
Playback shows actual simulated positions, blocked cells, stop counts,
forecast updates, clearance events and policy decisions. Change rate, seed, horizon and optional count/job files in the browser; the loopback server runs real Python simulations and returns replay data. This is local execution followed by playback, not live Java/NetLogo coordination.
The file contains per-seed metrics; no results are claimed before running it.

## What is modeled
One-second discrete ticks; one agent per cell; two parallel cycling corridors
linked at x=0,6,12; exits at x=18. Clearance jobs appear at cells 5,11,17;
one crew serves jobs nonpreemptively, with hypothetical service times.
FIFO vs priority (2*upstream riders + age/15) with deterministic ties.
A detour is a lateral step and counts as a model maneuver, not a near miss.
No cars or crash proxies in V3; use the original V2 mixed-traffic model
for those distinct experiments.

Adaptive lookahead compares wait/FIFO, detour/FIFO and detour/priority every
15 ticks and when a report or count update arrives. Each candidate gets the
same 45-tick forecast arrivals and current known jobs, not the future actual
arrival stream or unknown reports. Lower cost = person-ticks + 2*stopped
ticks + 4*detours + 10*unfinished. These are illustrative modeling weights,
not policy recommendations for NYC. Crew service already started is not
preempted. The fixed policies and adaptive policy share realized arrivals
and jobs; compare all metrics including unfinished riders, not just delay.
Repeated seeds are paired; the JSON retains each metric, not a confidence
interval. No learning/training is performed.

## Count assimilation
Pass --observations examples/v3_synthetic_counts.json to test demand updates.
Each record contains tick, count, interval_s, source; observations are
available only after the interval ends. New estimate =
(1-alpha)*previous estimate + alpha*observed hourly rate. This changes the
lookahead forecast only, not synthetic arrivals. The sample is explicitly
synthetic. Real counts need matched counter/segment, known timestamp and
interval, quality checks, and a documented mapping to simulation ticks.
This is simple observation-driven demand estimation, not validated state
estimation or a live digital twin.

## Existing components (not replaced)
- NetLogo V1 and V2: open the original models; V2 includes cars, merges and
  conflict surrogates. A separate native V3 network model is experimental.
- Roboflow: follow docs/v2_integrations_quickstart.md; use authorized image,
  selected model, private environment key, independent lane-overlap review.
  A detector box is not proof of blockage. Do not commit images/keys.
- Java DEVS-Suite: see devsjava/README.md and docs/v2_devs_replay.md.
  The historical fixture ran with an external JAR; new coordinator replay
  must be tested with the compatible external JAR. V3's event log is Python.
- ArcGIS: web/index.html imports source-backed WGS84 GeoJSON. V3 cells are
  schematic and are not geocoded. Browser deployment remains separate.

## Remaining work
Actual image inference and labeled vision evaluation, source-backed real count
assimilation, verified external Java coordinator replay/log export, native
NetLogo V3 runtime verification, and a shared cross-engine contract.
Do not present separate engines as live synchronized or their metrics as
equivalent. Parallel execution and live map deployment are optional follow-ups.

## Native NetLogo V3
Open `netlogo/Cyclistics_Network_v3.nlogo` using NetLogo 6.3.0. Choose demand, obstruction duration, seed, run length, detour and clearance priority; press Setup then Go. Compare the four configurations with `behaviorspace_v3.xml`. This is an independent native model, not the Python adaptive policy engine. Headless workflow `v3-netlogo.yml` checks conservation and cell exclusion. Runtime results are pending until the workflow finishes.

## Existing visual and vision tools
The earlier Python DES inspector (`web/lab.html`, `cyclistics.visual_lab`), reviewed vision scenario (`cyclistics.review_vision_candidate`), vision evaluation (`cyclistics.vision_evaluation`), and replay map exporter were carried into this branch unchanged from their feature branches. See `docs/visual_lab_quickstart.md` and `docs/three_extensions_demo.md`. They still require their documented real input and runtime checks.
