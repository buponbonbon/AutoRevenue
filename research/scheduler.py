"""Offline, sequential scheduler for finite DAGs with persistent capability blockers."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from graphlib import TopologicalSorter
from typing import Literal, NamedTuple


class Resources(NamedTuple):
    effort: int
    spend: int
    human: int

    def fits(self, remaining: Resources) -> bool:
        return all(required <= available for required, available in zip(self, remaining))

    def after(self, charge: Resources) -> Resources:
        return Resources(*(available - used for available, used in zip(self, charge)))


@dataclass(frozen=True)
class Route:
    id: str
    capability: str
    cost: Resources


@dataclass(frozen=True)
class Task:
    id: str
    value: int
    routes: tuple[Route, ...]
    parents: tuple[str, ...] = ()


@dataclass(frozen=True)
class World:
    """Fixture supplied to the executor, with no live integrations."""

    blocked_capabilities: frozenset[str]
    expected_artifacts: dict[str, str]
    invalid_artifacts: frozenset[tuple[str, str]] = frozenset()

    def execute(self, task: Task, route: Route) -> tuple[bool, str | None]:
        if route.capability in self.blocked_capabilities:
            return True, None
        if (task.id, route.id) in self.invalid_artifacts:
            return False, "corrupted-output"
        return False, f"synthetic-output/{task.id}"

    def verifies(self, task: Task, artifact: str | None) -> bool:
        return artifact == self.expected_artifacts[task.id]


@dataclass(frozen=True)
class Policy:
    share_blockers: bool = False
    value_unlocks: bool = False


Outcome = Literal["verified", "capability_blocked", "invalid_evidence"]


@dataclass(frozen=True)
class Event:
    task: str
    route: str
    capability: str
    outcome: Outcome
    remaining: Resources


@dataclass(frozen=True)
class Result:
    verified_tasks: tuple[str, ...]
    verified_value: int
    remaining: Resources
    stop_reason: Literal["all_verified", "no_feasible_action"]
    events: tuple[Event, ...]


def validate_tasks(tasks: tuple[Task, ...]) -> None:
    ids = {task.id for task in tasks}
    if len(ids) != len(tasks):
        raise ValueError("Task IDs must be unique")
    for task in tasks:
        if not set(task.parents) <= ids:
            raise ValueError(f"Unknown dependency for {task.id}")
        if task.value < 0 or len({route.id for route in task.routes}) != len(task.routes):
            raise ValueError(f"Invalid task value or duplicate route for {task.id}")
        for route in task.routes:
            if route.cost.effort <= 0 or min(route.cost) < 0:
                raise ValueError("Route costs must be nonnegative with positive effort")
    tuple(TopologicalSorter({task.id: task.parents for task in tasks}).static_order())


def run(tasks: tuple[Task, ...], budget: Resources, world: World, policy: Policy) -> Result:
    validate_tasks(tasks)
    if {task.id for task in tasks} != world.expected_artifacts.keys():
        raise ValueError("Task IDs must match the evidence fixture")
    if min(budget) < 0:
        raise ValueError("Budget must be nonnegative")
    parents = {task.id: set(task.parents) for task in tasks}
    children = {task.id: [] for task in tasks}
    for child in tasks:
        for parent in parents[child.id]:
            children[parent].append(child)

    verified: set[str] = set()
    attempted: set[tuple[str, str]] = set()
    blocked: set[str] = set()
    events: list[Event] = []
    remaining = budget

    def eligible(task: Task, route: Route, available: Resources) -> bool:
        return (
            (task.id, route.id) not in attempted
            and route.capability not in blocked
            and route.cost.fits(available)
        )

    def score(task: Task, route: Route) -> Fraction:
        value = Fraction(task.value)
        if policy.value_unlocks:
            after = remaining.after(route.cost)
            for child in children[task.id]:
                if parents[child.id] - verified == {task.id} and any(
                    eligible(child, option, after) for option in child.routes
                ):
                    value += Fraction(child.value, 2)
        return value / route.cost.effort

    while len(verified) < len(tasks):
        candidates = [
            (task, route)
            for task in tasks
            if task.id not in verified and parents[task.id] <= verified
            for route in task.routes
            if eligible(task, route, remaining)
        ]
        if not candidates:
            break
        task, route = min(
            candidates,
            key=lambda candidate: (
                -score(*candidate),
                candidate[1].cost,
                candidate[0].id,
                candidate[1].id,
            ),
        )
        remaining = remaining.after(route.cost)
        attempted.add((task.id, route.id))
        hit_blocker, artifact = world.execute(task, route)
        if hit_blocker:
            outcome: Outcome = "capability_blocked"
            if policy.share_blockers:
                blocked.add(route.capability)
        elif world.verifies(task, artifact):
            outcome = "verified"
            verified.add(task.id)
        else:
            outcome = "invalid_evidence"
        events.append(Event(task.id, route.id, route.capability, outcome, remaining))

    return Result(
        verified_tasks=tuple(sorted(verified)),
        verified_value=sum(task.value for task in tasks if task.id in verified),
        remaining=remaining,
        stop_reason="all_verified" if len(verified) == len(tasks) else "no_feasible_action",
        events=tuple(events),
    )
