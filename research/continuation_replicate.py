"""Locked independent late-outage CPU replication of the max-vs-sum ablation."""

from __future__ import annotations

import argparse
import csv
import json
import random
import statistics as stats
from collections import defaultdict
from pathlib import Path

from research.continuation_bench import collect
from research.continuation_data import load
from research.worker_bench import quantile


INPUT = Path(__file__).with_name("continuation_j60.json")
CASES = ("healthy", "late0", "late1")
MODES = ("single", "paced_sum", "guard_max")
COSTS = ("total_cpu_ms", "controller_cpu_ms", "worker_cpu_ms", "packets", "failed_rounds")


def compare(rows):
    by_fixture = defaultdict(list)
    for r in rows:
        by_fixture[r["family"], r["layout"], r["case"], r["policy"]].append(r)
    groups = defaultdict(list)
    for family, layout in sorted({(r["family"], r["layout"]) for r in rows}):
        row = {}
        for mode in MODES:
            healthy, a, b = (by_fixture[family, layout, case, mode] for case in CASES)
            if any(len(xs) != 2 for xs in (healthy, a, b)):
                raise ValueError("Unpaired observations")
            row[mode] = dict(
                healthy_ms=stats.median(x["wall_ms"] for x in healthy),
                worst_late_ms=max(stats.median(x["wall_ms"] for x in a), stats.median(x["wall_ms"] for x in b)),
                **{k: sum(r[k] for r in (*a, *b)) for k in COSTS}
            )
        groups[family].append(row)
    blocks = list(groups.values())
    full = [r for block in blocks for r in block]
    rng = random.Random(2879)
    boot = [[r for family in rng.choices(blocks, k=len(blocks))
             for r in rng.choices(family, k=len(family))] for _ in range(1500)]
    def scores(sample, pol):
        return {**{k: quantile([x[pol][k] for x in sample], .95)
                   for k in ("worst_late_ms", "healthy_ms")},
                **{k: sum(x[pol][k] for x in sample) for k in COSTS}}
    totals = {p: scores(full, p) for p in MODES}
    ci = {}
    for baseline in ("single", "paced_sum"):
        samples = defaultdict(list)
        for cluster in boot:
            a, b = scores(cluster, "guard_max"), scores(cluster, baseline)
            for key in ("worst_late_ms", "healthy_ms", "total_cpu_ms", "controller_cpu_ms", "packets"):
                samples[key].append(a[key] / b[key] - 1)
        ci[baseline] = {k: [quantile(v, .025), quantile(v, .975)] for k, v in samples.items()}
    return {"families": len(blocks), "layouts": len(full), "totals": totals, "guard_relative_ci": ci}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--download", action="store_true")
    args = cli.parse_args()
    data = load(args.root, manifest=INPUT, download=args.download)
    r = collect(args.root, "evaluation", "varied", 3, 1, True, 2, dataset=data,
                cases=CASES, modes=MODES, layout_ids=(90, 91, 92, 93, 94, 95))
    r["summary"] = compare(r["rows"])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(r, indent=2, sort_keys=True) + "\n")
    with args.output.with_suffix(".csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(r["rows"][0]), lineterminator="\n")
        w.writeheader()
        w.writerows(r["rows"])


if __name__ == "__main__":
    main()
