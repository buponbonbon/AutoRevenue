"""Mechanism check: a later short report overtakes an older long request."""

from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import random
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from itertools import pairwise

from research.envelope import list_plan
from research.scheduler import Resources, Route, Task
from research.worker_bench import freeze, Job, quantile, run, worker


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", type=int, default=30)
    args = parser.parse_args()
    if args.pairs < 1:
        parser.error("Require at least one pair")
    def task(name, domain, rounds, parents=()):
        return Task(name, 1, (
            Route("primary", domain, Resources(rounds, 0, 0)),
            Route("fallback", "safe", Resources(rounds, 0, 0)),
        ), parents)
    tasks = [task("slow", "a", 1900), task("boot", "b", 150),
             task("witness", "a", 120, ("boot",))]
    for parent, child in pairwise(["witness"] + [f"chain-{i}" for i in range(8)]):
        tasks.append(task(child, "a", 1200, (parent,)))
    plan = list_plan(tuple(tasks), 2)
    bounds = freeze(plan, 3500, 3300)
    declared = tuple(
        (
            Job(t.routes[0].cost.effort, 3_000_000, False, i + 1,
                None, 48_000_000 if t.id == "slow" else 0),
            Job(t.routes[1].cost.effort, 0, False, i + 1)
        )
        for i, t in enumerate(plan.tasks)
    )
    records = {}
    rng = random.Random(52)
    with ProcessPoolExecutor(2, mp_context=mp.get_context("spawn")) as pool:
        for f in [pool.submit(worker, Job(150, 0, False, 1)) for _ in range(4)]:
            f.result()
        for mode in ("healthy", "late-onset"):
            cohort = tuple(
                (replace(p, onset_offset_ns=14_000_000) if mode == "late-onset" and
                 t.routes[0].capability == "a" else p, b)
                for t, (p, b) in zip(plan.tasks, declared)
            )
            rows = {key: [] for key in ("window", "watermark")}
            for _ in range(args.pairs):
                for key in rng.sample(tuple(rows), len(rows)):
                    rows[key].append(run(pool, plan, cohort, bounds, key))
            records[mode] = {
                key: {
                    "pairs": len(values), "p95_ms": quantile([r.wall_ms for r in values], 0.95),
                    "total_cpu_s": sum(r.total_cpu_ms for r in values) / 1000,
                    "max_failed_rounds": max(r.wasted_rounds for r in values),
                    "early_refunds": sum(r.early_refunds for r in values),
                    "max_exposure": max(r.peak_exposure for r in values),
                }
                for key, values in rows.items()
            }
    print(json.dumps(records, indent=2))


if __name__ == "__main__":
    main()
