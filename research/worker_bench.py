"""Local process benchmark. No network or external workflow execution."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import multiprocessing as mp
import platform
import random
import statistics as stats
import time
from collections import defaultdict
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from dataclasses import dataclass, replace
from pathlib import Path

from research.dual import decide, Exposure, one_route_deadline, protected_horizon, select_wave
from research.envelope import compile_envelope, list_plan, Plan
from research.replay import MANIFEST, read_graph
from research.release_gate import PivotalExposure
from research.scheduler import Resources, Route, Task


POLICIES = ("eager", "pinned", "envelope", "single", "window", "watermark",
            "window_rescue", "window_wave", "watermark_wave")
WINDOW = ("window", "window_rescue", "window_wave", "watermark", "watermark_wave")
WATERMARK = ("watermark", "watermark_wave")
FAST = {"fast_window": "rolling", "fast_credit": "eager", "lazy_credit": "lazy"}
WAVE = ("window_wave", "watermark_wave")
CASES = ("healthy", "short", "late", "onset", "skew")
# Workers inherit neither the scenario from a global nor any material secrets.
# The work is a deterministic CPU kernel, not code extracted from WfInstances.
BLOCK = bytes(range(256)) * 8


@dataclass(frozen=True)
class Job:
    rounds: int
    signal_ns: int
    fail: bool
    marker: int
    onset_offset_ns: int | None = None
    success_delay_ns: int = 0


def worker(job: Job) -> tuple[int, int | None, int]:
    fail = job.fail
    start = time.process_time_ns()
    block = BLOCK
    for _ in range(job.rounds):
        block = hashlib.sha256(block).digest() + BLOCK
    # Equal work and accounted report latency on every policy.
    delay = job.signal_ns if fail else job.success_delay_ns
    if delay:
        time.sleep(delay / 1_000_000_000)
    return time.process_time_ns() - start, None if fail else job.marker, block[0]


def _hash(*values) -> int:
    data = ":".join(map(str, values)).encode()
    return int.from_bytes(hashlib.blake2s(data, digest_size=8).digest(), "big")


def make_plan(graph, domains, worker_count, layout):
    # Median-scaled, clipped task durations preserve some skew without making
    # one job dominate CPU time. This is not a replay of measured milliseconds.
    median = stats.median(t for _, t, _ in graph)
    workflow = []
    for name, d, parents in graph:
        rounds = int(max(200, min(2200, round(700 * (d / median) ** 0.38))))
        primary = Route("primary", str(_hash(layout, name) % domains), Resources(rounds, 0, 0))
        backup = Route("fallback", "safe", Resources((3 * rounds + 1) // 2, 0, 0))
        workflow.append(Task(name, 1, (primary, backup), parents))
    return list_plan(tuple(workflow), worker_count)


def make_scenario(plan: Plan, layout: int, case: str) -> tuple[tuple[Job, Job], ...]:
    domain0 = str(layout % 2)
    jobs = []
    for i, task in enumerate(plan.tasks):
        jitter = 75 + _hash("clock", layout, task.id) % 76
        affected = task.routes[0].capability == domain0 and case != "healthy"
        # The offline gateway snapshots domain state in dispatch order.
        signal = {"healthy": 0, "short": 1_100_000, "late": 6_500_000,
                  "onset": 6_500_000, "skew": 6_500_000}[case]
        onset = case in ("onset", "skew")
        fail = affected and not onset
        offset = (10_000_000 + 1_000_000 * (layout % 4)) if affected and onset else None
        # Delay one third of successful reports to create an explicit
        # information-order stress, not to imitate historical WfInstances faults.
        skew = 7_500_000 if case == "skew" and _hash("skew", layout, task.id) % 3 == 0 else 0
        primary = Job((task.routes[0].cost.effort * jitter + 99) // 100,
                      signal, fail, i + 1, offset, skew)
        backup = Job((task.routes[1].cost.effort * jitter + 99) // 100, 0, False, i + 1)
        jobs.append((primary, backup))
    return tuple(jobs)


@dataclass(frozen=True)
class Outcome:
    wall_ms: float
    total_cpu_ms: float
    failed_cpu_ms: float
    worker_cpu_ms: float
    control_cpu_ms: float
    wasted_rounds: int
    bypassed: int
    max_live: int
    deadline_missed: bool
    peak_exposure: int
    failed_primaries: int
    early_refunds: int
    ledger_refreshes: int


@dataclass(frozen=True)
class Frozen:
    primary: tuple[int, ...]
    backup: tuple[int, ...]
    finish: tuple[int, ...]
    horizon: int
    cap: int
    nominal_gate: tuple[int, ...]
    pinned: frozenset[int]
    envelope: frozenset[int]


def freeze(plan: Plan, ns_per_round: int, cap: int) -> Frozen:
    nominal = compile_envelope(plan)
    # Costs contain CPU plus an explicit predeclared fault-report allowance.
    # These are planning bounds. Actual deadline misses are NOT filtered out.
    p = tuple(math.ceil(1.65 * ns_per_round * t.routes[0].cost.effort) + 1_400_000 for t in plan.tasks)
    b = tuple(math.ceil(1.65 * ns_per_round * t.routes[1].cost.effort) + 450_000 for t in plan.tasks)
    horizon = protected_horizon(plan, tuple(map(max, p, b)))
    target = one_route_deadline(plan, p, b, math.ceil(1.04 * horizon))
    return Frozen(p, b, target.finish, target.horizon, cap,
                  tuple(x * ns_per_round for x in plan.report), nominal.pinned, nominal.gates)


def run(pool, plan: Plan, jobs, frozen: Frozen, policy: str) -> Outcome:
    assert policy in (*POLICIES, *FAST)
    tasks = plan.tasks
    graph_parents = [len(p) for p in plan.predecessors]
    ready = {i for i, num in enumerate(graph_parents) if num == 0}
    replies = {}
    retry = set()
    verified = set()
    status = defaultdict(lambda: "unknown")
    live = defaultdict(dict)
    active = defaultdict(int)
    ledgers = defaultdict(
        lambda: PivotalExposure(frozen.cap, FAST[policy])
        if policy in FAST else Exposure(frozen.cap, policy in WATERMARK)
    )
    capped = policy in WINDOW or policy in FAST
    peak = 0
    failures = early_refunds = 0
    worker_cpu = failed_cpu = failed_rounds = bypassed = max_live = 0
    start = time.monotonic_ns()
    c0 = time.process_time_ns()

    def cap(i):
        return tasks[i].routes[0].capability

    def charge(i):
        return (3 * tasks[i].routes[0].cost.effort + 1) // 2

    def book(d):
        return ledgers[d].used if capped else active[d]

    while len(verified) < len(tasks):
        # Observe all complete reports before scheduling any same-loop launches.
        for future in sorted((f for f in replies if f.done()), key=lambda f: replies[f][0]):
            i, r, seq = replies.pop(future)
            cpu, result, _ = future.result()
            worker_cpu += cpu
            if result is not None and result != i + 1:
                raise RuntimeError("Invalid evidence cannot release exposure")
            d = cap(i)
            if r == 0:
                del live[d][i]
                active[d] -= charge(i)
                if capped:
                    before = ledgers[d].used
                    ledgers[d].observe(seq, result is not None)
                    if before - ledgers[d].used > charge(i):
                        early_refunds += 1
                if result is None:
                    failures += 1
                    failed_cpu += cpu
                    failed_rounds += jobs[i][r].rounds
                    status[d] = "failed"
                    ready.add(i)
                    retry.add(i)
                    continue
                if status[d] != "failed":
                    status[d] = "healthy"
            if result != i + 1:
                raise RuntimeError("Missing or invalid worker evidence")
            verified.add(i)
            for nxt in plan.successors[i]:
                graph_parents[nxt] -= 1
                if graph_parents[nxt] == 0:
                    ready.add(nxt)

        t = time.monotonic_ns() - start
        wake_at = None
        # Retain fixed-worker order. Within simultaneously ready tasks, first
        # prefer an unobserved domain's affordable fast witness; then stable
        # plan order. The same ordering is used for every policy.
        def priority(i):
            if i not in retry and status[cap(i)] == "unknown" and not live[cap(i)]:
                return (0, frozen.primary[i], i)
            return (1, 0, i)
        selected = set()
        if policy in WAVE:
            proposals = defaultdict(list)
            for i in ready:
                d = cap(i)
                if i in retry or status[d] == "failed":
                    continue
                if t + frozen.primary[i] + frozen.backup[i] <= frozen.finish[i]:
                    slack = max(0, frozen.finish[i] - t - frozen.primary[i] - frozen.backup[i])
                    benefit = max(1, (frozen.backup[i] * frozen.backup[i]) // (slack + frozen.backup[i]))
                    proposals[d].append((i, charge(i), benefit))
            for d, items in proposals.items():
                capacity = frozen.cap - book(d)
                selected.update(select_wave(tuple(items), capacity))
        selected_domains = {cap(i) for i in selected}
        for i in sorted(ready, key=priority):
            t = time.monotonic_ns() - start
            d = cap(i)
            route = 0
            if i in retry or status[d] == "failed":
                route = 1
            elif policy in ("pinned", "envelope"):
                gates = frozen.pinned if policy == "pinned" else frozen.envelope
                if i in gates and t < frozen.nominal_gate[i] and not any(s == "failed" for s in status.values()):
                    w = frozen.nominal_gate[i]
                    wake_at = w if wake_at is None else min(w, wake_at)
                    continue
            elif capped:
                risk = charge(i)
                if policy in (*FAST, "window", "watermark"):
                    permitted = (ledgers[d].may_admit(risk) if policy in FAST
                                 else book(d) + risk <= frozen.cap)
                    if not permitted:
                        if live[d]:
                            continue
                        route = 1
                else:
                    decision = decide(now=t, finish=frozen.finish[i], primary=frozen.primary[i],
                                      backup=frozen.backup[i], status="unknown", reserved=book(d),
                                      risk=risk, cap=frozen.cap, live=len(live[d]),
                                      try_parallel=i in selected)
                    if policy in WAVE and i not in selected:
                        # Never let an unselected task steal admitted capacity.
                        last = frozen.finish[i] - frozen.backup[i]
                        if (live[d] or d in selected_domains) and t < last:
                            wake_at = last if wake_at is None else min(last, wake_at)
                            continue
                        route = 1
                    elif decision.choice == "hold":
                        w = decision.wake
                        wake_at = w if wake_at is None else min(w, wake_at)
                        continue
                    else:
                        route = int(decision.choice == "backup")
            elif policy == "single" and status[d] == "unknown" and live[d]:
                continue

            seq = 0
            if not route:
                live[d][i] = t + frozen.primary[i]
                active[d] += charge(i)
                if capped:
                    seq = ledgers[d].admit(charge(i))
                peak = max(peak, book(d) if capped else active[d])
            elif i not in retry:
                bypassed += 1
            ready.remove(i)
            job = jobs[i][route]
            # Injection is part of the local gateway, not the admission policy.
            if job.onset_offset_ns is not None:
                job = replace(job, fail=(time.monotonic_ns() - start >= job.onset_offset_ns))
            replies[pool.submit(worker, job)] = (i, route, seq)
            max_live = max(max_live, len(replies))

        if len(verified) == len(tasks):
            break
        timeout = None if wake_at is None else max(0, (wake_at - (time.monotonic_ns() - start)) / 1e9)
        if replies:
            wait(replies, timeout=timeout, return_when=FIRST_COMPLETED)
        elif timeout is not None:
            time.sleep(timeout)
        else:
            raise RuntimeError("Workers could not make progress")
    wall_ns = time.monotonic_ns() - start
    control = time.process_time_ns() - c0
    if capped and (peak > frozen.cap or failed_rounds > frozen.cap):
        raise RuntimeError("Pre-feedback exposure exceeded")
    return Outcome(wall_ns / 1e6, (worker_cpu + control) / 1e6, failed_cpu / 1e6, worker_cpu / 1e6,
                   control / 1e6, failed_rounds, bypassed, max_live, wall_ns > frozen.horizon, peak, failures, early_refunds,
                   sum(ledger.refreshes for ledger in ledgers.values()) if policy in FAST else 0)


def graph_for(name: str, root: Path, limit: int) -> tuple:
    row = next(r for r in json.loads(MANIFEST.read_bytes())["instances"] if r["family"] == name)
    return prefix(read_graph(root / row["path"], row["sha256"]), limit)


def prefix(graph, limit):
    """Take breadth-first topological tasks with all prerequisites retained."""
    known = set()
    subset = []
    left = sorted(graph)
    while left and len(subset) < limit:
        next_layer = [row for row in left if all(p in known for p in row[2])]
        if not next_layer:
            raise ValueError("Cyclic input")
        for row in next_layer:
            known.add(row[0])
            subset.append(row)
            if len(subset) >= limit:
                break
        left = [row for row in left if row[0] not in known]
    return tuple(subset)


def quantile(values, fraction):
    values = sorted(values)
    return values[math.ceil(fraction * len(values)) - 1]


def summarize(rows, policies, draws=1500, focal="watermark"):
    """Percentile interval from matched whole layout blocks within each family."""
    indexed = defaultdict(dict)
    for row in rows:
        key = row["family"], row["layout"], row["case"]
        indexed[key][row["policy"]] = row
    duos = list(indexed.values())
    if any(len(d) != len(policies) for d in duos):
        raise ValueError("Unpaired rows")
    rng = random.Random(2285)
    answer = {}
    for condition in ("all", *CASES):
        cohort = [d for key, d in indexed.items() if condition in (key[2], "all")]
        clusters = defaultdict(lambda: defaultdict(list))
        for key, duo in indexed.items():
            if condition in (key[2], "all"):
                clusters[key[0]][key[1]].append(duo)
        families = [list(group.values()) for group in clusters.values()]
        # Resample entire families AND layouts, in common across policies.
        # All modes within a selected block move together.
        samples = [
            [row for family in rng.choices(families, k=len(families))
             for block in rng.choices(family, k=len(family)) for row in block]
            for _ in range(draws)
        ]
        summary = {
            policy: dict(
                p95_ms=quantile([d[policy]["wall_ms"] for d in cohort], .95),
                total_cpu_s=sum(d[policy]["total_cpu_ms"] for d in cohort) / 1000,
                failed_cpu_s=sum(d[policy]["failed_cpu_ms"] for d in cohort) / 1000,
                misses=sum(d[policy]["deadline_missed"] for d in cohort),
                wasted_rounds=sum(d[policy]["wasted_rounds"] for d in cohort),
                early_refunds=sum(d[policy]["early_refunds"] for d in cohort),
                max_failed_rounds=max(d[policy]["wasted_rounds"] for d in cohort),
                max_exposure=max(d[policy]["peak_exposure"] for d in cohort),
                n=len(cohort),
            )
            for policy in policies
        }
        if focal in policies:
            for policy in policies:
                if policy == focal:
                    continue
                lat, cpu = [], []
                for batch in samples:
                    lat.append(quantile([d[focal]["wall_ms"] for d in batch], .95)
                               / quantile([d[policy]["wall_ms"] for d in batch], .95) - 1)
                    cpu.append(sum(d[focal]["total_cpu_ms"] for d in batch)
                               / sum(d[policy]["total_cpu_ms"] for d in batch) - 1)
                summary[policy][focal + "_relative_delta_interval"] = {
                    "p95": [quantile(lat, .025), quantile(lat, .975)],
                    "cpu": [quantile(cpu, .025), quantile(cpu, .975)],
                }
        answer[condition] = summary
    return answer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Existing SHA-256 pinned WfInstances")
    parser.add_argument("--split", choices=("development", "evaluation"), default="development")
    parser.add_argument("--layouts", type=int, default=None, help="Override for diagnostics only")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.workers < 2:
        parser.error("Select at least two workers")
    layouts = args.layouts or (3 if args.split == "development" else 6)
    manifest = json.loads(MANIFEST.read_bytes())
    names = [i["family"] for i in manifest["instances"] if i["split"] == args.split]
    policies = POLICIES
    rows = []
    with ProcessPoolExecutor(args.workers, mp_context=mp.get_context("spawn")) as pool:
        warm = [pool.submit(worker, Job(5000, 10_000_000, False, 1)) for _ in range(args.workers * 2)]
        for f in warm:
            f.result()
        samples = []
        for _ in range(7):
            start = time.monotonic_ns()
            result = pool.submit(worker, Job(8000, 0, False, 1)).result()
            samples.append(max(result[0], time.monotonic_ns() - start) / 8000)
        ns_per_round = round(stats.median(samples))
        for name in names:
            graph = graph_for(name, args.root, 36)
            for layout in range(layouts):
                plan = make_plan(graph, 2, args.workers, layout)
                frozen = freeze(plan, ns_per_round, (3400, 5200)[layout % 2])
                for case in CASES:
                    jobs = make_scenario(plan, layout, case)
                    order = sorted(policies, key=lambda q: _hash("order", name, layout, case, q))
                    for policy in order:
                        trace = run(pool, plan, jobs, frozen, policy)
                        row = dict(family=name, layout=layout, case=case, policy=policy, cap=frozen.cap,
                                   horizon_ms=frozen.horizon / 1e6, **vars(trace))
                        rows.append(row)
    result = {"config": {"python": platform.python_version(), "machine": platform.machine(),
                         "workers": args.workers, "layouts": layouts, "split": args.split,
                         "ns_per_round": ns_per_round, "revision": manifest["revision"]},
              "summary": summarize(rows, policies), "rows": rows}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"config": result["config"], "summary": result["summary"]}, indent=2))


if __name__ == "__main__":
    main()
