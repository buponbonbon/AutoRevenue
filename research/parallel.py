"""Offline, event-driven execution for observation-gated parallel plans."""

from __future__ import annotations

import heapq
from collections import defaultdict
from dataclasses import dataclass

from research.envelope import Plan
from research.scheduler import Outcome, Resources, World


@dataclass(frozen=True)
class Attempt:
    index: int
    route: int  # 0 primary, 1 fallback
    start: int
    end: int
    outcome: Outcome


@dataclass(frozen=True)
class Replay:
    verified: frozenset[str]
    verified_value: int
    used: Resources
    failed_effort: int
    makespan: int
    attempts: tuple[Attempt, ...]


def execute(
    plan: Plan, world: World, gates: frozenset[int] = frozenset(), *,
    budget: Resources | None = None, deadline: int | None = None,
    local: bool = False, single_flight: bool = False,
    elapsed: dict[tuple[int, int], int] | None = None,
) -> Replay:
    """Replay without consulting future outcomes.

    A delayed launch waits for its nominal report time or the first outage.
    Single-flight waits for the actual witness instead, even past that time.
    Unaffordable/late work is skipped; it releases the slot, not its DAG children.
    Optional elapsed times perturb realized latency, NOT booked resource charges.
    """
    tasks = plan.tasks
    if world.expected_artifacts.keys() != {task.id for task in tasks}:
        raise ValueError("Evidence fixture does not match plan")
    if (budget is not None and min(budget) < 0) or (deadline is not None and deadline < 0):
        raise ValueError("Negative limit")
    if elapsed and deadline is not None:
        raise ValueError("A hard completion deadline requires exact booked times")
    if (local and single_flight) or (gates and (local or single_flight)):
        raise ValueError("Choose one admission policy")
    if any(i < 0 or i >= len(tasks) for i in gates):
        raise ValueError("Unknown gate")
    elapsed = elapsed or {}
    if any(type(t) is not int or t <= 0 for t in elapsed.values()):
        raise ValueError("Realized times must be positive integer ticks")

    pending = [len(x) for x in plan.predecessors]
    ready = [(i, 0) for i, count in enumerate(pending) if not count]
    running = []
    timers = []
    followers = defaultdict(list)
    observed = set()
    blocked = set()
    verified = set()
    attempts = []
    used = Resources(0, 0, 0)
    value = failed = terminal = now = 0

    def release(key: str) -> None:
        observed.add(key)
        for j in followers.pop(key, ()):
            heapq.heappush(ready, (j, 0))

    def finish(i: int) -> None:
        nonlocal terminal
        terminal += 1
        cap = tasks[i].routes[0].capability
        if single_flight and plan.first[cap] == i:
            release(cap)  # also retire a skipped witness
        for child in plan.successors[i]:
            pending[child] -= 1
            if not pending[child]:
                heapq.heappush(ready, (child, 0))

    while ready or running or timers:
        # Publish every completion before admitting any task at the same tick.
        while running and running[0][0] == now:
            _, i, r, start = heapq.heappop(running)
            task = tasks[i]
            route = task.routes[r]
            hit, artifact = world.execute(task, route)
            if single_flight and not r:
                release(route.capability)
            outcome: Outcome
            if hit:
                outcome = "capability_blocked"
                if not local:
                    blocked.add(route.capability)
            elif world.verifies(task, artifact):
                outcome = "verified"
                verified.add(task.id)
                value += task.value
            else:
                outcome = "invalid_evidence"
            attempts.append(Attempt(i, r, start, now, outcome))
            if outcome != "verified":
                failed += route.cost.effort
            if not r and outcome != "verified":
                heapq.heappush(ready, (i, 1))
            else:
                finish(i)
        while timers and (blocked or timers[0][0] <= now):
            _, i = heapq.heappop(timers)
            heapq.heappush(ready, (i, 0))

        while ready:
            i, r = heapq.heappop(ready)
            task = tasks[i]
            cap = task.routes[0].capability
            if not all(p in verified for p in task.parents):
                finish(i)
                continue
            if not r and cap in blocked:
                r = 1
            if not r and i in gates and not blocked and now < plan.report[i]:
                heapq.heappush(timers, (plan.report[i], i))
                continue
            if not r and single_flight and cap not in observed and plan.first[cap] != i:
                followers[cap].append(i)
                continue
            cost = task.routes[r].cost
            total = Resources(used.effort + cost.effort, used.spend + cost.spend, used.human + cost.human)
            if (budget is not None and not total.fits(budget)) or (
                deadline is not None and now + cost.effort > deadline
            ):
                if r == 0:
                    heapq.heappush(ready, (i, 1))
                else:
                    finish(i)
                continue
            used = total  # reserve the full vector before concurrent dispatch
            end = now + elapsed.get((i, r), cost.effort)
            heapq.heappush(running, (end, i, r, now))

        if running and timers:
            now = min(running[0][0], timers[0][0])
        elif running:
            now = running[0][0]
        elif timers:
            now = timers[0][0]
    if terminal != len(tasks):
        raise RuntimeError("Admission policy deadlocked")
    return Replay(frozenset(verified), value, used, failed, max((a.end for a in attempts), default=0),
                  tuple(attempts))

