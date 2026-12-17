"""Reproduce REPLAY_PROTOCOL.md. Only --download enables network access."""

from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import random
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from statistics import mean
from urllib.request import urlopen

from research.envelope import compile_envelope, list_plan
from research.parallel import execute
from research.scheduler import Resources, Route, Task, World


MANIFEST = Path(__file__).with_name("wf_manifest.json")
POLICIES = ("local", "shared", "single_flight", "pinned", "conservative", "envelope")


def read_graph(path: Path, expected: str) -> tuple[tuple[str, int, tuple[str, ...]], ...]:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"SHA-256 mismatch: {path}")
    wf = json.loads(data)["workflow"]
    specs, runs = wf["specification"]["tasks"], wf["execution"]["tasks"]
    times = {row["id"]: row["runtimeInSeconds"] for row in runs}
    if not (len(specs) == len(runs) == len(times)) or times.keys() != {s["id"] for s in specs}:
        raise ValueError(f"Task/measurement IDs disagree: {path}")
    edges = {(p, s["id"]) for s in specs for p in s["parents"]}
    if edges != {(s["id"], c) for s in specs for c in s["children"]} or min(times.values()) < 0:
        raise ValueError(f"Invalid dependency or duration: {path}")
    return tuple(
        (s["id"], max(1, round(1000 * times[s["id"]])), tuple(s["parents"]))
        for s in specs
    )


def _hash(text: str) -> int:
    return int(hashlib.sha256(text.encode()).hexdigest(), 16)


def workload(graph, domains: int, seed: int, slower: bool = False) -> tuple[Task, ...]:
    tasks = []
    for name, ticks, parents in graph:
        key = str(_hash(f"{seed}:{name}") % domains)
        primary = Route("primary", key, Resources(ticks, 0, 0))
        backup = Route("fallback", "isolated", Resources((3 * ticks + 1) // 2 if slower else ticks, 0, 0))
        tasks.append(Task(name, 1, (primary, backup), parents))
    return tuple(tasks)


def check_pair(plan, env, fault, eager, guarded) -> None:
    """Fail closed even under python -O; no skipped or uncharged work."""
    span = env.deadlines[fault] if fault is not None else plan.makespan
    lost = sum(plan.tasks[i].routes[0].cost.effort for i in env.exposed - env.gates
               if plan.tasks[i].routes[0].capability == fault)
    if (len(eager.verified) != len(plan.tasks) or guarded.verified != eager.verified
            or eager.makespan != span or guarded.makespan > span
            or not guarded.used.fits(eager.used) or guarded.failed_effort != lost
            or eager.used.effort - guarded.used.effort != eager.failed_effort - lost):
        raise ArithmeticError(f"Incident envelope violated: {fault}")


def layout(graph, width: int, domains: int, seed: int) -> dict:
    plan = list_plan(workload(graph, domains, seed), width)
    env = compile_envelope(plan)
    if set(plan.first) != set(map(str, range(domains))):
        raise ValueError("Empty domain in evaluation design")
    evidence = {t.id: "synthetic-output/" + t.id for t in plan.tasks}
    healthy = World(frozenset(), evidence)
    work = sum(t.routes[0].cost.effort for t in plan.tasks)
    controls = {
        "local": {"local": True}, "shared": {}, "single_flight": {"single_flight": True},
        "pinned": {"gates": env.pinned}, "conservative": {"gates": env.conservative},
        "envelope": {"gates": env.gates},
    }
    row = Counter()
    row.update({"width": width, "domains": domains, "seed": seed, "work": work,
                "n": len(graph), "exposed": len(env.exposed), "gated": len(env.gates),
                "extra_gates": len(env.gates - env.conservative)})
    for fault in [None, *sorted(plan.first)]:
        world = replace(healthy, blocked_capabilities=frozenset([fault]) if fault else frozenset())
        runs = {name: execute(plan, world, **control) for name, control in controls.items()}
        eager, guarded = runs["shared"], runs["envelope"]
        check_pair(plan, env, fault, eager, guarded)
        for name, result in runs.items():
            if result.verified != eager.verified:
                raise ArithmeticError("Different coverage in complete replay")
            if fault is None:
                row[name + "_late_healthy"] = int(result.makespan > eager.makespan)
                row[name + "_healthy_ratio"] = result.makespan / eager.makespan
            else:
                row[name + "_late"] += int(result.makespan > eager.makespan)
                row[name + "_earlier"] += int(result.makespan < eager.makespan)
                row[name + "_lost"] += result.failed_effort
                row[name + "_effort"] += result.used.effort
                row[name + "_span_ratio"] += result.makespan / eager.makespan / domains
        if fault is not None:
            cap = dict(budget=Resources(work, 0, 0), deadline=11 * plan.makespan // 10)
            quick = execute(plan, world, **cap)
            safe = execute(plan, world, env.gates, **cap)
            for bounded in (quick, safe):
                if bounded.used.effort > work or bounded.makespan > cap["deadline"]:
                    raise ArithmeticError("Hard limit exceeded")
            diff = safe.verified_value - quick.verified_value
            row["budget_wins"] += int(diff > 0)
            row["budget_losses"] += int(diff < 0)
            row["budget_shared"] += quick.verified_value / len(graph) / domains
            row["budget_envelope"] += safe.verified_value / len(graph) / domains

    double = replace(healthy, blocked_capabilities=frozenset(("0", "1")))
    one = replace(healthy, blocked_capabilities=frozenset(("0",)))
    elapsed = {
        (i, r): max(1, round(t.routes[r].cost.effort * (80 + _hash(f"time:{seed}:{t.id}:{r}") % 41) / 100))
        for i, t in enumerate(plan.tasks) for r in (0, 1)
    }
    for label, world, clock in (("double", double, None), ("jitter", one, elapsed)):
        a = execute(plan, world, elapsed=clock)
        b = execute(plan, world, env.gates, elapsed=clock)
        row[label + "_slower"] = int(b.makespan > a.makespan)
        row[label + "_max_ratio"] = b.makespan / a.makespan

    slow = list_plan(workload(graph, domains, seed, slower=True), width)
    other = compile_envelope(slow)
    for fault in sorted(slow.first):
        world = replace(healthy, blocked_capabilities=frozenset([fault]))
        a, b = execute(slow, world), execute(slow, world, other.gates)
        check_pair(slow, other, fault, a, b)
        row["slow_shared"] += a.failed_effort
        row["slow_envelope"] += b.failed_effort
    return dict(row)


def family_run(request):
    root, item = request
    graph = read_graph(root / item["path"], item["sha256"])
    rows = [
        dict(family=item["family"], **layout(graph, w, d, seed))
        for w, d, seed in itertools.product((4, 16, 32), (2, 4), range(16))
    ]
    return rows


def _average(rows, key):
    return mean(r[key] for r in rows)


def _reduction(rows, ref, policy):
    return mean(1 - r[policy] / r[ref] for r in rows)


def summarize(groups: list[list[dict]]) -> tuple[dict, list[dict]]:
    families = []
    for rows in groups:
        families.append({
            "family": rows[0]["family"], "tasks": rows[0]["n"],
            "waste_reduction": _reduction(rows, "shared_lost", "envelope_lost"),
            "total_effort_reduction": _reduction(rows, "shared_effort", "envelope_effort"),
            "slow_fallback_reduction": _reduction(rows, "slow_shared", "slow_envelope"),
            "bounded_delta": _average(rows, "budget_envelope") - _average(rows, "budget_shared"),
            "better_than_conservative": sum(r["envelope_lost"] < r["conservative_lost"] for r in rows),
            "pinned_overruns": sum(r["pinned_late"] for r in rows),
        })
    rows = [row for group in groups for row in group]
    values = [r["waste_reduction"] for r in families]
    rng = random.Random(71623)
    boot = sorted(mean(rng.choices(values, k=len(values))) for _ in range(10000))
    policies = {
        label: {
            "waste_reduction": _reduction(rows, "shared_lost", label + "_lost"),
            "total_effort_reduction": _reduction(rows, "shared_effort", label + "_effort"),
            "healthy_span_ratio": _average(rows, label + "_healthy_ratio"),
            "incident_span_ratio": _average(rows, label + "_span_ratio"),
            "slower_healthy": sum(r[label + "_late_healthy"] for r in rows),
            "slower_incident": sum(r[label + "_late"] for r in rows),
            "faster_incident": sum(r[label + "_earlier"] for r in rows),
        }
        for label in POLICIES
    }
    no_zero = [f["waste_reduction"] for f in families if f["family"] not in {"cutandrun", "taxprofiler"}]
    return {
        "n_families": len(groups), "n_layouts": len(rows), "n_incidents": sum(r["domains"] for r in rows),
        "n_improved_families": sum(x > 0 for x in values),
        "n_improved_layouts": sum(row["envelope_lost"] < row["shared_lost"] for row in rows),
        "pooled_secondary": {
            key: 1 - sum(r["envelope_" + key] for r in rows) / sum(r["shared_" + key] for r in rows)
            for key in ("lost", "effort")
        },
        "waste_reduction_interval": [boot[249], boot[9749]],
        "waste_reduction_without_nextflow": mean(no_zero) if no_zero else None,
        "waste_reduction_by_width": {
            w: _reduction([r for r in rows if r["width"] == w], "shared_lost", "envelope_lost")
            for w in (4, 16, 32)
        },
        "policies": policies,
        "layouts_better_than_conservative": sum(f["better_than_conservative"] for f in families),
        "bounded": {
            "shared": _average(rows, "budget_shared"), "envelope": _average(rows, "budget_envelope"),
            "wins": sum(r["budget_wins"] for r in rows), "losses": sum(r["budget_losses"] for r in rows),
        },
        "slow_fallback_reduction": _reduction(rows, "slow_shared", "slow_envelope"),
        "stress": {
            mode: {"slower": sum(r[mode + "_slower"] for r in rows),
                   "worst_span_ratio": max(r[mode + "_max_ratio"] for r in rows)}
            for mode in ("double", "jitter")
        },
    }, families


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def machine_sensitivity(root, items):
    """Exploratory: group by recorded execution machine, not hash buckets."""
    results = {}
    for item in items:
        path = root / item["path"]
        graph = read_graph(path, item["sha256"])
        runs = json.loads(path.read_bytes())["workflow"]["execution"]["tasks"]
        if not all(len(r.get("machines", ())) == 1 for r in runs):
            continue
        machines = {r["id"]: "host:" + r["machines"][0] for r in runs}
        jobs = tuple(
            replace(t, routes=(replace(t.routes[0], capability=machines[t.id]), t.routes[1]))
            for t in workload(graph, 1, 0)
        )
        evidence = {t.id: "synthetic-output/" + t.id for t in jobs}
        reductions = []
        for width in (4, 16, 32):
            plan = list_plan(jobs, width)
            env = compile_envelope(plan)
            before = after = 0
            for domain in sorted(plan.first):
                world = World(frozenset([domain]), evidence)
                a, b = execute(plan, world), execute(plan, world, env.gates)
                check_pair(plan, env, domain, a, b)
                before += a.failed_effort
                after += b.failed_effort
            reductions.append(1 - after / before)
        results[item["family"]] = {"domains": len(set(machines.values())), "reduction": mean(reductions)}
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Local WfInstances root (outside the repository)")
    parser.add_argument("--split", choices=("development", "evaluation"), default="development")
    parser.add_argument("--download", action="store_true", help="Fetch only missing pinned JSON inputs")
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--output", type=Path, help="Write summary.json and families.csv")
    parser.add_argument("--raw", type=Path, help="Also write per-layout counters as CSV")
    args = parser.parse_args()
    source = json.loads(MANIFEST.read_text(encoding="utf-8"))
    items = [i for i in source["instances"] if i["split"] == args.split]
    if args.download:
        for item in items:
            path = args.root / item["path"]
            if not path.exists():
                url = f"https://raw.githubusercontent.com/wfcommons/WfInstances/{source['revision']}/{item['path']}"
                with urlopen(url, timeout=45) as r:
                    data = r.read(2_000_000)
                if hashlib.sha256(data).hexdigest() != item["sha256"]:
                    raise ValueError(f"Download hash mismatch: {path}")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
    requests = [(args.root, i) for i in items]
    if args.jobs == 1:
        groups = [family_run(q) for q in requests]
    else:
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            groups = list(pool.map(family_run, requests))
    summary, families = summarize(groups)
    summary.update({"split": args.split, "revision": source["revision"]})
    summary["machine_proxy_exploratory"] = machine_sensitivity(args.root, items)
    rendered = json.dumps(summary, indent=2, sort_keys=True)
    print(rendered)
    if args.output:
        args.output.mkdir(exist_ok=True, parents=True)
        (args.output / "summary.json").write_text(rendered + "\n", encoding="utf-8")
        write_csv(args.output / "families.csv", families)
    if args.raw:
        write_csv(args.raw, [r for group in groups for r in group])


if __name__ == "__main__":
    main()
