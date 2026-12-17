"""Risk admission with a lazy, ordered credit frontier."""

from __future__ import annotations

import math
from collections import OrderedDict


class PivotalExposure:
    """Gate equivalent to eager ordered credit, with no scan until cap pressure.

    The stale cached reservation overestimates current exposure; never use it
    to waive a cap. Each pending ID is inserted and removed at most once on
    each path. The ledger holds only unresolved admissions, not episode history.
    """

    def __init__(self, limit: int, mode: str):
        if limit <= 0 or mode not in ("rolling", "eager", "lazy"):
            raise ValueError("Require a positive limit and a known exposure mode")
        self.limit, self.mode = limit, mode
        self.pending: dict[int, int] = {}
        self._ordered: OrderedDict[int, int] = OrderedDict()
        self.last = self.watermark = self.credited_through = 0
        self.first_failed: int | None = None
        self.full = self.credit = 0
        self.refreshes = self.credited_items = 0

    @property
    def used(self) -> int:
        """Conservative cached exposure; exact after a refresh."""
        return self.full - self.credit

    def _refresh(self) -> None:
        if self.credited_through == self.watermark:
            return
        self.refreshes += 1
        while self._ordered:
            index = next(iter(self._ordered))
            if index > self.watermark:
                break
            _, charge = self._ordered.popitem(last=False)
            self.credit += charge
            self.credited_items += 1
        self.credited_through = self.watermark

    def may_admit(self, charge: int) -> bool:
        if charge <= 0 or charge > self.limit or self.first_failed is not None:
            return False
        if self.used + charge <= self.limit:
            return True
        if self.mode == "lazy":
            self._refresh()
        return self.used + charge <= self.limit

    def pivotal(self, charge: int) -> bool:
        """Audit a rolling refusal; does not change admission state or policy."""
        if self.first_failed is not None or not 0 < charge <= self.limit:
            return False
        exact_used = sum(q for index, q in self.pending.items() if index > self.watermark)
        return exact_used + charge <= self.limit < self.full + charge

    def admit(self, charge: int) -> int:
        if not self.may_admit(charge):
            raise ValueError("No exposure admission")
        self.last += 1
        self.pending[self.last] = charge
        if self.mode != "rolling":
            self._ordered[self.last] = charge
        self.full += charge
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
        charge = self.pending.pop(index)
        self.full -= charge
        if self._ordered.pop(index, None) is None and self.mode != "rolling":
            self.credit -= charge
        if self.mode == "eager":
            self._refresh()


def tail_box(
    unchanged: tuple[int, ...], pivotal: int, *, percentile: float = 0.95,
) -> tuple[float, float]:
    """Sharp nonnegative order-statistic bounds when pivotal values can be any value.

    Use only where unchanged outputs have been established by the common-prefix
    argument, not as a confidence interval for noisy wall-clock observations.
    """
    n = len(unchanged) + pivotal
    if n < 1 or pivotal < 0 or not 0 < percentile <= 1 or any(x < 0 for x in unchanged):
        raise ValueError("Invalid finite-panel bound inputs")
    keep = sorted(unchanged)
    k = math.ceil(percentile * n)
    lo = 0 if k <= pivotal else keep[k - pivotal - 1]
    hi = math.inf if k > len(keep) else keep[k - 1]
    return lo, hi
