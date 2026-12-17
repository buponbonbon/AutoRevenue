"""Prospective CPU-worker and paired virtual audit study (see RELEASE_PROTOCOL.md)."""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import multiprocessing as mp
import statistics
import time
from concurrent.futures import ProcessPoolExecutor
from graphlib import TopologicalSorter
from pathlib import Path
from urllib.request import urlopen

from research.release_gate import tail_box
from research.release_sim import virtual
from research.replay import MANIFEST, read_graph
from research.worker_bench import CASES, _hash, freeze, Job, make_plan, make_scenario, run, summarize, worker


POLICIES = ("fast_window", "fast_credit", "lazy_credit", "watermark")
DATA = Path(__file__).with_name("release_manifest.json")


def dense_slice(graph, limit=40):
    """Choose ancestry-closed tasks by depth, before observing any outcomes."""
    parents = {name: set(ps) for name, _, ps in graph}
    ancestor = {}
    depth = {}
    for i in TopologicalSorter(parents).static_order():
        ancestor[i] = {i}.union(*(ancestor[p] for p in parents[i]))
        depth[i] = 1 + max((depth[p] for p in parents[i]), default=0)
    keep = set()
    for i in sorted(parents, key=lambda x: (-depth[x], -len(ancestor[x]), x)):
        if len(keep | ancestor[i]) <= limit:
            keep.update(ancestor[i])
    return tuple(row for row in graph if row[0] in keep)


def acquire(root, source, item):
    path = root / item["path"]
    if path.exists():
        return
    url = f"https://raw.githubusercontent.com/wfcommons/WfInstances/{source['revision']}/{item['path']}"
    with urlopen(url, timeout=40) as reply:
        payload = reply.read(2_000_000)
    if hashlib.sha256(payload).hexdigest() != item["sha256"]:
        raise ValueError(f"Trace SHA-256 mismatch: {item['path']}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)


def collect(root, workers, split):
    source = json.loads((DATA if split == "evaluation" else MANIFEST).read_bytes())
    items = [r for r in source["instances"] if r["split"] == split]
    audit = []
    measured = []
    with ProcessPoolExecutor(workers, mp_context=mp.get_context("spawn")) as pool:
        futures = [pool.submit(worker, Job(4000, 0, False, 1, success_delay_ns=5_000_000))
                   for _ in range(2 * workers)]
        for f in futures:
            f.result()
        calibration = []
        for _ in range(7):
            then = time.monotonic_ns()
            reply = pool.submit(worker, Job(8000, 0, False, 1)).result()
            calibration.append(max(reply[0], time.monotonic_ns() - then) / 8000)
        cost = round(statistics.median(calibration))
        for item in items:
            graph = dense_slice(read_graph(root / item["path"], item["sha256"]))
            name = item["family"]
            for layout, case in itertools.product(range(20, 24), CASES):
                plan = make_plan(graph, 2, workers, layout)
                frozen = freeze(plan, cost, (3400, 5200)[layout % 2])
                jobs = make_scenario(plan, layout, case)
                ref, eager, lazy = (virtual(plan, jobs, frozen.cap, m)
                                    for m in ("rolling", "eager", "lazy"))
                if lazy != eager or bool(ref.pivotal) != (ref.events != lazy.events):
                    raise ArithmeticError("Pivotal witness or lazy-policy equivalence failed")
                audit.append(dict(family=name, layout=layout, case=case, nodes=len(graph),
                                  edges=sum(len(ps) for _, _, ps in graph), cap=frozen.cap,
                                  pivotal=ref.pivotal, rolling_ns=ref.span_ns, lazy_ns=lazy.span_ns))
                for policy in sorted(POLICIES, key=lambda q: _hash("v3", name, layout, case, q)):
                    result = run(pool, plan, jobs, frozen, policy)
                    measured.append(dict(family=name, layout=layout, case=case,
                                         cap=frozen.cap, policy=policy, **vars(result)))
            print(f"Measured {name}, {len(graph)} tasks per graph", flush=True)
    bounds = {}
    for case in ("all", *CASES):
        panel = [r for r in audit if case in ("all", r["case"])]
        unaffected = tuple(r["rolling_ns"] for r in panel if not r["pivotal"])
        count = len(panel) - len(unaffected)
        lo, hi = tail_box(unaffected, count)
        bounds[case] = dict(
            n=len(panel), pivotal_traces=count, candidate_p95_lower_ns=lo,
            candidate_p95_upper_ns=None if math.isinf(hi) else hi,
            altered_schedules=sum(r["rolling_ns"] != r["lazy_ns"] for r in panel),
            speedups=sum(r["rolling_ns"] > r["lazy_ns"] for r in panel),
            slowdowns=sum(r["rolling_ns"] < r["lazy_ns"] for r in panel),
            rolling_p95_ns=sorted(r["rolling_ns"] for r in panel)[math.ceil(.95 * len(panel)) - 1],
            credit_p95_ns=sorted(r["lazy_ns"] for r in panel)[math.ceil(.95 * len(panel)) - 1],
        )
    return {"config": {"workers": workers, "ns_per_round": cost, "revision": source["revision"],
                       "split": split, "layouts": [20, 21, 22, 23]},
            "timing": summarize(measured, POLICIES, focal="lazy_credit"),
            "virtual": bounds, "audit": audit, "rows": measured}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--split", choices=("development", "evaluation"), default="development")
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.workers < 2:
        parser.error("Select at least two workers")
    if args.download:
        source = json.loads((DATA if args.split == "evaluation" else MANIFEST).read_bytes())
        for item in source["instances"]:
            if item["split"] == args.split:
                acquire(args.root, source, item)
    results = collect(args.root, args.workers, args.split)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
