"""Matched virtual audit; wall-clock evidence lives in release_study.py."""

from __future__ import annotations

import heapq
from collections import defaultdict
from dataclasses import dataclass

from research.envelope import Plan
from research.release_gate import PivotalExposure
from research.worker_bench import Job


@dataclass(frozen=True)
class Audit:
    span_ns: int
    pivotal: int
    events: tuple[tuple[int, int, int, str], ...]


def virtual(
    plan: Plan, jobs: tuple[tuple[Job, Job], ...], capacity: int, mode: str,
) -> Audit:
    """Run one fixed-order virtual coupled world, revealing outcomes at return."""
    ledgers = defaultdict(lambda: PivotalExposure(capacity, mode))
    top = [len(deps) for deps in plan.predecessors]
    ready = {i for i, count in enumerate(top) if not count}
    seen = set()
    events = []
    running = []
    now = possible = 0
    fail_work = defaultdict(int)

    while ready or running:
        while running and running[0][0] == now:
            _, i, route, seq, fail = heapq.heappop(running)
            d = plan.tasks[i].routes[0].capability
            if route == 0:
                ledgers[d].observe(seq, not fail)
            events.append((now, i, route, "failed" if fail else "verified"))
            if fail:
                fail_work[d] += jobs[i][0].rounds
                ready.add(i)
            else:
                seen.add(i)
                for nxt in plan.successors[i]:
                    top[nxt] -= 1
                    if top[nxt] == 0:
                        ready.add(nxt)

        for i in sorted(ready):
            t = plan.tasks[i]
            d = t.routes[0].capability
            ledger = ledgers[d]
            charge = (3 * t.routes[0].cost.effort + 1) // 2
            route = int(ledger.first_failed is not None)
            if not route and not ledger.may_admit(charge):
                if ledger.pending:
                    if mode == "rolling" and ledger.pivotal(charge):
                        possible += 1
                    continue
                # This job cannot fit, even with all risk credit.
                route = 1
            seq = ledger.admit(charge) if not route else 0
            job = jobs[i][route]
            fail = job.fail or (job.onset_offset_ns is not None and now >= job.onset_offset_ns)
            report = job.signal_ns if fail else job.success_delay_ns
            finish = now + 3800 * job.rounds + report + 100_000
            ready.remove(i)
            events.append((now, i, route, "submit"))
            heapq.heappush(running, (finish, i, route, seq, fail))

        if running:
            now = running[0][0]
        elif ready:
            raise RuntimeError("Virtual audit stalled")
    if len(seen) != len(plan.tasks) or any(n > capacity for n in fail_work.values()):
        raise ArithmeticError("Virtual result violates coverage or exposure")
    return Audit(now, possible, tuple(events))
