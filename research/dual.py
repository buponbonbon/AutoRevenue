"""Exposure and deadline control for offline scientific workflow experiments.

Not production orchestration. A success identifies a healthy domain only in the
static incident model (faults fixed from the start; no misclassified results).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from research.envelope import Plan


Choice = Literal["primary", "backup", "hold"]
Status = Literal["unknown", "healthy", "failed"]


@dataclass(frozen=True)
class Deadline:
    """Latest finish times on the workflow + worker order, in one time unit."""
    finish: tuple[int, ...]
    horizon: int


def one_route_deadline(
    plan: Plan, primary: tuple[int, ...], backup: tuple[int, ...], horizon: int,
) -> Deadline:
    """Reserve one successful route per task; no retry fits by default."""
    if len(primary) != len(backup) or len(primary) != len(plan.tasks):
        raise ValueError("One bound per route per task required")
    if any(x <= 0 for x in primary + backup):
        raise ValueError("Durations must be positive")
    limit = [horizon] * len(primary)
    for i in reversed(range(len(primary))):
        start = limit[i] - max(primary[i], backup[i])
        if start < 0:
            raise ValueError("Horizon cannot fit the declared one-route DAG")
        for p in plan.predecessors[i]:
            limit[p] = min(limit[p], start)
    return Deadline(tuple(limit), horizon)


@dataclass(frozen=True)
class Action:
    choice: Choice
    wake: int | None = None


def decide(
    *, now: int, finish: int, primary: int, backup: int,
    status: Status, reserved: int, risk: int, cap: int, live: int,
    try_parallel: bool,
) -> Action:
    """Bound exposure or use fallback, and never spend the last recovery slot.

    HOLD's wake time is the last safe start of an unconditional backup.
    Callers may wake earlier on evidence or task completion.
    """
    if status == "failed":
        return Action("backup")
    if status == "healthy":
        return Action("primary")
    retry_fits = now + primary + backup <= finish
    risk_fits = reserved + risk <= cap
    if retry_fits and risk_fits and (try_parallel or not live):
        return Action("primary")
    last_backup = finish - backup
    if live and now < last_backup:
        return Action("hold", last_backup)
    return Action("backup")


def protected_horizon(plan: Plan, lengths: tuple[int, ...]) -> int:
    if len(lengths) != len(plan.tasks) or any(x <= 0 for x in lengths):
        raise ValueError("Use a positive length per task")
    ends = []
    for i, parents in enumerate(plan.predecessors):
        ends.append(lengths[i] + max((ends[j] for j in parents), default=0))
    return max(ends)

def select_wave(items: tuple[tuple[int, int, int], ...], budget: int) -> frozenset[int]:
    """Maximize declared wave benefit, break ties by using less capacity.

    Items are (stable index, charge, benefit). This is NOT global DAG optimality.
    Dominance pruning keeps only structurally distinct charge/value states.
    """
    if budget < 0 or any(cost <= 0 or benefit <= 0 for _, cost, benefit in items):
        raise ValueError("Expected nonnegative budget and positive item charge/benefit")
    if len({i for i, _, _ in items}) != len(items):
        raise ValueError("Repeated wave item")
    options = {0: (0, ())}
    for i, cost, value in sorted(items):
        extended = options.copy()
        for used, (gain, ids) in options.items():
            k = used + cost
            if k > budget:
                continue
            trial = (gain + value, ids + (i,))
            before = extended.get(k)
            if before is None or trial[0] > before[0] or trial[0] == before[0] and trial[1] < before[1]:
                extended[k] = trial
        options = {}
        best = -1
        for k, record in sorted(extended.items()):
            if record[0] > best:
                options[k] = record
                best = record[0]
    return frozenset(next(reversed(options.values()))[1])

class Exposure:
    """Ordered admission ledger for one persistent failure episode.

    Newer success certifies the admission state of older primaries. It never
    retires their worker slots. Timeouts/malformed evidence are not successes.
    """

    def __init__(self, limit: int, early_credit: bool):
        if limit <= 0:
            raise ValueError("Exposure limit must be positive")
        self.limit = limit
        self.early_credit = early_credit
        self.pending: dict[int, int] = {}
        self.last = 0
        self.watermark = 0
        self.first_failed: int | None = None

    @property
    def used(self):
        cutoff = self.watermark if self.early_credit else 0
        return sum(charge for seq, charge in self.pending.items() if seq > cutoff)

    def admit(self, charge: int) -> int:
        if charge <= 0 or charge + self.used > self.limit or self.first_failed is not None:
            raise ValueError("No exposure admission")
        self.last += 1
        self.pending[self.last] = charge
        return self.last

    def observe(self, index: int, success: bool) -> None:
        if index not in self.pending:
            raise ValueError("Missing or replayed admission")
        if success:
            if self.first_failed is not None and index >= self.first_failed:
                raise ValueError("Nonmonotone evidence after failure")
            self.watermark = max(self.watermark, index)
        else:
            if index <= self.watermark:
                raise ValueError("Failure contradicts a later confirmed success")
            self.first_failed = min(self.first_failed, index) if self.first_failed is not None else index
        del self.pending[index]
