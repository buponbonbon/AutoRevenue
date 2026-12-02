"""Reproduce the paired development pilot and emit a JSON report with event traces."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict

from research.scheduler import Policy, Resources, Route, Task, World, run


POLICIES = {
    "local_greedy": Policy(),
    "shared_only": Policy(share_blockers=True),
    "unlock_only": Policy(value_unlocks=True),
    "shared_and_unlock": Policy(share_blockers=True, value_unlocks=True),
}


def paired_cases():
    """Small, intentionally designed stress cases for component validation."""
    local = Route("local", "cpu", Resources(3, 0, 0))
    gateway = Route("gateway", "gateway", Resources(1, 0, 0))
    quick = Route("quick", "cpu", Resources(1, 0, 0))
    paid = Route("paid", "vendor", Resources(1, 1, 0))
    review = Route("review", "approved-review", Resources(1, 0, 1))
    shared_tasks = (
        Task("extract-a", 5, (gateway, local)),
        Task("extract-b", 4, (gateway, local)),
        Task("extract-c", 3, (gateway, local)),
    )
    chain_tasks = (
        Task("prepare", 0, (quick,)),
        Task("report", 8, (quick,), ("prepare",)),
        Task("optional", 2, (quick,)),
    )
    mixed_tasks = (
        Task("extract-a", 5, (gateway, local)),
        Task("extract-b", 4, (gateway, local)),
        Task("report", 8, (quick,), ("extract-b",)),
        Task("approved-review", 7, (review,)),
        Task("paid-export", 9, (paid,)),
    )
    yield "shared-outage", shared_tasks, Resources(7, 0, 0), {"gateway"}, set()
    yield "shared-available", shared_tasks, Resources(7, 0, 0), set(), set()
    yield "dependency-chain", chain_tasks, Resources(2, 0, 0), set(), set()
    yield "invalid-evidence", chain_tasks, Resources(2, 0, 0), set(), {("prepare", "quick")}
    tradeoff_tasks = (
        Task("prepare", 0, (quick,)),
        Task("report-a", 3, (quick,), ("prepare",)),
        Task("report-b", 3, (quick,), ("prepare",)),
        Task("standalone-a", 2, (quick,)),
        Task("standalone-b", 2, (quick,)),
    )
    yield "unlock-overestimate", tradeoff_tasks, Resources(2, 0, 0), set(), set()
    yield "mixed-tight", mixed_tasks, Resources(5, 0, 1), {"gateway"}, set()
    yield "mixed-roomy", mixed_tasks, Resources(8, 0, 1), {"gateway"}, set()


def report() -> dict:
    cases = []
    for name, tasks, budget, blockers, invalid in paired_cases():
        expected = {task.id: f"synthetic-output/{task.id}" for task in tasks}
        world = World(frozenset(blockers), expected, frozenset(invalid))
        results = {}
        for label, policy in POLICIES.items():
            result = run(tasks, budget, world, policy)
            results[label] = {
                **asdict(result),
                "used": budget.after(result.remaining)._asdict(),
                "blocker_attempts": sum(event.outcome == "capability_blocked" for event in result.events),
            }
        cases.append({
            "case": name,
            "budget": budget._asdict(),
            "injected_blockers": sorted(blockers),
            "injected_invalid_artifacts": sorted(invalid),
            "policies": results,
        })
    return {"suite": "development-stress-v1", "cases": cases}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", action="store_true", help="Print values in a compact table")
    args = parser.parse_args()
    results = report()
    if args.summary:
        print("case\t" + "\t".join(POLICIES))
        for case in results["cases"]:
            values = (str(result["verified_value"]) for result in case["policies"].values())
            print(case["case"] + "\t" + "\t".join(values))
    else:
        print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
