"""Prespecified paired V3 experiments; no external data or crash claims."""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
import os
import platform
import random
import statistics as st
import time
from collections import defaultdict
from pathlib import Path
from .v3_lab import Job, run

HORIZON = 360
RATES = (300, 600, 900, 1200, 1500, 1800, 2400, 3000, 3600)
WORK = (30, 60, 120)
FIXED = ("wait_fifo", "detour_fifo", "wait_priority", "detour_priority")
METRICS = ("arrived", "departed", "unfinished", "person_ticks", "stopped_ticks",
           "peak_queue", "detours", "blocked_jobs_end")


def scenario(seed, rate, work, pattern="steady"):
    """Shared realized demand and clearance workload, separate from forecasts."""
    rng = random.Random(seed)
    if pattern == "steady":
        rates = [rate] * HORIZON
    elif pattern == "surge":
        rates = [rate if t < 120 or t >= 240 else min(3600, rate * 2)
                 for t in range(HORIZON)]
    elif pattern == "late_cluster":
        rates = [rate // 2 if t < 180 else min(3600, rate * 2)
                 for t in range(HORIZON)]
    else:
        raise ValueError("Unknown pattern")
    arrivals = [rng.random() < r / 3600 for r in rates]
    times = (40, 45, 50) if pattern != "late_cluster" else (150, 155, 160)
    jobs = [Job(str(i), cell, t, work) for i, (cell, t) in
            enumerate(zip((5, 11, 17), times))]
    return arrivals, jobs


def counts(arrivals, error="exact"):
    """Synthetic retrospective count observations. No future leakage."""
    if error not in ("exact", "under20", "over20", "delay30", "missing", "none"):
        raise ValueError("Unknown observation treatment")
    if error == "none":
        return []
    out = []
    for end in range(60, len(arrivals), 60):
        if error == "missing" and end % 120 == 0:
            continue
        n = sum(arrivals[end - 60:end])
        if error == "under20":
            n = round(n * .8)
        if error == "over20":
            n = min(60, round(n * 1.2))
        t = end + (30 if error == "delay30" else 0)
        if t < len(arrivals):
            out.append({"tick": t, "count": n, "interval_s": 60,
                        "source": "synthetic_" + error})
    return out


def execute(family, rate, work, seed, pattern, label, mode, error="none", look=45):
    arrivals, jobs = scenario(seed, rate, work, pattern)
    obs = counts(arrivals, error)
    start = time.perf_counter()
    result = run(mode, arrivals, jobs, rate, seed, obs, .4, False,
                 lookahead_s=look, research=True)
    elapsed = time.perf_counter() - start
    m = result["metrics"]
    assert m["arrived"] == sum(arrivals)
    assert m["arrived"] == m["departed"] + m["unfinished"]
    return dict(family=family, rate=rate, work=work, seed=seed, pattern=pattern,
                treatment=label, mode=mode, observation=error, lookahead_s=look,
                **m, runtime_s=elapsed,
                completion_fraction=m["departed"]/m["arrived"] if m["arrived"] else 1.,
                stopped_per_arrival=m["stopped_ticks"]/m["arrived"] if m["arrived"] else 0.,
                cost=m["person_ticks"]+2*m["stopped_ticks"]+4*m["detours"]+10*m["unfinished"])


def design(n):
    for seed in range(754, 754+n):
        # Full 4 demand x 3 workloads x 4 policies matrix.
        for rate in RATES[:4]:
            for work in WORK:
                for mode in ("wait_fifo", "detour_fifo", "detour_priority", "adaptive"):
                    yield ("sensitivity", rate, work, seed, "steady", mode, mode)
        for rate in RATES:
            for mode in ("wait_fifo", "detour_priority", "adaptive"):
                yield ("stress", rate, 60, seed, "steady", mode, mode)
        for pattern in ("surge", "late_cluster"):
            for mode in FIXED:
                yield ("ablation", 900, 60, seed, pattern, mode, mode)
            for error in ("none", "exact"):
                yield ("ablation", 900, 60, seed, pattern, "adaptive_"+error, "adaptive", error)
        for error in ("none", "exact", "under20", "over20", "delay30", "missing"):
            yield ("robustness", 900, 60, seed, "surge", error, "adaptive", error)
        for look in (15, 30, 45, 60, 120):
            yield ("lookahead", 900, 60, seed, "surge", str(look), "adaptive", "exact", look)
    # Hold-out seed range and different scenario pattern, not used to choose weights.
    for seed in range(2754, 2754+n):
        for mode in FIXED + ("adaptive",):
            yield ("holdout", 1500, 90, seed, "late_cluster", mode, mode,
                   "exact" if mode == "adaptive" else "none")


def write_csv(path, rows):
    if not rows:
        raise ValueError("No rows")
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


GROUP = ("family", "rate", "work", "pattern")
VALUES = ("cost", "stopped_ticks", "stopped_per_arrival", "completion_fraction",
          "unfinished", "peak_queue", "runtime_s", "detours", "blocked_jobs_end")
BASE = {"sensitivity":"wait_fifo", "stress":"wait_fifo", "ablation":"wait_fifo",
        "robustness":"none", "lookahead":"45", "holdout":"wait_fifo"}


def summarize(rows):
    groups = defaultdict(dict)
    for r in rows:
        key = tuple(r[k] for k in GROUP) + (r["treatment"],)
        if r["seed"] in groups[key]:
            raise ValueError("Duplicate paired seed")
        groups[key][r["seed"]] = r
    summaries = []
    for key, data in sorted(groups.items()):
        base = groups[key[:-1] + (BASE[key[0]],)]
        if set(data) != set(base):
            raise ValueError("Unpaired comparison")
        for metric in VALUES:
            values = [data[s][metric] for s in sorted(data)]
            diffs = [data[s][metric]-base[s][metric] for s in sorted(data)]
            n = len(values)
            sd = st.stdev(diffs) if n > 1 else None
            # Student t critical values for n=3 or n=20; normal approximation
            # deliberately not used. Other sample sizes get no interval.
            t = {3:4.303, 20:2.093}.get(n)
            half = t*sd/math.sqrt(n) if t is not None and sd is not None else None
            delta = st.mean(diffs)
            summaries.append(dict(zip(GROUP+("treatment",),key),
                baseline=BASE[key[0]], metric=metric, n=n,
                mean=st.mean(values), sd=st.stdev(values) if n>1 else None,
                paired_delta=delta, ci_low=delta-half if half is not None else None,
                ci_high=delta+half if half is not None else None,
                wins=sum(d < 0 for d in diffs), ties=sum(d == 0 for d in diffs),
                losses=sum(d > 0 for d in diffs)))
    return summaries


def run_study(n, output):
    if type(n) is not int or n not in (3,20):
        raise ValueError("Choose 3 or 20 seeds")
    output=Path(output)
    output.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    rows = [execute(*case) for case in design(n)]
    summary = summarize(rows)
    raw, stats = output/"raw_runs.csv", output/"paired_summary.csv"
    write_csv(raw, rows)
    write_csv(stats, summary)
    digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    manifest = {"study":"v3_research_v1", "synthetic":True, "n_seeds":n,
                "runs":len(rows), "horizon_s":HORIZON, "wall_s":time.perf_counter()-start,
                "python":platform.python_version(), "platform":platform.platform(),
                "git_sha":os.environ.get("GITHUB_SHA"),
                "sha256":{f.name:digest(f) for f in (raw,stats,Path(__file__),Path(__file__).with_name("v3_lab.py"))}}
    (output/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    report={"schema":"cyclistics.v3.research.v1","manifest":manifest,"rows":rows,
            "summary":summary,"csv_files":{f.name:f.read_bytes().decode("utf-8") for f in (raw,stats)}}
    (output/"research_report.json").write_text(json.dumps(report,allow_nan=False)+"\n",encoding="utf-8")
    return report


def replay_case(row):
    if not isinstance(row,dict):
        raise ValueError("Expected research case")
    for case in design(20):
        family,rate,work,seed,pattern,label,mode,*rest=case
        error=rest[0] if rest else "none"
        look=rest[1] if len(rest)>1 else 45
        key=dict(family=family,rate=rate,work=work,seed=seed,pattern=pattern,
                 treatment=label,mode=mode,observation=error,lookahead_s=look)
        if all(row.get(k)==v for k,v in key.items()):
            arrivals,jobs=scenario(seed,rate,work,pattern)
            result=run(mode,arrivals,jobs,rate,seed,counts(arrivals,error),.4,True,
                       lookahead_s=look,research=True)
            if any(k in row and row[k]!=result["metrics"][k] for k in METRICS):
                raise ValueError("Replay metrics differ; verify model version")
            return {"case":key,"result":result}
    raise ValueError("Unknown research case")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seeds",type=int,choices=(3,20),default=3)
    p.add_argument("--output",type=Path,default=Path("outputs/v3_research"))
    a=p.parse_args()
    report=run_study(a.seeds,a.output)
    print(json.dumps(report["manifest"],indent=2))
    for r in report["summary"]:
        if r["family"] in ("holdout","robustness","lookahead") and r["metric"]=="cost":
            print(r["family"],r["treatment"],"mean",round(r["mean"],2),
                  "delta",round(r["paired_delta"],2),"lower/tie/higher",r["wins"],r["ties"],r["losses"])


if __name__ == "__main__":
    main()
