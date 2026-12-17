"""Secondary finite-profile study; see INCIDENT_ENVELOPES.md (not the v1 lock)."""

from __future__ import annotations

import argparse
import itertools
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from statistics import mean

from research.envelope import compile_envelope, list_plan
from research.frontier import Profile, repair
from research.parallel import execute
from research.replay import MANIFEST, _hash, read_graph, workload
from research.scheduler import World


def profiles(plan):
    """All nominal pairs and ±20% common clock shifts with one failed domain."""
    panel = [Profile(frozenset(pair)) for pair in itertools.combinations(sorted(plan.first), 2)]
    for percent in (80, 120):
        clock = {(i, r): max(1, round(t.routes[r].cost.effort * percent / 100))
                 for i, t in enumerate(plan.tasks) for r in (0, 1)}
        panel.extend(Profile(frozenset([d]), clock) for d in sorted(plan.first))
    return tuple(panel)


def study(request):
    root, item = request
    graph = read_graph(root / item["path"], item["sha256"])
    evidence = {name: "synthetic-output/" + name for name, _, _ in graph}
    rows = []
    for width, k, seed in itertools.product((4, 16, 32), (2, 4), range(16, 24)):
        plan = list_plan(workload(graph, k, seed), width)
        nominal = compile_envelope(plan).gates
        panel = profiles(plan)
        result = repair(plan, panel)
        if not result.gates <= nominal:
            raise ArithmeticError("Not a subset of nominal gates")
        rejected = nominal != result.gates
        row = dict(rejected=int(rejected), salvaged=int(rejected and bool(result.gates)),
                   exact=int(result.exact), states=result.explored, replays=result.replays,
                   tested=len(panel), nominal_violations=0, repaired_violations=0)
        world = World(frozenset(), evidence)
        for s in panel:
            w = replace(world, blocked_capabilities=s.failed)
            baseline = execute(plan, w, elapsed=s.elapsed)
            for key, gates in (("nominal", nominal), ("repaired", result.gates)):
                run = execute(plan, w, gates, elapsed=s.elapsed)
                row[key + "_violations"] += int(
                    run.makespan > baseline.makespan or not run.used.fits(baseline.used)
                    or run.verified != baseline.verified
                )
        if row["repaired_violations"] or bool(row["nominal_violations"]) != rejected:
            raise ArithmeticError("Profile mismatch")
        # Deviations differ across tasks; never pass this clock to repair().
        noisy = {(i, r): max(1, round(
            t.routes[r].cost.effort * (80 + _hash(f"unseen:{seed}:{t.id}:{r}") % 41) / 100
        )) for i, t in enumerate(plan.tasks) for r in (0, 1)}
        fault = replace(world, blocked_capabilities=frozenset(["0"]))
        baseline = execute(plan, fault, elapsed=noisy)
        for key, gates in (("nominal", nominal), ("repaired", result.gates)):
            run = execute(plan, fault, gates, elapsed=noisy)
            row[key + "_unseen_slower"] = int(run.makespan > baseline.makespan)
        a = b = c = 0
        for key in sorted(plan.first):
            fault = replace(world, blocked_capabilities=frozenset([key]))
            base = execute(plan, fault)
            trial = execute(plan, fault, result.gates)
            if trial.makespan > base.makespan or not trial.used.fits(base.used):
                raise ArithmeticError("Lost single-incident guarantee")
            a += base.failed_effort
            b += execute(plan, fault, nominal).failed_effort
            c += trial.failed_effort
        row.update(nominal_reduction=1 - b / a, repaired_reduction=1 - c / a,
                   all_or_nothing_reduction=0 if rejected else 1 - b / a)
        rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    records = json.loads(MANIFEST.read_text(encoding="utf-8"))["instances"]
    requests = [(args.root, i) for i in records if i["split"] == "evaluation"]
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        rows = [r for group in pool.map(study, requests) for r in group]
    stats = {"layouts": len(rows), "max_states_observed": max(r["states"] for r in rows)}
    for key in rows[0]:
        agg = mean if key.endswith("_reduction") else sum
        stats[key] = agg(row[key] for row in rows)
    print(json.dumps(stats, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
