"""Experimental V3: discrete cellular corridor, clearance scheduling and lookahead.

Synthetic one-second ticks; no measured road geometry, cars, or crash-risk claims.
The V1/V2 engines are unchanged. Observations update the demand forecast, not
the synthetic ground truth. This is a Python model, not a Java coordinator.
"""
from __future__ import annotations
import argparse
import copy
import json
import math
import random
from dataclasses import dataclass, field
from pathlib import Path

LENGTH = 18
JUNCTIONS = (0, 6, 12)
CELLS = (5, 11, 17)
POLICIES = ("wait_fifo", "detour_fifo", "detour_priority")
MODES = POLICIES + ("adaptive",)


@dataclass(frozen=True)
class Job:
    id: str
    cell: int
    release: int
    duration: int


@dataclass
class State:
    tick: int = 0
    riders: dict = field(default_factory=dict)
    pending: int = 0
    arrived: int = 0
    departed: int = 0
    blocked: dict = field(default_factory=dict)
    crew: str | None = None
    remaining: int = 0
    person_ticks: int = 0
    stopped_ticks: int = 0
    detours: int = 0
    peak_queue: int = 0
    events: list = field(default_factory=list)


def validate_jobs(jobs, horizon):
    if len(jobs) > 30:
        raise ValueError("At most 30 jobs")
    ids = set()
    for j in jobs:
        if not isinstance(j.id, str) or not j.id or j.id in ids:
            raise ValueError("Unique nonempty job IDs required")
        if type(j.cell) is not int or j.cell not in CELLS:
            raise ValueError("Obstruction must be on a supported primary-lane cell")
        if (type(j.release) is not int or not 0 <= j.release < horizon
                or type(j.duration) is not int or not 1 <= j.duration <= 600):
            raise ValueError("Invalid job time or clearance work")
        ids.add(j.id)


def observations_by_tick(rows, horizon):
    """Count observations refer to a completed interval ending at tick."""
    result = {}
    for row in rows:
        t, count, seconds = (row[k] for k in ("tick", "count", "interval_s"))
        if (type(t) is not int or not 1 <= t < horizon or t in result
                or type(count) is not int or count < 0
                or type(seconds) is not int or not 1 <= seconds <= t):
            raise ValueError("Invalid/duplicate count observation")
        rate = 3600 * count / seconds
        if rate > 3600:
            raise ValueError("Count exceeds supported one-arrival-per-tick rate")
        source = row.get("source")
        if not isinstance(source, str) or not source.strip():
            raise ValueError("Observation requires source label")
        result[t] = (rate, source)
    return result


def queue_at(s, cell):
    return sum(y == 0 and cell - 5 <= x < cell for x, y in s.riders.values())


def choose_job(s, priority):
    jobs = list(s.blocked.values())
    if not jobs:
        return None
    if priority:
        # Aging adds one point per 15 s; queue adds two points per rider.
        return min(jobs, key=lambda j: (-(2 * queue_at(s, j.cell)
                     + (s.tick - j.release) / 15), j.release, j.id))
    return min(jobs, key=lambda j: (j.release, j.id))


def advance(s, jobs, arrival, policy, record=False):
    """One tick. Nonpreemptive crew; front-to-back exclusion movement."""
    t = s.tick
    def event(kind, **fields):
        if record:
            s.events.append({"tick": t, "event": kind, **fields})
    for j in jobs:
        if j.release == t:
            s.blocked[j.id] = j
            event("obstruction_report", job=j.id, cell=j.cell)
    if s.crew is None and s.blocked:
        j = choose_job(s, policy in ("detour_priority", "wait_priority"))
        s.crew, s.remaining = j.id, j.duration
        event("clearance_start", job=j.id, cell=j.cell)
    occupied = set(s.riders.values())
    blocked = {j.cell for j in s.blocked.values()}
    s.arrived += int(arrival)
    s.pending += int(arrival)
    if s.pending and (0, 0) not in occupied:
        s.riders[s.arrived - s.pending + 1] = (0, 0)
        s.pending -= 1
        occupied.add((0, 0))
    # Rider IDs are arrival order. New admissions are unique, even with backlog.
    stopped = s.pending
    for rider in sorted(s.riders, key=lambda k: (-s.riders[k][0], k)):
        x, y = s.riders[rider]
        occupied.remove((x, y))
        if x == LENGTH:
            del s.riders[rider]
            s.departed += 1
            continue
        target = (x + 1, y)
        if policy in ("detour_fifo", "detour_priority") and x in JUNCTIONS:
            ahead = any(x < b <= x + 6 for b in blocked)
            alternate = (x, 1 - y)
            if ((y == 0 and ahead) or (y == 1 and not ahead)) and alternate not in occupied:
                target = alternate
                if y == 0:
                    s.detours += 1
        if target in occupied or (target[1] == 0 and target[0] in blocked):
            target = (x, y)
            stopped += 1
        s.riders[rider] = target
        occupied.add(target)
    s.person_ticks += s.pending + len(s.riders)
    s.stopped_ticks += stopped
    s.peak_queue = max(s.peak_queue, stopped)
    if s.crew is not None:
        s.remaining -= 1
        if s.remaining == 0:
            j = s.blocked.pop(s.crew)
            if record:
                s.events.append({"tick": t + 1, "event": "clearance_complete",
                                 "job": j.id, "cell": j.cell})
            s.crew = None
    s.tick += 1
    assert s.arrived == s.departed + s.pending + len(s.riders)
    assert len(set(s.riders.values())) == len(s.riders)
    return stopped


def lookahead(s, rate, seed, horizon=45, policies=POLICIES):
    """Use common forecast draws, never the unrevealed realized arrivals/jobs."""
    rng = random.Random(seed * 1000003 + s.tick)
    arrivals = [rng.random() < rate / 3600 for _ in range(horizon)]
    scores = {}
    for policy in policies:
        candidate = copy.deepcopy(s)
        candidate.events = []
        for arrival in arrivals:
            advance(candidate, (), arrival, policy)
        scores[policy] = ((candidate.person_ticks - s.person_ticks)
                          + 2 * (candidate.stopped_ticks - s.stopped_ticks)
                          + 4 * (candidate.detours - s.detours)
                          + 10 * (candidate.pending + len(candidate.riders)))
    return min(policies, key=lambda p: (scores[p], policies.index(p))), scores


def run(mode, arrivals, jobs, rate, seed, observations=(), alpha=.4, trace=True, *, lookahead_s=45, research=False):
    if mode not in MODES + ("wait_priority",):
        raise ValueError("Unknown policy")
    if not 0 <= rate <= 3600 or not 0 <= alpha <= 1:
        raise ValueError("Invalid demand or assimilation weight")
    if type(lookahead_s) is not int or not 1 <= lookahead_s <= 300:
        raise ValueError("Lookahead must be 1..300 ticks")
    validate_jobs(jobs, len(arrivals))
    obs = observations_by_tick(observations, len(arrivals))
    state = State()
    frames, decisions, updates = [], [], []
    estimate = float(rate)
    policy = "wait_fifo" if mode == "adaptive" else mode
    for t, arrival in enumerate(arrivals):
        if t in obs:
            observed, source = obs[t]
            before = estimate
            estimate = (1 - alpha) * estimate + alpha * observed
            updates.append({"tick": t, "before": before, "observed": observed,
                            "after": estimate, "source": source})
        # Lookahead runs before newly released jobs become visible; next decision
        # occurs immediately after their arrival as well as periodically.
        if mode == "adaptive" and (t % 15 == 0 or t in obs
                                    or any(j.release == t for j in jobs)):
            visible = copy.deepcopy(state)
            for j in jobs:
                if j.release == t:
                    visible.blocked[j.id] = j
            policy, scores = lookahead(visible, estimate, seed, lookahead_s,
                                       POLICIES + ("wait_priority",) if research else POLICIES)
            decisions.append({"tick": t, "policy": policy, "scores": scores})
        stopped = advance(state, jobs, arrival, policy, record=trace)
        if trace:
            frames.append({"tick": state.tick, "riders": list(state.riders.values()),
                "blocked": sorted({j.cell for j in state.blocked.values()}),
                "crew": state.crew, "pending": state.pending, "stopped": stopped,
                "arrived": state.arrived, "departed": state.departed,
                "detours": state.detours, "estimate": estimate, "policy": policy})
    return {"mode": mode, "metrics": {
        "arrived": state.arrived, "departed": state.departed,
        "unfinished": state.pending + len(state.riders),
        "person_ticks": state.person_ticks, "stopped_ticks": state.stopped_ticks,
        "peak_queue": state.peak_queue, "detours": state.detours,
        "blocked_jobs_end": len(state.blocked)},
        "frames": frames, "events": state.events, "decisions": decisions,
        "updates": updates}


def compare(rate=900, horizon=240, seed=754, observations=(), alpha=.4,
            jobs=None, trace=True):
    if (type(horizon) is not int or not 30 <= horizon <= 1800
            or type(seed) is not int or not 0 <= rate <= 3600
            or not math.isfinite(alpha) or not 0 <= alpha <= 1):
        raise ValueError("Invalid scenario configuration")
    if jobs is None:
        jobs = [Job("A", 5, horizon // 6, 60),
                Job("B", 11, horizon // 6 + 5, 40),
                Job("C", 17, horizon // 2, 45)]
    rng = random.Random(seed)
    arrivals = [rng.random() < rate / 3600 for _ in range(horizon)]
    return {"schema": "cyclistics.v3.lab.v1", "engine": "python_cellular_network",
            "data_status": "synthetic_scenario_with_optional_count_assimilation",
            "rate": rate, "horizon": horizon, "seed": seed, "alpha": alpha,
            "jobs": [vars(j) for j in jobs],
            "policies": [run(p, arrivals, jobs, rate, seed, observations, alpha, trace)
                         for p in MODES]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--rate", type=float, default=900)
    p.add_argument("--horizon", type=int, default=240)
    p.add_argument("--seed", type=int, default=754)
    p.add_argument("--alpha", type=float, default=.4)
    p.add_argument("--observations", type=Path)
    p.add_argument("--jobs", type=Path)
    p.add_argument("--replicates", type=int, default=1)
    p.add_argument("--output", type=Path, default=Path("outputs/v3_lab.json"))
    a = p.parse_args()
    if not 1 <= a.replicates <= 100:
        p.error("replicates must be 1..100")
    observations = json.loads(a.observations.read_text()) if a.observations else []
    jobs = [Job(**j) for j in json.loads(a.jobs.read_text())] if a.jobs else None
    payload = compare(a.rate, a.horizon, a.seed, observations, a.alpha, jobs)
    if a.replicates > 1:
        payload["replicates"] = [
            {"seed": a.seed + i, "metrics": {p["mode"]: p["metrics"]
             for p in compare(a.rate, a.horizon, a.seed + i, observations,
                              a.alpha, jobs, trace=False)["policies"]}}
            for i in range(a.replicates)]
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(a.output)


if __name__ == "__main__":
    main()
