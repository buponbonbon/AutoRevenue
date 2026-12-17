"""Real local-CPU pilot of first-failure-stop bundles; no workflow code is executed."""

from __future__ import annotations

import argparse
import csv
import itertools
import json
import math
import multiprocessing as mp
import os
import platform
import random
import statistics as stats
import time
from collections import defaultdict
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from research.continuation import POLICIES, form_wave, nominal_heads
from research.placement_bench import CASES, DOMAINS, fixture, shape
from research.continuation_data import load as load_psplib
from research.release_study import dense_slice
from research.replay import MANIFEST, read_graph
from research.worker_bench import Job, _hash, quantile, worker


_STOP = ()
_RECALL = ()
_SLOT = -1
EXTRA = {"tiny": (18, 28, 45), "varied": (24, 52, 100)}


@dataclass(frozen=True)
class Payload:
    work: tuple[tuple[int, int], ...]
    domain: int
    damage: int
    onset: int | float
    delay: int


def setup(stop, affinity=None, recall=(), slot=-1) -> None:
    global _STOP, _RECALL, _SLOT
    _STOP, _RECALL, _SLOT = stop, recall, slot
    if affinity is not None:
        os.sched_setaffinity(0, {affinity})


def consume(payload: Payload):
    """The synthetic worker is the only code that samples exogenous faults."""
    start = time.process_time_ns()
    reports = []
    for i, rounds in payload.work:
        if _STOP[payload.domain].is_set() or (reports and _RECALL and _RECALL[_SLOT].is_set()):
            break
        fail = payload.domain == payload.damage and time.monotonic_ns() >= payload.onset
        _, proof, _ = worker(Job(rounds, payload.delay, fail, i + 1))
        if proof is not None and proof != i + 1:
            raise RuntimeError("Worker could not verify its predecessor artifact")
        reports.append((i, proof, rounds))
        if fail:
            break
    return time.process_time_ns() - start, tuple(reports)


def resized(prepared, layout, ns_per_round, transport, profile):
    ratio = EXTRA[profile][layout % 3]
    rounds = tuple(tuple(max(80, x * ratio // 100) for x in row) for row in prepared.nominal_rounds)
    durations = tuple(tuple(x * ns_per_round + transport for x in row) for row in rounds)
    charges = tuple(tuple((x * 119 + 99) // 100 for x in row) for row in rounds)
    tail = [0] * len(durations)
    for i in reversed(range(len(tail))):
        for p in prepared.depends[i]:
            tail[p] = max(tail[p], min(durations[i]) + tail[i])
    cap = int((3.0, 3.8)[layout % 2] * stats.median(c for row in charges for c in row))
    cap = max(cap, max(max(row) for row in charges))
    data = replace(prepared.data, duration=durations, round_charge=charges, tail=tuple(tail), cap=cap)
    return replace(prepared, data=data, nominal_rounds=rounds)


@dataclass(frozen=True)
class Result:
    wall_ms: float
    total_cpu_ms: float
    worker_cpu_ms: float
    controller_cpu_ms: float
    failed_rounds: int
    peak: int
    packets: int
    steps: int
    completed: int
    recalls: int
    boundary_yields: int


def execute(pools, stops, work, mode, case, layout, transport, *, depth=3, slack_factor=1,
            leaf_batch=True, recalls=()) -> Result:
    data = work.data
    n = len(work.names)
    successors = [[] for _ in range(n)]
    pending = [len(ps) for ps in work.depends]
    for i, ps in enumerate(work.depends):
        for p in ps:
            successors[p].append(i)
    children = tuple(map(tuple, successors))
    score = [p + min(q) for p, q in zip(data.tail, data.duration)]
    ready = {i for i, p in enumerate(pending) if not p}
    for event in (*stops, *recalls):
        event.clear()
    disabled = set()
    observed = set()
    active = set()
    verified = set()
    retry = set()
    busy = {}
    book = [0, 0]
    wasted = [0, 0]
    peak = packets = steps = worker_cpu = recall_count = boundary_yields = 0
    delay = 2_500_000 if case.startswith("initial") else 6_000_000
    damage = int(case[-1]) if case != "healthy" else -1
    start = time.monotonic_ns()
    onset = start + (0 if case.startswith("initial") else (5 + layout % 4) * 1_000_000)
    start_cpu = time.process_time_ns()

    while len(verified) < n:
        for w, (future, bundle, sent_ns) in sorted(busy.copy().items()):
            if not future.done():
                continue
            del busy[w]
            cpu, reports = future.result()
            worker_cpu += cpu
            d = data.domains[w]
            ids = tuple(i for i, _, _ in reports)
            if ids != bundle.tasks[:len(ids)] or any(proof is None for _, proof, _ in reports[:-1]):
                raise RuntimeError("Worker violated the fail-stop prefix contract")
            active.difference_update(bundle.tasks)
            book[d] -= bundle.booked
            changed = set(bundle.tasks)
            if recalls and recalls[w].is_set() and 0 < len(reports) < len(bundle.tasks) and reports[-1][1] is not None:
                boundary_yields += 1
            for i, proof, rounds in reports:
                steps += 1
                if proof is None:
                    wasted[d] += rounds
                    first = d not in disabled
                    disabled.add(d)
                    stops[d].set()
                    retry.add(i)
                    if first and mode == "paced_max" and recalls:
                        now = time.monotonic_ns()
                        other = [
                            (max(0, sum(data.duration[j][v] for j in pkg.tasks) - (now - t)), v)
                            for v, (_, pkg, t) in busy.items()
                            if data.domains[v] != d and len(pkg.tasks) > 1
                        ]
                        if other:
                            _, lane = min(other)
                            recalls[lane].set()
                            recall_count += 1
                elif proof == i + 1 and i not in verified and pending[i] == 0:
                    verified.add(i)
                    retry.discard(i)
                    observed.add(d)
                    for child in children[i]:
                        pending[child] -= 1
                        changed.add(child)
                else:
                    raise RuntimeError("Invalid predecessor proof or duplicate verification")
            ready.update(i for i in changed if pending[i] == 0 and i not in active | verified)

        if len(verified) == n:
            break
        free = tuple(w for w in range(len(pools)) if w not in busy and data.domains[w] not in disabled)
        if ready and free:
            now = time.monotonic_ns()
            queued = tuple(
                (bundle.tasks[-1], w, max(1, sum(data.duration[i][w] for i in bundle.tasks) - (now - t)))
                for w, (_, bundle, t) in sorted(busy.items()) if data.domains[w] not in disabled
            )
            occupancy = tuple(next((q for _, v, q in queued if w == v), 0) for w in range(len(pools)))
            priority = tuple(sorted(ready, key=lambda i: (i not in retry, -score[i], i)))
            heads = nominal_heads(data, priority, free, queued, frozenset(disabled), tuple(book))
            bundles = form_wave(data, heads, priority, work.depends, children,
                                frozenset(verified), frozenset(active), tuple(book), occupancy,
                                frozenset(disabled), transport, mode,
                                depth=depth, slack_factor=slack_factor, leaf_batch=leaf_batch,
                                cold=frozenset({0, 1} - observed))
            for bundle in bundles:
                w = bundle.worker
                d = data.domains[w]
                payload = []
                for i in bundle.tasks:
                    jitter = 82 + _hash("continuation-work", layout, work.names[i], w) % 38
                    rounds = (work.nominal_rounds[i][w] * jitter + 99) // 100
                    payload.append((i, rounds))
                book[d] += bundle.booked
                peak = max(peak, book[d])
                active.update(bundle.tasks)
                ready.difference_update(bundle.tasks)
                packets += 1
                if recalls:
                    recalls[w].clear()
                dispatched = time.monotonic_ns()
                future = pools[w].submit(consume, Payload(tuple(payload), d, damage, onset, delay))
                busy[w] = (future, bundle, dispatched)

        if not busy:
            raise RuntimeError("No admissible package")
        wait([value[0] for value in busy.values()], return_when=FIRST_COMPLETED)

    control_cpu = time.process_time_ns() - start_cpu
    if max(wasted) > data.cap or peak > data.cap:
        raise RuntimeError("Exceeded the failed-work cap")
    return Result((time.monotonic_ns() - start) / 1e6, (worker_cpu + control_cpu) / 1e6,
                  worker_cpu / 1e6, control_cpu / 1e6, sum(wasted), peak, packets, steps, len(verified),
                  recall_count, boundary_yields)


def source_graphs(root, panel, download=False):
    if panel == "evaluation":
        return load_psplib(root, download=download)
    src = json.loads(MANIFEST.read_bytes())
    rows = [(r["family"], "trace", dense_slice(read_graph(root / r["path"], r["sha256"]), limit=40))
            for r in src["instances"] if r["split"] == panel]
    if panel == "development":
        rows.extend((k, "generated", shape(k, 40, 198 + i))
                    for i, k in enumerate(("join", "lane", "mixed", "fork")))
    return rows


def collect(root, panel, profile, depth, slack_factor, leaf_batch, repeats, download=False, *,
            dataset=None, cases=CASES, modes=POLICIES, layout_ids=None):
    context = mp.get_context("spawn")
    stop = tuple(context.Event() for _ in range(2))
    recalls = tuple(context.Event() for _ in DOMAINS)
    cpus = sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else []
    pinned = len(cpus) >= 5
    pools = [ProcessPoolExecutor(1, mp_context=context, initializer=setup,
                                 initargs=(stop, cpus[i + 1] if pinned else None, recalls, i))
             for i in range(len(DOMAINS))]
    rows = []
    try:
        kernel = []
        ipc = []
        for pool in pools:
            pool.submit(consume, Payload(((0, 1500),), 0, -1, math.inf, 0)).result()
            for _ in range(8):
                q = time.monotonic_ns()
                cpu, _ = pool.submit(consume, Payload(((0, 8000),), 0, -1, math.inf, 0)).result()
                kernel.append(cpu / 8000)
                ipc.append(max(1, time.monotonic_ns() - q - cpu))
        if pinned:
            os.sched_setaffinity(0, {cpus[0]})
        mils = round(stats.median(kernel))
        transport = round(stats.median(ipc))
        layouts = (60, 61, 62) if panel == "development" else (75, 76, 77, 78, 79, 80)
        data = source_graphs(root, panel, download) if dataset is None else dataset
        for family, source, graph in data:
            for layout, case, rep in itertools.product(layouts if layout_ids is None else layout_ids, cases, range(repeats)):
                work = resized(fixture(graph, layout, mils), layout, mils, transport, profile)
                for mode in sorted(modes, key=lambda p: _hash("continuation-order", family, layout, case, rep, p)):
                    outcome = execute(pools, stop, work, mode, case, layout, transport, depth=depth,
                                      slack_factor=slack_factor, leaf_batch=leaf_batch, recalls=recalls)
                    rows.append(dict(family=family, source=source, layout=layout, case=case, policy=mode,
                                     tasks=len(graph), cap=work.data.cap, replicate=rep, **asdict(outcome)))
            print(f"{family}: verified on every measured case", flush=True)
    finally:
        for pool in pools:
            pool.shutdown()
    return {"workers": 4, "machine": platform.machine(), "python": platform.python_version(),
            "profile": profile, "depth": depth, "slack_factor": slack_factor,
            "leaf_batch": leaf_batch, "ns_per_round": mils, "ipc_ns": transport,
            "affinity_separated": pinned, "repeats": repeats, "rows": rows}


def summary(rows, draws=1000):
    by_key = defaultdict(dict)
    for r in rows:
        by_key[r["family"], r["layout"], r["case"]].setdefault(r["policy"], []).append(r)
    if any(set(pair) != set(POLICIES) or len(set(map(len, pair.values()))) != 1 for pair in by_key.values()):
        raise ValueError("Incomplete matched comparisons")
    for pair in by_key.values():
        for policy, repetitions in pair.items():
            pair[policy] = dict(repetitions[0], wall_ms=stats.median(v["wall_ms"] for v in repetitions),
                                **{col: sum(v[col] for v in repetitions)
                                   for col in ("packets", "total_cpu_ms", "worker_cpu_ms",
                                               "controller_cpu_ms", "failed_rounds")})
    rng = random.Random(9081)
    output = {}
    for group in ("all", "healthy", "initial", "late", "worst_faults", "trace", "generated", "psplib"):
        chosen = defaultdict(list)
        for (family, layout, case), pair in by_key.items():
            if group == "worst_faults":
                if case not in ("initial0", "late0"):
                    continue
                other = by_key[family, layout, case[:-1] + "1"]
                pair = {k: dict(pair[k], wall_ms=max(pair[k]["wall_ms"], other[k]["wall_ms"]),
                                **{col: pair[k][col] + other[k][col]
                                   for col in ("packets", "total_cpu_ms", "worker_cpu_ms",
                                               "controller_cpu_ms", "failed_rounds")}) for k in POLICIES}
            elif not (group in ("all", pair["single"]["source"]) or case.startswith(group)):
                continue
            chosen[family, layout].append(pair)
        if not chosen:
            continue
        families = defaultdict(list)
        for (family, layout), block in chosen.items():
            families[family].append(block)
        clusters = list(families.values())
        all_pairs = [p for block in chosen.values() for p in block]
        sampled = [[p for family in rng.choices(clusters, k=len(clusters))
                    for layout in rng.choices(family, k=len(family)) for p in layout]
                   for _ in range(draws)]
        cohort = {}
        for k in POLICIES:
            p95 = quantile([p[k]["wall_ms"] for p in all_pairs], .95)
            cohort[k] = dict(n=len(all_pairs), p95_ms=p95)
            for col in ("packets", "total_cpu_ms", "worker_cpu_ms", "controller_cpu_ms", "failed_rounds"):
                cohort[k][col] = sum(p[k][col] for p in all_pairs)
            if k == "paced_max":
                continue
            latency = [quantile([p["paced_max"]["wall_ms"] for p in s], .95)
                       / quantile([p[k]["wall_ms"] for p in s], .95) - 1 for s in sampled]
            cost = [sum(p["paced_max"]["total_cpu_ms"] for p in s)
                    / sum(p[k]["total_cpu_ms"] for p in s) - 1 for s in sampled]
            cohort[k]["paced_max_ci"] = {"p95": [quantile(latency, .025), quantile(latency, .975)],
                                         "cpu": [quantile(cost, .025), quantile(cost, .975)]}
        output[group] = cohort
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--panel", choices=("development", "evaluation"), default="development")
    parser.add_argument("--profile", choices=EXTRA, default="varied")
    parser.add_argument("--depth", type=int, default=3)
    parser.add_argument("--slack-factor", type=int, default=1)
    parser.add_argument("--no-leaf-batch", action="store_true")
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--repeats", type=int, default=2)
    options = parser.parse_args()
    if not 1 <= options.depth <= 6 or not 0 <= options.slack_factor <= 4 or not 1 <= options.repeats <= 5:
        parser.error("Bounded local experiments require depth 1–6 and slack factor 0–4")
    r = collect(options.root, options.panel, options.profile, options.depth,
                options.slack_factor, not options.no_leaf_batch, options.repeats, options.download)
    r["summary"] = summary(r["rows"])
    options.output.parent.mkdir(parents=True, exist_ok=True)
    options.output.write_text(json.dumps(r, indent=2, sort_keys=True) + "\n")
    with options.output.with_suffix(".csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(r["rows"][0]), lineterminator="\n")
        w.writeheader()
        w.writerows(r["rows"])


if __name__ == "__main__":
    main()
