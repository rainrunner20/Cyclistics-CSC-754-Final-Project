# V3 research protocol (before results)

Use the Python cellular model only. Native NetLogo V3 and Java remain separate.
No field validation or real crash estimates. All count data below are synthetic.

## Questions and hypotheses
1. Do larger demand and crew workloads increase stopped time? Expect nonlinear
   increases under saturation; do not assume monotonicity.
2. Does adding detours, priority scheduling, or adaptive selection improve the
   paired outcome? Expect differences to vary by demand and workload.
3. Does count assimilation help under changing demand? Compare the same realized
   arrivals with different information, including delayed, biased and missing counts.
4. Is more lookahead worth its wall-clock cost? Compare 15/30/45/60/120 seconds.
5. Does the controller generalize to a distinct late-cluster demand scenario and
   disjoint seeds? Report failures and ties as well as improvements.

## Design
360 simulated seconds; three clearance jobs, one nonpreemptive crew. Fixed
weights and rules, no training or tuning on holdout. Sensitivity: four demand
levels (300/600/900/1200), three workloads, four policies, 20 seeds = 960 runs.
Stress: nine demand levels to 3600 (the Bernoulli model ceiling). Ablation:
wait/detour crossed with FIFO/priority plus adaptive with and without counts;
two changing-demand patterns. Robustness: same realized surge with six count
treatments. Lookahead: five horizons; held-out late cluster uses 1500/h base
demand, 90-second jobs and seeds 2754 onward. Same arrivals/jobs within each
paired group. Every scenario uses the existing synthetic generator.

## Analysis
Report stopped cyclist-seconds, completion fraction, unfinished riders,
peak stopped count (not a physical queue measurement), detours, outstanding
jobs and the fixed model objective. Person-ticks include unfinished riders
and entry backlog. A lower score is not automatically better safety or
field performance. Runtime measures include policy computation, not GUI.
Report paired differences with approximate two-sided t intervals for n=3
(pilot, extremely uncertain) and n=20 (full); inspect distributions and
outliers. wins/losses columns mean lower/higher numerical value, not always
better (e.g. higher completion fraction is desirable). Intervals are
individual, unadjusted and exploratory; no blanket significance claims.

## Run
```powershell
python -m pip install -e .
python -m cyclistics.v3_research --seeds 3 --output outputs/v3_pilot
python -m cyclistics.v3_research --seeds 20 --output outputs/v3_full
```

Outputs: raw_runs.csv, paired_summary.csv, manifest.json with hashes and
wall-clock provenance. GitHub PR CI runs the 3-seed pilot; manually dispatch
the workflow or run locally for the full 20-seed study. Do not use pilot
outcomes to claim full-study results. Preserve negative findings.

## Limits / next
Count errors are independent perturbations of past synthetic arrival counts.
False obstruction reports are NOT modeled: the existing engine observes true
blockage state. Separating physical blockage from detected reports needs
another verified model change. Real Roboflow precision/recall requires
authorized annotated frames and a real detector, not synthetic scores.
Actual NYC time series and external DEVS-Suite coordinator checks remain
separate. No conflict-risk proxy in this V3 network. No full queue stability
claim from finite horizon, and one crew only. Parallel processing is not
implemented; measure the sequential run first.
