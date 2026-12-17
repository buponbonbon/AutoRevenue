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
    pivot_floor_ns: int


def recovery_floor(plan: Plan, jobs, now: int, completed, running) -> int:
    """Optimistic perfect-resource suffix sharing the already-admitted prefix.

    Non-preemptible replies already in flight cannot arrive earlier. Unstarted
    vertices may optimistically choose the quicker route and omit a delay or
    failed attempt. Physical slot/precedence order still applies.
    """
    in_flight = {
        i: end + (3800 * jobs[i][1].rounds + 100_000 if fail else 0)
        for end, i, _, _, fail in running
    }
    end = []
    for i, pred in enumerate(plan.predecessors):
        if i in completed:
            end.append(completed[i])
        elif i in in_flight:
            end.append(in_flight[i])
        else:
            floor = 3800 * min(j.rounds for j in jobs[i]) + 100_000
            end.append(max(now, max((end[p] for p in pred), default=0)) + floor)
    return max(end)


def virtual(
    plan: Plan, jobs: tuple[tuple[Job, Job], ...], capacity: int, mode: str,
) -> Audit:
    """Run one fixed-order virtual coupled world, revealing outcomes at return."""
    ledgers = defaultdict(lambda: PivotalExposure(capacity, mode))
    top = [len(deps) for deps in plan.predecessors]
    ready = {i for i, count in enumerate(top) if not count}
    seen = {}
    events = []
    running = []
    now = possible = pivot_floor = 0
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
                seen[i] = now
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
                        if not possible:
                            pivot_floor = recovery_floor(plan, jobs, now, seen, running)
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
    return Audit(now, possible, tuple(events), pivot_floor)
