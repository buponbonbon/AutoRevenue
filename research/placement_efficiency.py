"""Predeclared cost check of exact pruning; not a replacement for primary holdout."""

from __future__ import annotations

import argparse
import itertools
import json
import multiprocessing as mp
import random
import statistics as stats
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

from research import placement as m
from research.placement_bench import CASES, DOMAINS, HERE, execute, fixture, shape
from research.release_study import dense_slice
from research.replay import read_graph
from research.worker_bench import Job, _hash, quantile, worker


def check_solver():
    rng = random.Random(202641)
    snapshots = []
    for seed in range(400):
        d = tuple(tuple(rng.randrange(800, 9000) for _ in DOMAINS) for _ in range(6))
        tail = tuple(rng.randrange(1000, 16000) for _ in d)
        data = m.Placement(d, tail, d, DOMAINS, 14000, 7500)
        free = (0, 1, 2, 3) if seed % 3 == 0 else (0, 2, 3)
        running = () if 1 in free else ((5, 1, rng.randrange(1000, 8000)),)
        snapshots.append((data, (0, 1, 2, 3, 4), free, running, frozenset(), (5000, 0) if running else (0, 0)))
    results = {p: [] for p in ("robust", "pruned")}
    counts = {}
    for p in results:
        with patch.object(m, "recovery_completion", wraps=m.recovery_completion) as counter:
            for q in snapshots:
                results[p].append(m.choose(*q, p))
            counts[p] = counter.call_count
    if results["robust"] != results["pruned"]:
        raise ArithmeticError("Pruned choice differed from exact enumeration")
    clocks = {p: [] for p in results}
    for _ in range(5):
        for p in rng.sample(list(results), len(results)):
            now = time.process_time_ns()
            for q in snapshots:
                m.choose(*q, p)
            clocks[p].append((time.process_time_ns() - now) / 1e6)
    return {"snapshots": len(snapshots), "exact_recovery_evaluations": counts,
            "batch_cpu_ms": clocks, "median_batch_cpu_ms": {p: stats.median(v) for p, v in clocks.items()}}


def study(root):
    manifest = json.loads(HERE.read_bytes())
    graphs = {
        r["family"]: dense_slice(read_graph(root / r["path"], r["sha256"]), limit=36)
        for r in manifest["instances"] if r["family"] in {"rnaseq", "sarek"}
    }
    graphs.update(lane=shape("lane", 36, 615), mixed=shape("mixed", 36, 618))
    pools = [ProcessPoolExecutor(1, mp_context=mp.get_context("spawn")) for _ in DOMAINS]
    records = []
    calibration = []
    pols = ("mean", "robust", "pruned")
    try:
        for p in pools:
            p.submit(worker, Job(5000, 0, False, 1)).result()
            for _ in range(3):
                t = time.monotonic_ns()
                cpu, _, _ = p.submit(worker, Job(8000, 0, False, 1)).result()
                calibration.append(max(cpu, time.monotonic_ns() - t) / 8000)
        for name, layout, case in itertools.product(graphs, (46, 47), CASES):
            f = fixture(graphs[name], layout, round(stats.median(calibration)))
            for pol in sorted(pols, key=lambda p: _hash("pruned", name, layout, case, p)):
                records.append(dict(family=name, layout=layout, case=case, policy=pol,
                                    **asdict(execute(pools, f, case, layout, pol))))
    finally:
        for p in pools:
            p.shutdown()
    summary = {}
    for p in pols:
        r = [a for a in records if a["policy"] == p]
        summary[p] = dict(n=len(r), p95_ms=quantile([a["wall_ms"] for a in r], .95),
                          controller_cpu_s=sum(a["controller_cpu_ms"] for a in r) / 1e3,
                          total_cpu_s=sum(a["total_cpu_ms"] for a in r) / 1e3)
    return {"solver": check_solver(), "execution": summary, "rows": records}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    r = study(a.root)
    a.output.write_text(json.dumps(r, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in r.items() if k != "rows"}, indent=2))


if __name__ == "__main__":
    main()
