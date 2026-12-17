"""Diagnostic compiler timings, not a cluster throughput benchmark."""

from __future__ import annotations

import platform
from random import Random
from statistics import median
from time import perf_counter

from research.envelope import compile_envelope, list_plan
from research.replay import workload


def main() -> None:
    print(f"Python {platform.python_version()}, {platform.machine()}, 32 logical slots")
    print("tasks,domains,edges,compile_median_ms")
    rng = Random(2873)
    for n in (512, 2048, 8192, 32768):
        graph = []
        for i in range(n):
            # One depth step per 64-node layer, two incoming edges per non-root.
            start = (i // 64 - 1) * 64
            pred = () if start < 0 else tuple(map(str, rng.sample(range(start, start + 64), 2)))
            graph.append((str(i), rng.randint(1, 100), pred))
        for k in (4, 16):
            plan = list_plan(workload(graph, k, 0), 32)
            compile_envelope(plan)
            ms = []
            for _ in range(5):
                then = perf_counter()
                compile_envelope(plan)
                ms.append(1000 * (perf_counter() - then))
            print(f"{n},{k},{sum(map(len, plan.predecessors))},{median(ms):.3f}", flush=True)


if __name__ == "__main__":
    main()
