"""Paired discrete-event simulation. Synthetic labels are never used for selection."""
from dataclasses import replace
from math import ceil
from random import Random
from statistics import mean

from .queue_policy import QueueCase, choose, displaced_indices, protection


def generate_trace(seed: int, count: int, arrival_mean: float, service_mean: float) -> list[QueueCase]:
    rng = Random(seed)
    trace = []
    arrival = 0.0
    for i in range(count):
        if i:
            arrival += max(1.0, rng.expovariate(1 / arrival_mean))
        positive = rng.random() < .25
        flagged = rng.random() < (.75 if positive else .12)
        manual = rng.random() < .10
        # Synthetic research fixture only: emergency flags are externally assigned.
        emergency = rng.random() < .03
        trace.append(QueueCase(f"SIM-{i+1:03d}", round(arrival, 2), flagged and not manual,
                               emergency, 0, round(service_mean * rng.uniform(.7, 1.3), 2),
                               positive, manual))
    return trace


def replay(trace: list[QueueCase], policy: str, cap: int, max_wait: float) -> dict:
    future = sorted((replace(c, bypasses=0) for c in trace), key=lambda c: (c.arrival, c.code))
    pending = []
    rows = []
    cursor = 0
    clock = 0.0
    violations = 0
    while cursor < len(future) or pending:
        if not pending and cursor < len(future):
            clock = max(clock, future[cursor].arrival)
        while cursor < len(future) and future[cursor].arrival <= clock:
            pending.append(future[cursor])
            cursor += 1
        idx, reason = choose(pending, clock, policy, cap, max_wait)
        case = pending[idx]
        for i in displaced_indices(pending, idx, reason):
            if policy == "vigil" and protection(pending[i], clock, cap, max_wait):
                violations += 1
            pending[i].bypasses += 1
        pending.pop(idx)
        rows.append({"case_code": case.code, "arrival_seconds": case.arrival,
                     "start_seconds": round(clock, 2), "wait_seconds": round(clock-case.arrival, 2),
                     "service_seconds": case.service, "positive": case.positive,
                     "flagged": case.flagged, "manual_review": case.manual_review,
                     "emergency": case.emergency, "bypasses": case.bypasses, "reason": reason})
        clock += case.service
    return {"rows": rows, "protection_violations": violations}


def summarize(rows: list[dict], violations: int = 0) -> dict:
    waits = sorted(r["wait_seconds"] for r in rows)
    positives = [r["wait_seconds"] for r in rows if r["positive"] is True]
    missed = [r["wait_seconds"] for r in rows if r["positive"] is True and not r["flagged"]]
    manual = [r["wait_seconds"] for r in rows if r["manual_review"]]
    def avg(values):
        return round(mean(values), 2) if values else None
    return {"completed": len(rows), "mean_wait_seconds": avg(waits),
            "p95_wait_seconds": waits[ceil(.95*len(waits))-1] if waits else None,
            "max_wait_seconds": max(waits, default=0),
            "positive_count": len(positives), "positive_mean_wait_seconds": avg(positives),
            "missed_positive_count": len(missed), "missed_positive_mean_wait_seconds": avg(missed),
            "missed_positive_max_wait_seconds": max(missed) if missed else None,
            "manual_review_count": len(manual), "manual_review_mean_wait_seconds": avg(manual),
            "max_bypasses": max((r["bypasses"] for r in rows), default=0),
            "protection_violations": violations}


def simulate(seed=42, count=60, arrival_mean=90, service_mean=180, cap=2, max_wait=600, repeats=5) -> dict:
    policies = ("fifo", "flags", "vigil")
    traces = {p: [] for p in policies}
    violations = dict.fromkeys(policies, 0)
    first = {}
    for run in range(repeats):
        trace = generate_trace(seed+run, count, arrival_mean, service_mean)
        for policy in policies:
            result = replay(trace, policy, cap, max_wait)
            if run == 0:
                first[policy] = result["rows"]
            traces[policy].extend(result["rows"])
            violations[policy] += result["protection_violations"]
    return {"source": "synthetic", "seed": seed, "cases_per_run": count, "repeats": repeats,
            "arrival_mean_seconds": arrival_mean, "service_mean_seconds": service_mean,
            "bypass_cap": cap, "wait_protection_seconds": max_wait,
            "policies": [{"policy": p, **summarize(traces[p], violations[p]), "first_run": first[p]} for p in policies]}
