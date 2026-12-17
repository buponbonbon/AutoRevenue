"""Compute the optimistic tail ceiling without performing any more real launches."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from research.release_sim import virtual
from research.release_study import DATA, dense_slice
from research.replay import read_graph
from research.worker_bench import make_plan, make_scenario, quantile


def analyze(root, recorded):
    measurement = json.loads(recorded.read_bytes())
    source = json.loads(DATA.read_bytes())
    if measurement["config"]["revision"] != source["revision"]:
        raise ValueError("Revision mismatch with the recorded audit")
    workers = measurement["config"]["workers"]
    by_name = {
        d["family"]: dense_slice(read_graph(root / d["path"], d["sha256"]))
        for d in source["instances"]
    }
    rows = []
    for row in measurement["audit"]:
        graph = by_name[row["family"]]
        plan = make_plan(graph, 2, workers, row["layout"])
        jobs = make_scenario(plan, row["layout"], row["case"])
        audit = virtual(plan, jobs, row["cap"], "rolling")
        if (audit.span_ns, audit.pivotal) != (row["rolling_ns"], row["pivotal"]):
            raise ArithmeticError("Reference changed since measurement")
        floor_ns = audit.pivot_floor_ns if audit.pivotal else audit.span_ns
        if floor_ns > min(audit.span_ns, row["lazy_ns"]):
            raise ArithmeticError("Candidate ran below the asserted floor")
        rows.append(dict(**row, candidate_lower_ns=floor_ns))
    results = {}
    for case, base in measurement["virtual"].items():
        values = [r["candidate_lower_ns"] for r in rows if case in ("all", r["case"])]
        floor = quantile(values, .95)
        if floor < base["candidate_p95_lower_ns"]:
            raise ArithmeticError("First-pivot floor weakened the unconstrained box")
        results[case] = {
            "sample": len(values), "p95_no_change_ns": base["rolling_p95_ns"],
            "p95_zero_pivotal_ns": base["candidate_p95_lower_ns"],
            "p95_candidate_lower_ns": floor,
            "maximum_p95_gain": 1 - floor / base["rolling_p95_ns"],
        }
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("recorded", type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(args.root, args.recorded), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
