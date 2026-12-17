"""Pre-specified matched P95 and CPU aggregation; no unpaired deletions."""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics as stats
from collections import defaultdict
from pathlib import Path

from research.placement_bench import CASES


METRICS = ("fault_p95_ms", "healthy_p95_ms", "total_cpu_ms")
LIMIT = {"fault_p95_ms": -.05, "healthy_p95_ms": .03, "total_cpu_ms": .03}
BOOTSTRAP_SEED = 6754901
DRAWS = 4000


def quantile(values, p):
    return sorted(values)[max(0, math.ceil(len(values) * p) - 1)]


def groups(rows):
    keys = {}
    arms = tuple(sorted({r["policy"] for r in rows}))
    for r in rows:
        k = r["family"], r["layout"], r["case"], r["policy"], r["replicate"]
        if (k in keys or r["completed"] != r["tasks"] or r["peak"] > r["cap"]
                or r["failed_rounds"] > r["cap"] or not math.isfinite(r["wall_ms"] + r["cpu_ms"])):
            raise ValueError("Duplicate, incomplete, unsafe or invalid observation")
        keys[k] = r
    families = defaultdict(set)
    for f, l, c, p, i in keys:
        families[f].add((l, i))
    sizes = {len(v) for v in families.values()}
    if len(sizes) != 1 or not arms:
        raise ValueError("Unbalanced panel")
    for f, combos in families.items():
        observed = {(l, c, p, i) for f2, l, c, p, i in keys if f2 == f}
        if observed != {(l, c, p, i) for (l, i) in combos for c in CASES for p in arms}:
            raise ValueError("Missing or extra matched cells")
    result = []
    for f, combos in sorted(families.items()):
        layouts = sorted({l for l, i in combos})
        by_arm = {}
        for p in arms:
            faults, healthy, cpu = [], [], 0
            for l in layouts:
                reps = sorted(i for l0, i in combos if l0 == l)
                y = {c: [keys[f, l, c, p, i] for i in reps] for c in CASES}
                healthy.append(stats.median(r["wall_ms"] for r in y["healthy"]))
                for case in ("initial", "late"):
                    faults.append(stats.median(max(a["wall_ms"], b["wall_ms"])
                                               for a, b in zip(y[case+"0"], y[case+"1"])))
                cpu += sum(r["cpu_ms"] for rr in y.values() for r in rr)
            by_arm[p] = (faults, healthy, cpu)
        result.append(by_arm)
    return arms, result


def point(clusters, arm, metric):
    k = METRICS.index(metric)
    if k == 2:
        return sum(value[arm][k] for value in clusters)
    return quantile([obs for value in clusters for obs in value[arm][k]], .95)


def report(named_panels, focal, controls, draws=DRAWS):
    data = {panel: groups(rows) for panel, rows in named_panels.items()}
    arms = tuple(data.values())[0][0]
    if not set((focal, *controls)) <= set(arms) or any(modes != arms for modes, _ in data.values()):
        raise ValueError("Arms differ from the declared matched comparison")
    clusters = [g for _, c in data.values() for g in c]
    by_group = {"pooled": clusters, **{p: c for p, (_, c) in data.items()}}
    points = {p: {m: {a: point(g, a, m) for a in arms} for m in METRICS}
              for p, g in by_group.items()}
    rng = random.Random(BOOTSTRAP_SEED)
    draws_by_metric = {m: {a: [] for a in controls} for m in METRICS}
    for _ in range(draws):
        draw = [rng.choice(c) for _, c in data.values() for __ in c]
        for m in METRICS:
            t = point(draw, focal, m)
            for a in controls:
                draws_by_metric[m][a].append(t / point(draw, a, m) - 1)
    pooled, passed = {}, {}
    for m in METRICS:
        pooled[m] = {}
        for a in controls:
            d = points["pooled"][m][focal] / points["pooled"][m][a] - 1
            x = draws_by_metric[m][a]
            ci = [quantile(x, .025), quantile(x, .975)]
            panel_ratios = {panel: points[panel][m][focal] / points[panel][m][a] - 1 for panel in data}
            trial_pass = (d <= LIMIT[m] and ci[1] < 0 and max(panel_ratios.values()) < 0
                          if m == "fault_p95_ms" else ci[1] <= LIMIT[m])
            pooled[m][a] = dict(ratio=d, interval=ci, panel_ratios=panel_ratios, passes=trial_pass)
        passed[m] = all(d["passes"] for d in pooled[m].values())
    return dict(focal=focal, controls=controls, draws=draws, bootstrap_seed=BOOTSTRAP_SEED,
                families={panel: len(c) for panel, (_, c) in data.items()}, points=points,
                contrasts=pooled, metric_pass=passed, all_quantitative_metrics_pass=all(passed.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path, nargs="+")
    parser.add_argument("--focal", default="coupon")
    parser.add_argument("--controls", default="single,paced_sum,fixed_max,guard_max,paced_max")
    parser.add_argument("--draws", type=int, default=DRAWS)
    args = parser.parse_args()
    measured = {p.stem: json.loads(p.read_bytes())["rows"] for p in args.results}
    print(json.dumps(report(measured, args.focal, tuple(args.controls.split(",")), args.draws),
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
