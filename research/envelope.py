"""Compile observation waits without changing a parallel workflow's worker order.

Times are positive integer effort ticks. Plans depend on the graph and declared
route costs only, not on the hidden outage. See INCIDENT_ENVELOPES.md for the
scope of the guarantee; in particular it is not a hard-budget optimality claim.
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass
from graphlib import TopologicalSorter

from research.scheduler import Task, validate_tasks


@dataclass(frozen=True)
class Plan:
    # Index order is topological for both dependencies and worker chains.
    tasks: tuple[Task, ...]
    worker: tuple[int, ...]
    predecessors: tuple[tuple[int, ...], ...]
    successors: tuple[tuple[int, ...], ...]
    start: tuple[int, ...]
    first: dict[str, int]  # capability -> earliest-finishing primary's index
    report: tuple[int, ...]  # earliest completion time in each task's domain
    makespan: int


def list_plan(tasks: tuple[Task, ...], workers: int) -> Plan:
    """Non-preemptive, bottom-level list scheduling on identical logical slots."""
    if type(workers) is not int or workers < 1 or not tasks:
        raise ValueError("Require a nonempty workflow and a positive integer worker count")
    validate_tasks(tasks)
    primary_domains = {t.routes[0].capability for t in tasks if t.routes}
    for task in tasks:
        if len(task.routes) != 2 or task.routes[1].capability in primary_domains:
            raise ValueError("Each task needs a primary and an independent fallback")
        if any(type(x) is not int for r in task.routes for x in r.cost):
            raise ValueError("Use integer route charges")
    by_id = {t.id: t for t in tasks}
    parents = {t.id: set(t.parents) for t in tasks}
    children = {t.id: [] for t in tasks}
    for name, dependencies in parents.items():
        for parent in dependencies:
            children[parent].append(name)
    rank = {}
    for name in reversed(tuple(TopologicalSorter(parents).static_order())):
        rank[name] = by_id[name].routes[0].cost.effort + max(
            (rank[c] for c in children[name]), default=0
        )

    pending = {name: len(deps) for name, deps in parents.items()}
    ready = [(-rank[name], name) for name in parents if not pending[name]]
    heapq.heapify(ready)
    free = list(range(min(workers, len(tasks))))
    running = []
    last = {}
    order = []
    slots = []
    starts = []
    now = 0
    while running or ready:
        while running and running[0][0] == now:
            _, slot, name = heapq.heappop(running)
            heapq.heappush(free, slot)
            for child in children[name]:
                pending[child] -= 1
                if not pending[child]:
                    heapq.heappush(ready, (-rank[child], child))
        while free and ready:
            _, name = heapq.heappop(ready)
            slot = heapq.heappop(free)
            if slot in last:
                parents[name].add(last[slot])
            last[slot] = name
            order.append(by_id[name])
            slots.append(slot)
            starts.append(now)
            heapq.heappush(running, (now + by_id[name].routes[0].cost.effort, slot, name))
        if running:
            now = running[0][0]

    number = {task.id: i for i, task in enumerate(order)}
    pred = tuple(tuple(sorted(number[p] for p in parents[t.id])) for t in order)
    succ = [[] for _ in order]
    first = {}
    finish = [starts[i] + t.routes[0].cost.effort for i, t in enumerate(order)]
    for i, task in enumerate(order):
        for p in pred[i]:
            succ[p].append(i)
        key = task.routes[0].capability
        if key not in first or (finish[i], task.id) < (finish[first[key]], order[first[key]].id):
            first[key] = i
    return Plan(
        tuple(order), tuple(slots), pred, tuple(map(tuple, succ)), tuple(starts), first,
        tuple(finish[first[t.routes[0].capability]] for t in order), max(finish),
    )


@dataclass(frozen=True)
class Envelope:
    exposed: frozenset[int]  # starts strictly before the domain's first feedback
    pinned: frozenset[int]  # nominal slack only (ablation)
    conservative: frozenset[int]  # no credit for avoided descendant attempts (ablation)
    gates: frozenset[int]  # greatest feasible wait set for the stated class
    deadlines: dict[str, int]  # makespan of the eager comparator for each incident


def _span(plan: Plan, lengths: list[int]) -> int:
    end = []
    for i, deps in enumerate(plan.predecessors):
        end.append(lengths[i] + max((end[p] for p in deps), default=0))
    return max(end)


def compile_envelope(plan: Plan) -> Envelope:
    """One reverse decision sweep; O(K(V+E)) time and O(KV+E) storage."""
    n = len(plan.tasks)
    durations = [t.routes[0].cost.effort for t in plan.tasks]
    backup = [t.routes[1].cost.effort for t in plan.tasks]
    domain = [t.routes[0].capability for t in plan.tasks]
    report = {key: plan.report[p] for key, p in plan.first.items()}
    exposed = frozenset(i for i in range(n) if plan.start[i] < plan.report[i])

    # Preserve one earliest-finishing real task per domain, not a separate probe.
    latest = [plan.makespan] * n
    for witness in plan.first.values():
        latest[witness] = plan.report[witness]
    for i in reversed(range(n)):
        latest[i] -= durations[i]
        for parent in plan.predecessors[i]:
            latest[parent] = min(latest[parent], latest[i])
    pinned = frozenset(i for i in exposed if plan.report[i] <= latest[i])

    def reference(i: int, fault: str) -> int:
        if domain[i] != fault:
            return durations[i]
        return backup[i] + (durations[i] if i in exposed else 0)

    deadlines = {f: _span(plan, [reference(i, f) for i in range(n)]) for f in report}
    # Each entry is a latest finish before processing i. Passing it backwards
    # subtracts the selected duration, not the release delay: predecessor paths
    # compose by max, not by summing separate waits.
    limit = {f: [bound] * n for f, bound in deadlines.items()}
    static = {f: row.copy() for f, row in limit.items()}
    gates = set()
    conservative = set()
    for i in reversed(range(n)):
        if i in pinned:
            # Before first fault, wait for feedback. After ANY fault, fail open
            # on all holds, but still bypass the known failed primary domain.
            if all(
                min(plan.report[i], report[f]) + (backup[i] if domain[i] == f else durations[i])
                <= limit[f][i]
                for f in report
            ):
                gates.add(i)
            if all(
                min(plan.report[i], report[f]) + (backup[i] if domain[i] == f else durations[i])
                <= static[f][i]
                for f in report
            ):
                conservative.add(i)
        for f in report:
            base = reference(i, f)
            actual = backup[i] if i in gates and domain[i] == f else base
            for p in plan.predecessors[i]:
                limit[f][p] = min(limit[f][p], limit[f][i] - actual)
                static[f][p] = min(static[f][p], static[f][i] - base)
    return Envelope(exposed, pinned, frozenset(conservative), frozenset(gates), deadlines)

