"""Reproducible real CPU comparison of matched worker-assignment policies."""

from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import math
import multiprocessing as mp
import platform
import random
import statistics as stats
import time
from collections import defaultdict
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from dataclasses import asdict, dataclass
from graphlib import TopologicalSorter
from pathlib import Path
from urllib.request import urlopen

from research.placement import Placement, choose
from research.release_gate import PivotalExposure
from research.release_study import dense_slice
from research.replay import MANIFEST, read_graph
from research.worker_bench import Job, _hash, quantile, worker


POLICIES = ("nominal", "spread", "mean", "robust")
CASES = ("healthy", "initial0", "initial1", "late0", "late1")
DOMAINS = (0, 0, 1, 1)
HERE = Path(__file__).with_name("placement_manifest.json")


@dataclass(frozen=True)
class Fixture:
    depends: tuple[tuple[int, ...], ...]
    data: Placement
    nominal_rounds: tuple[tuple[int, ...], ...]
    names: tuple[str, ...]


def fixture(graph, layout: int, ns_per_round: int) -> Fixture:
    lookup = {n: (q, set(ps)) for n, q, ps in graph}
    order = tuple(TopologicalSorter({n: ps for n, (_, ps) in lookup.items()}).static_order())
    indices = {n: i for i, n in enumerate(order)}
    median = stats.median(q for _, q, _ in graph)
    demand = []
    for name in order:
        r = min(2700, max(220, round(1000 * (lookup[name][0] / median) ** 0.36)))
        native = _hash("native", layout, name) % 2
        affinity = (28, 62, 38)[layout % 3]
        domain_skew = 18 if layout % 3 == 2 else 0
        demand.append(tuple(max(120, r * (speed + (0 if d == native else affinity)
                                          + domain_skew * d) // 100)
                            for d, speed in zip(DOMAINS, (80, 100, 84, 108))))
    times = tuple(tuple(q * ns_per_round + 220_000 for q in row) for row in demand)
    charge = tuple(tuple((q * 119 + 99) // 100 for q in row) for row in demand)
    parents = tuple(tuple(sorted(indices[p] for p in lookup[n][1])) for n in order)
    tail = [0] * len(order)
    for child in reversed(range(len(order))):
        for p in parents[child]:
            tail[p] = max(tail[p], min(times[child]) + tail[child])
    cap = (7400, 9600)[layout % 2]
    data = Placement(times, tuple(tail), charge, DOMAINS, cap, 8_000_000)
    return Fixture(parents, data, tuple(demand), order)


@dataclass(frozen=True)
class Result:
    wall_ms: float
    total_cpu_ms: float
    worker_cpu_ms: float
    controller_cpu_ms: float
    failed_cpu_ms: float
    failed_rounds: int
    failed_attempts: int
    completed: int
    max_domain_charge: int
    placement_calls: int


def execute(pools, prepared: Fixture, case: str, layout: int, policy: str) -> Result:
    n = len(prepared.names)
    data = prepared.data
    score = [t + min(row) for t, row in zip(data.tail, data.duration)]
    children = [[] for _ in range(n)]
    pending = [len(p) for p in prepared.depends]
    for i, parents in enumerate(prepared.depends):
        for p in parents:
            children[p].append(i)
    ready = {i for i, p in enumerate(pending) if not p}
    ledgers = [PivotalExposure(data.cap, "rolling") for _ in range(2)]
    busy = {}
    verified = set()
    failed_domain = set()
    lost = [0, 0]
    regime = case[:-1] if case != "healthy" else case
    failure_delay = {"healthy": 0, "initial": 9_500_000, "late": 17_000_000}[regime]
    onset = {"healthy": math.inf, "initial": 0, "late": (10 + layout % 4) * 1_000_000}[regime]
    damaged = int(case[-1]) if regime != "healthy" else 0
    peak = failure_count = failed_cpu = child_cpu = placement_calls = 0
    start = time.monotonic_ns()
    control = time.process_time_ns()

    while len(verified) != n:
        for w, (future, i, seq, started, actual_rounds) in sorted(busy.copy().items()):
            if not future.done():
                continue
            del busy[w]
            cpu, marker, _ = future.result()
            child_cpu += cpu
            if marker is not None and marker != i + 1:
                raise RuntimeError("Invalid task evidence")
            d = data.domains[w]
            ledgers[d].observe(seq, marker is not None)
            if marker is None:
                failed_domain.add(d)
                ready.add(i)
                lost[d] += actual_rounds
                failed_cpu += cpu
                failure_count += 1
            else:
                verified.add(i)
                for c in children[i]:
                    pending[c] -= 1
                    if not pending[c]:
                        ready.add(c)
        if len(verified) == n:
            break
        ready_order = tuple(sorted(ready, key=lambda i: (-score[i], i)))
        free = tuple(w for w in range(len(pools)) if w not in busy and data.domains[w] not in failed_domain)
        if ready_order and free:
            placement_calls += 1
            now = time.monotonic_ns()
            running = tuple((i, w, max(1, data.duration[i][w] - (now - started)))
                            for w, (_, i, _, started, _) in sorted(busy.items())
                            if data.domains[w] not in failed_domain)
            booked = tuple(d.used for d in ledgers)
            action = choose(data, ready_order, free, running, frozenset(failed_domain), booked, policy)
            for i, w in action.placement:
                d = data.domains[w]
                seq = ledgers[d].admit(data.round_charge[i][w])
                peak = max(peak, ledgers[d].used)
                ready.remove(i)
                # The workload sampler, not the placement rule, may look
                # at the actual onset. Classification occurs at admission.
                sampled = time.monotonic_ns()
                fail = d == damaged and sampled - start >= onset
                jitter = 82 + _hash("v4-clock", layout, prepared.names[i], w) % 38
                rounds = (prepared.nominal_rounds[i][w] * jitter + 99) // 100
                future = pools[w].submit(worker, Job(rounds, failure_delay, fail, i + 1))
                busy[w] = (future, i, seq, sampled, rounds)
        if not busy:
            raise RuntimeError("No admissible worker")
        wait([x[0] for x in busy.values()], return_when=FIRST_COMPLETED)
    elapsed = time.monotonic_ns() - start
    control_cpu = time.process_time_ns() - control
    if peak > data.cap or max(lost) > data.cap:
        raise RuntimeError("Work exceeded domain exposure cap")
    return Result(elapsed / 1e6, (child_cpu + control_cpu) / 1e6,
                  child_cpu / 1e6, control_cpu / 1e6, failed_cpu / 1e6,
                  sum(lost), failure_count, len(verified), peak, placement_calls)


def shape(name, n, seed):
    """Programmatically generated holdouts, not WfInstances executions."""
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        if name == "lane":
            ps = (i - 4,) if i >= 4 else ()
        elif name == "join":
            ps = tuple(range(i - 4, i)) if i % 5 == 4 else ((i - i % 5 - 1,) if i >= 5 else ())
        elif name == "layers":
            a = (i // 6 - 1) * 6
            ps = tuple(sorted(rng.sample(range(a, a + 6), 2))) if a >= 0 else ()
        elif name == "mixed":
            ps = tuple(sorted(rng.sample(range(i), min(i, rng.randrange(3)))))
        elif name == "fork":
            ps = ((i - 1,) if i % 6 == 1 else ((i - i % 6 + 1,) if i % 6 else (i - 1,))) if i else ()
            ps = tuple(j for j in ps if j < i)
        else:
            raise ValueError("Unknown generated DAG")
        rows.append((str(i), rng.randrange(1, 2000), tuple(str(p) for p in ps)))
    return tuple(rows)


def acquire(root: Path, revision: str, item: dict) -> None:
    path = root / item["path"]
    if path.exists():
        return
    url = f"https://raw.githubusercontent.com/wfcommons/WfInstances/{revision}/{item['path']}"
    with urlopen(url, timeout=40) as reply:
        payload = reply.read(2_000_000)
    if hashlib.sha256(payload).hexdigest() != item["sha256"]:
        raise ValueError("Input SHA-256 mismatch")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)


def summarize(rows, draws=1500, pair_domains=True):
    paired = defaultdict(dict)
    for row in rows:
        paired[row["family"], row["layout"], row["case"]][row["policy"]] = row
    if any(set(row) != set(POLICIES) for row in paired.values()):
        raise ValueError("Unpaired worker observations")
    rng = random.Random(9027)
    report = {}
    for group in ("all", "trace", "generated", *(CASES if pair_domains else ("initial", "late"))):
        chosen = {}
        for (family, layout, case), row in paired.items():
            if group in ("all", row["nominal"]["source"], case):
                chosen[family, layout, case] = row
        if not chosen:
            continue
        blocks = defaultdict(lambda: defaultdict(list))
        for (family, layout, _), row in chosen.items():
            blocks[family][layout].append(row)
        block_lists = [list(group.values()) for group in blocks.values()]
        samples = [[record for family in rng.choices(block_lists, k=len(block_lists))
                    for block in rng.choices(family, k=len(family)) for record in block]
                   for _ in range(draws)]
        entries = list(chosen.values())
        results = {}
        for policy in POLICIES:
            results[policy] = {
                "n": len(entries),
                "p95_ms": quantile([a[policy]["wall_ms"] for a in entries], .95),
                "cpu_s": sum(a[policy]["total_cpu_ms"] for a in entries) / 1e3,
                "failed_cpu_s": sum(a[policy]["failed_cpu_ms"] for a in entries) / 1e3,
                "worker_cpu_s": sum(a[policy]["worker_cpu_ms"] for a in entries) / 1e3,
                "controller_cpu_s": sum(a[policy]["controller_cpu_ms"] for a in entries) / 1e3,
                "failed_attempts": sum(a[policy]["failed_attempts"] for a in entries),
            }
            if policy == "robust":
                continue
            tail, cpu = [], []
            for subset in samples:
                tail.append(quantile([a["robust"]["wall_ms"] for a in subset], .95)
                            / quantile([a[policy]["wall_ms"] for a in subset], .95) - 1)
                cpu.append(sum(a["robust"]["total_cpu_ms"] for a in subset)
                           / sum(a[policy]["total_cpu_ms"] for a in subset) - 1)
            results[policy]["robust_relative_bootstrap"] = {
                "p95": [quantile(tail, .025), quantile(tail, .975)],
                "cpu": [quantile(cpu, .025), quantile(cpu, .975)],
            }
        report[group] = results
    if not pair_domains:
        return report
    # Externalized worst-of-both-domain outcome for a matched case pair.
    # Note CPU is taken from the full observed pair, not constructed at t=0.
    worst = []
    for family, layout in sorted({(a, b) for a, b, c in paired}):
        for regime in ("initial", "late"):
            d0, d1 = [paired[family, layout, regime + str(d)] for d in range(2)]
            for policy in POLICIES:
                a, b = d0[policy], d1[policy]
                combined = {**a, "case": regime, "wall_ms": max(a["wall_ms"], b["wall_ms"])}
                for field in ("total_cpu_ms", "failed_cpu_ms", "worker_cpu_ms",
                              "controller_cpu_ms", "failed_attempts"):
                    combined[field] = a[field] + b[field]
                worst.append(combined)
    return report, worst


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--split", choices=("development", "evaluation"), default="development")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    source = json.loads((MANIFEST if args.split == "development" else HERE).read_bytes())
    data = []
    for item in source["instances"]:
        if item["split"] != args.split:
            continue
        if args.download:
            acquire(args.root, source["revision"], item)
        graph = dense_slice(read_graph(args.root / item["path"], item["sha256"]), limit=36)
        data.append((item["family"], "trace", graph))
    if args.split == "evaluation":
        data.extend((name, "generated", shape(name, 36, 615 + i))
                    for i, name in enumerate(("lane", "join", "layers", "mixed", "fork")))
    layouts = range(40, 42 if args.split == "development" else 46)
    pools = [ProcessPoolExecutor(1, mp_context=mp.get_context("spawn")) for _ in DOMAINS]
    rows = []
    try:
        calibration = []
        for pool in pools:
            pool.submit(worker, Job(5000, 0, False, 1)).result()
            for _ in range(5):
                t = time.monotonic_ns()
                cpu, _, _ = pool.submit(worker, Job(8000, 0, False, 1)).result()
                calibration.append(max(time.monotonic_ns() - t, cpu) / 8000)
        ns_per_round = round(stats.median(calibration))
        for family, kind, graph in data:
            for layout, case in itertools.product(layouts, CASES):
                prepared = fixture(graph, layout, ns_per_round)
                order = sorted(POLICIES, key=lambda p: _hash("v4-order", family, layout, case, p))
                for p in order:
                    r = execute(pools, prepared, case, layout, p)
                    rows.append(dict(family=family, layout=layout, case=case, source=kind,
                                     nodes=len(graph), edges=sum(len(x[2]) for x in graph), policy=p,
                                     cap=prepared.data.cap, **asdict(r)))
            print(f"Measured {family}, {len(graph)} nodes", flush=True)
    finally:
        for pool in pools:
            pool.shutdown()
    summary, worst = summarize(rows)
    output = {"python": platform.python_version(), "machine": platform.machine(),
              "revision": source["revision"], "split": args.split, "workers": len(pools),
              "ns_per_round": ns_per_round, "summary": summary,
              "worst_domain": summarize(worst, pair_domains=False), "rows": rows}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    with args.output.with_suffix(".csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
