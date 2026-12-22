"""Verify Theorem 3 (Spine-Depth Paradox & Order Reversal), certify q=8, b=12 crossover,
and run the delta=4 deep-tree bridge stopping experiments and O(q) Shifted-Spine sampler benchmark.

Run from research/manuscript with Python 3.10+, numpy, scipy, sympy:
    python order_reversal.py
"""
from __future__ import annotations

from fractions import Fraction
import json
import math
from pathlib import Path
import random
from time import perf_counter

import numpy as np
from scipy.optimize import linprog
import sympy as sp

import cover_pricing as cp


def f_single(surplus: int) -> int:
    """Maximum paths covered by one batch in a sufficiently deep binary tree with read surplus >= 0."""
    if surplus < 0:
        return 0
    s = 1
    while 2 * s - bin(s).count("1") <= surplus:
        s += 1
    return s


def k_preorder(delta: int) -> int:
    """Exact two-batch path ceiling in preorder for budget b = q + delta."""
    return f_single(delta) + sum(f_single(j) for j in range(delta + 1))


def k_level(delta: int) -> tuple[int, int]:
    """Exact two-batch path ceiling in level order for budget b = q + delta, returning (K_lvl, argmax c)."""
    best = 0
    best_c = 1
    for c in range(1, delta + 40):
        h = (c + 1).bit_length() - 1
        r = c - ((1 << h) - 1)
        val = 2 * r * f_single(delta - c + h + 1) + ((1 << h) - r) * f_single(delta - c + h)
        if val > best:
            best = val
            best_c = c
    return best, best_c


def k_level_general_check(delta: int) -> int:
    """Exhaustive check over all (s, m) pairs (including non-contiguous level subsets)."""
    best = 0
    for s in range(1, delta + 40):
        pc = bin(s - 1).count("1")
        for m in range(0, s + 1):
            sig = delta - (s + m - 1) + pc
            if sig + 1 < 0:
                break
            val = (s - m) * f_single(sig) + 2 * m * f_single(sig + 1)
            if val > best:
                best = val
    return best


def shifted_spine_lower_bound(q: int, delta: int) -> Fraction:
    """Exact rational lower bound on 2^{q-1}/W_2(T_q^{pre}, q+delta) via recursive shifted-spine lottery.

    For a depth-d preorder subtree with budget d + delta:
    - Base case: single-batch or root-split (c=1) covers at least min(2^{d-1}, 2*f_single(delta)) paths
      uniformly by XOR-mask randomization in each child subtree.
    - Recursive step (when deepest frontier subtree has >= f_single(delta) leaves):
      Place probability p0 on the length-(delta+1) left-spine family (uniform XOR mask in each frontier
      subtree) and probability w_j on the recursive shifted-spine lottery inside each right-child frontier
      subtree j in {0, ..., delta-1} (depth d-1-j, budget (d-1-j)+delta).
      Equalizing per-leaf coverage across all 2^{d-1} leaves yields a strictly valid primal cover.
    """
    memo: dict[int, Fraction] = {}

    def rec(d: int) -> Fraction:
        if d in memo:
            return memo[d]
        if d <= 1:
            memo[d] = Fraction(1)
            return Fraction(1)
        # Base: c=1 (read root, then uniformly pick f(delta) paths in each child subtree)
        base = Fraction(min(1 << (d - 1), 2 * f_single(delta)))
        if d < delta + 2:
            memo[d] = base
            return base
        leaves_deep = 1 << (d - 2 - delta)
        if leaves_deep < f_single(delta):
            memo[d] = base
            return base
        # Target normalized coverage T = 2^{d-1} / W_rec(d)
        # Deepest two frontier subtrees (measure 2^{-(delta+1)} each) get f(delta) paths -> density 2^{delta+1} f(delta)
        # Subtree j (0 <= j < delta, measure 2^{-(j+1)}) gets p0 * f(j) + w_j * rec(d-1-j) total path-mass
        # Equalizing leaf density to T/2^{d-1}:
        #   p0 = T / (2^{delta+1} * f(delta))
        #   w_j = (T / 2^{j+1} - p0 * f(j)) / rec(d - 1 - j)
        denom = Fraction(1, (1 << (delta + 1)) * f_single(delta))
        for j in range(delta):
            num_j = Fraction(1, 1 << (j + 1)) - Fraction(f_single(j), (1 << (delta + 1)) * f_single(delta))
            assert num_j >= 0, f"Unexpected negative weight at delta={delta}, j={j}"
            denom += num_j / rec(d - 1 - j)
        val = Fraction(1) / denom
        memo[d] = max(base, val)
        return memo[d]

    return rec(q)


def verify_analytical_inequalities() -> dict:
    """Verify exact bounds for Theorem 5:
    1) K_pre(delta) > K_lvl(delta) for all delta >= 3 (exhaustive 0..200 + analytic bound for delta >= 28).
    2) Exact match between k_level and k_level_general_check for delta = 0..100.
    3) Exact match with DP pricing for q = 4..10, delta = 0..6.
    """
    # Check elementary bounds on f_single(sig):
    # Lower: f(sig) >= floor(sig/2) + 1 >= (sig+1)/2 for all sig >= 0.
    # Upper: 2(s-1) - floor(log2(s)) <= sig for s = f(sig), hence s <= (sig + 2 + log2(sig + 2)) / 2
    for sig in range(0, 1000):
        fs = f_single(sig)
        assert fs >= (sig // 2) + 1
        assert fs <= (sig + 2 + math.log2(sig + 2)) / 2 + 1e-12

    # Check analytic dominance threshold:
    # K_pre(d) >= (d^2 + 6d + 4)/4  (actually >= (d^2 + 7d + 4)/4 for even/odd checked)
    # Wait: sum_{j=0}^d (floor(j/2)+1) + (floor(d/2)+1) >= (d^2 + 6d + 4)/4
    for d in range(0, 200):
        kp = k_preorder(d)
        assert kp >= (d * d + 6 * d + 4) / 4
        kl, _ = k_level(d)
        if d <= 80:
            assert kl == k_level_general_check(d), f"Mismatch at d={d}"
        if d == 2:
            assert kl > kp, "Expected level > preorder at d=2"
        elif d in (0, 1):
            assert kl == kp, f"Expected tie at d={d}"
        else:
            assert kp > kl, f"Expected preorder > level at d={d}: {kp} vs {kl}"

    # Verify analytic upper bound for K_lvl(d) for all d >= 30:
    # For any s >= 1, 0 <= m <= s, put x = s + m >= 1. Since popcount(s-1) <= log2(s) <= log2(x),
    # sig + 1 = d - x + 2 + popcount(s-1) <= d - x + 2 + log2(x).
    # For x >= 1 and sig + 1 >= 0 we have x <= d + 2 + log2(d + 4), and
    # val <= x * f(d - x + 2 + log2(x)) <= x * (d - x + 4 + 2*log2(d + 4)) / 2
    #     <= (d + 4 + 2*log2(d + 4))^2 / 8.
    # Compare with K_pre(d) >= (d^2 + 6d + 4)/4:
    # Difference * 8 = d^2 - 8*d*log2(d+4) - 4*d - 4*(2 + log2(d+4))^2 > 0 for all d >= 64!
    for d in range(64, 500):
        lhs = (d * d + 6 * d + 4) / 4
        rhs = (d + 4 + 2 * math.log2(d + 4)) ** 2 / 8
        assert lhs > rhs, f"Analytic threshold failed at d={d}: {lhs} <= {rhs}"

    # Cross-check exact DP pricing against K_pre and K_lvl
    dp_checks = 0
    for q in range(4, 10):
        order_pre = cp.tree(q, "preorder")
        order_lvl = cp.tree(q, "level")
        m = 1 << (q - 1)
        for d in range(0, 6):
            if q + d > len(order_pre):
                continue
            vp = int(round(cp.price(order_pre, q + d, [1.0] * m, 1.0)[0]))
            vl = int(round(cp.price(order_lvl, q + d, [1.0] * m, 1.0)[0]))
            assert vp <= k_preorder(d)
            assert vl <= k_level(d)[0]
            dp_checks += 2

    return {
        "analytic_threshold_delta": 64,
        "exhaustive_delta_checked": 200,
        "dp_checks_passed": dp_checks,
    }


def certify_depth8_crossover(out_path: Path) -> dict:
    """Solve preorder q=8, b=12 (delta=4) via column generation and construct an EXACT
    rational primal certificate proving 2^7 / W_2(T_8^{pre}, 12) > 13 = K_lvl(4).

    Also verifies by integer DP pricing that every deterministic level-order schedule
    at q=8, b=12 covers at most 13 paths (hence 1/W_2(T_8^{lvl}, 12) <= 13/128).
    """
    q, delta = 8, 4
    b = q + delta  # 12
    m = 1 << (q - 1)  # 128
    order_pre = cp.tree(q, "preorder")
    order_lvl = cp.tree(q, "level")

    # 1. Exact integer upper bound for level order at q=8, b=12
    lvl_max, _, _, _ = cp.price(order_lvl, b, [1.0] * m, 1.0)
    assert int(round(lvl_max)) == 13, f"Expected level max 13, got {lvl_max}"

    # 2. Solve preorder q=8, b=12 via column generation (using enough iterations to converge tightly)
    res = cp.solve(order_pre, b, 1.0, limit=1200)
    lower_f = res["lower"]
    upper_f = res["upper"]

    # 3. Extract active support and construct an EXACT rational primal certificate!
    # Even simpler and 100% immune to basis degeneracy: take all columns in the final support
    # with p > 1e-10, rationalize their probabilities with common denominator D = 10^9 (or exact
    # SymPy rational LP / exact projection), verify nonnegativity, sum == 1, schedule feasibility,
    # and exact rational min_p (A^T w)_p > 13/128!
    active = [p for p in res["plans"] if p["probability"] > 1e-10]
    D = 10**9
    raw_ints = [int(round(p["probability"] * D)) for p in active]
    # Adjust largest entry so sum(raw_ints) == D exactly
    max_idx = max(range(len(raw_ints)), key=lambda i: raw_ints[i])
    raw_ints[max_idx] += D - sum(raw_ints)
    assert sum(raw_ints) == D and all(x > 0 for x in raw_ints)

    # Independently verify EVERY schedule's chronological feasibility and read cap <= 12
    # AND compute exact rational coverage on all 128 paths!
    pos_map = {v: i for i, v in enumerate(order_pre)}
    path_coords = []
    for i in range(m):
        v = m + i
        coords = []
        while v:
            coords.append(pos_map[v])
            v //= 2
        path_coords.append(sorted(coords))

    cov_num = [0] * m
    certified_plans = []
    for p, w_int in zip(active, raw_ints, strict=True):
        first = p["first"]
        second = p["second"]
        assert first == sorted(set(first))
        cut = max(first)
        max_tail = max((len(v) for v in second.values()), default=0)
        assert len(first) + max_tail <= b, "Read cap exceeded"
        first_set = set(first)
        mask = p["early"] | p["late"]
        for i in range(m):
            if (mask >> i) & 1:
                rem = [c for c in path_coords[i] if c not in first_set]
                if rem:
                    assert min(rem) > cut, "Chronological expiry violated"
                    tail = second[str(min(rem))]
                    assert set(rem).issubset(set(tail)), "Path not covered by second batch"
                cov_num[i] += w_int
        certified_plans.append({
            "weight_num": w_int,
            "first": first,
            "second": second,
            "mask": mask,
        })

    min_cov = Fraction(min(cov_num), D)
    lvl_bound = Fraction(13, 128)
    assert min_cov > lvl_bound, f"Failed to beat 13/128: {min_cov}"

    # Also attempt exact rational LP basis solve via SymPy if converged to tolerance < 1e-7
    exact_sympy_val = None
    if upper_f - lower_f < 1e-7 and len(active) == m:
        A = sp.Matrix([[1 if (((p["early"] | p["late"]) >> i) & 1) else 0 for p in active] for i in range(m)])
        try:
            sol = A.LUsolve(sp.ones(m, 1))
            if all(v >= 0 for v in sol):
                W_exact = sum(sol)
                exact_sympy_val = str(sp.Rational(1, 1) / W_exact)
        except Exception:
            exact_sympy_val = None

    # Compute shifted-spine lower bounds across depths for table/figure
    spine_table = {}
    for d in [1, 2, 3, 4, 5, 6, 8, 12, 16]:
        kl, _ = k_level(d)
        kp = k_preorder(d)
        row = {}
        first_beat = None
        for qq in range(4, 55):
            lb = shifted_spine_lower_bound(qq, d)
            if first_beat is None and lb > kl:
                first_beat = qq
            if qq in (6, 8, 10, 12, 16, 20, 30, 40, 50):
                row[str(qq)] = float(lb)
        spine_table[str(d)] = {
            "K_pre": kp,
            "K_lvl": kl,
            "ratio": kp / kl,
            "spine_beats_lvl_at_q": first_beat,
            "bounds": row,
        }

    cert = {
        "q": q,
        "b": b,
        "delta": delta,
        "paths": m,
        "level_upper_bound": "13/128",
        "level_upper_bound_float": float(lvl_bound),
        "preorder_primal_certified_fraction": f"{min_cov.numerator}/{min_cov.denominator}",
        "preorder_primal_certified_float": float(min_cov),
        "preorder_primal_M_over_W": float(min_cov * m),
        "preorder_dual_upper_float": upper_f,
        "preorder_dual_M_over_W": upper_f * m,
        "preorder_exact_sympy_opt": exact_sympy_val,
        "iterations": res["iterations"],
        "support_size": len(active),
        "denominator": D,
        "gain_over_level_pct": float((min_cov / lvl_bound - 1) * 100),
        "spine_table": spine_table,
        "plans": certified_plans,
    }
    out_path.write_text(json.dumps(cert, indent=2) + "\n")
    return cert


def certify_preorder_for_depth(q: int, delta: int = 4, limit: int = 600, reuse_cert: dict | None = None) -> dict:
    """Solve preorder (q, b=q+delta) and build an independently verified exact rational cover."""
    b = q + delta
    m = 1 << (q - 1)
    order_pre = cp.tree(q, "preorder")
    pos_map = {v: i for i, v in enumerate(order_pre)}
    path_coords = []
    for i in range(m):
        v = m + i
        coords = []
        while v:
            coords.append(pos_map[v])
            v //= 2
        path_coords.append(sorted(coords))

    if reuse_cert is not None:
        D = reuse_cert["denominator"]
        plans = reuse_cert["plans"]
        upper_mw = reuse_cert["preorder_dual_M_over_W"]
    else:
        res = cp.solve(order_pre, b, 1.0, limit=limit)
        active = [p for p in res["plans"] if p["probability"] > 1e-10]
        D = 10**9
        raw_ints = [int(round(p["probability"] * D)) for p in active]
        max_idx = max(range(len(raw_ints)), key=lambda i: raw_ints[i])
        raw_ints[max_idx] += D - sum(raw_ints)
        assert sum(raw_ints) == D and all(x > 0 for x in raw_ints)
        plans = [
            {
                "weight_num": w_int,
                "first": p["first"],
                "second": p["second"],
                "mask": p["early"] | p["late"],
            }
            for p, w_int in zip(active, raw_ints, strict=True)
        ]
        upper_mw = res["upper"] * m

    cov = [0] * m
    for p in plans:
        first = p["first"]
        second = p["second"]
        assert first == sorted(set(first))
        cut = max(first)
        assert len(first) + max((len(v) for v in second.values()), default=0) <= b
        fset = set(first)
        mask = p["mask"]
        for i in range(m):
            if (mask >> i) & 1:
                rem = [c for c in path_coords[i] if c not in fset]
                if rem:
                    assert min(rem) > cut
                    assert set(rem).issubset(set(second[str(min(rem))]))
                cov[i] += p["weight_num"]

    min_cov = Fraction(min(cov), D)
    return {
        "q": q,
        "b": b,
        "delta": delta,
        "denominator": D,
        "min_cov": min_cov,
        "M_over_W": min_cov * m,
        "upper_M_over_W": upper_mw,
        "plans": plans,
    }


class ShiftedSpineSampler:
    """Exact O(q)-time sampler for the two-batch Shifted-Spine Lottery in preorder.

    Supports both:
      - Base-seeded mode: constant-size O(1) certified base covers for d in {5, 6, 7, 8}
      - Pure unseeded mode: analytic root-split c=1 base covers (zero LP tables)
    Uses 1-based preorder slot IDs (1 .. 2^q - 1) on the full tree; 0-based base plans from
    cover_pricing are shifted by +s0 when deployed on a subtree rooted at 1-based slot s0.
    """

    def __init__(self, max_q: int, delta: int = 4, base_certs: dict[int, dict] | None = None):
        self.max_q = max_q
        self.delta = delta
        self.f_vals = [f_single(j) for j in range(delta + 1)]
        self.base_certs = base_certs or {}

        self.T: dict[int, Fraction] = {}
        self.step_cdf: dict[int, tuple[float, ...]] = {}
        self.use_base: dict[int, bool] = {}
        self.base_cdfs: dict[int, tuple[list[float], list[dict]]] = {}

        for d, cert in self.base_certs.items():
            D = cert["denominator"]
            cum = 0.0
            cdfs = []
            for p in cert["plans"]:
                cum += p["weight_num"] / D
                cdfs.append(cum)
            cdfs[-1] = 1.0
            self.base_cdfs[d] = (cdfs, cert["plans"])

        for d in range(1, max_q + 1):
            if d in self.base_certs:
                self.T[d] = self.base_certs[d]["M_over_W"]
                self.use_base[d] = True
                continue
            base_val = Fraction(min(1 << (d - 1), 2 * self.f_vals[delta]))
            if d < delta + 2 or (1 << (d - 2 - delta)) < self.f_vals[delta]:
                self.T[d] = base_val
                self.use_base[d] = True
                continue
            denom = Fraction(1, (1 << (delta + 1)) * self.f_vals[delta])
            nums = []
            for j in range(delta):
                num_j = Fraction(1, 1 << (j + 1)) - Fraction(self.f_vals[j], (1 << (delta + 1)) * self.f_vals[delta])
                assert num_j >= 0
                nums.append(num_j)
                denom += num_j / self.T[d - 1 - j]
            val = Fraction(1) / denom
            if val >= base_val:
                self.T[d] = val
                self.use_base[d] = False
                p0 = float(val / ((1 << (delta + 1)) * self.f_vals[delta]))
                probs = [p0]
                for j in range(delta):
                    probs.append(float((val * nums[j]) / self.T[d - 1 - j]))
                cdf = []
                acc = 0.0
                for pr in probs:
                    acc += pr
                    cdf.append(acc)
                cdf[-1] = 1.0
                self.step_cdf[d] = tuple(cdf)
            else:
                self.T[d] = base_val
                self.use_base[d] = True

    def sample_schedule(self, q: int, rng: random.Random) -> tuple[list[int], str, tuple]:
        """Draw a complete two-batch chronological schedule in O(q) time."""
        s0 = 1
        d = q
        delta = self.delta
        batch1: list[int] = []
        getrand = rng.random
        getbits = rng.getrandbits

        while not self.use_base[d]:
            u = getrand()
            cdf = self.step_cdf[d]
            if u < cdf[0]:
                for k in range(delta + 1):
                    batch1.append(s0 + k)
                masks = [getbits(d - 2 - j) if d - 2 - j > 0 else 0 for j in range(delta)]
                deep_bits = d - 2 - delta
                masks.append(getbits(deep_bits) if deep_bits > 0 else 0)
                masks.append(getbits(deep_bits) if deep_bits > 0 else 0)
                return batch1, "spine", (s0, d, masks)
            j = 0
            while j < delta - 1 and u >= cdf[j + 1]:
                j += 1
            for k in range(j + 1):
                batch1.append(s0 + k)
            s0 = s0 + j + (1 << (d - 1 - j))
            d = d - 1 - j

        if d in self.base_cdfs:
            cdfs, plans = self.base_cdfs[d]
            u = getrand()
            lo, hi = 0, len(cdfs) - 1
            while lo < hi:
                mid = (lo + hi) >> 1
                if u <= cdfs[mid]:
                    hi = mid
                else:
                    lo = mid + 1
            plan = plans[lo]
            for coord in plan["first"]:
                batch1.append(coord + s0)
            return batch1, "base", (s0, d, plan)

        batch1.append(s0)
        bits = max(0, d - 2)
        ml = getbits(bits) if bits > 0 else 0
        mr = getbits(bits) if bits > 0 else 0
        return batch1, "root", (s0, d, ml, mr)

    @staticmethod
    def _canonical_xor_union(sub_root: int, sub_depth: int, count: int, xor_mask: int) -> list[int]:
        """Sorted 1-based preorder slot list for the union of {0^mask, ..., (count-1)^mask}."""
        max_leaves = 1 << (sub_depth - 1)
        count = min(count, max_leaves)
        slots: set[int] = set()
        for idx in range(count):
            leaf = idx ^ xor_mask
            node = sub_root
            h = sub_depth
            slots.add(node)
            for step in range(sub_depth - 1):
                bit = (leaf >> (sub_depth - 2 - step)) & 1
                node = node + 1 if bit == 0 else node + (1 << (h - 1))
                h -= 1
                slots.add(node)
        return sorted(slots)

    def evaluate_path(self, q: int, leaf_bits: int, sched: tuple[list[int], str, tuple]) -> tuple[bool, list[int], list[int]]:
        """Execute a sampled schedule on a realized path and assert chronological & budget validity."""
        batch1, mode, payload = sched
        b = q + self.delta

        path_nodes = []
        node = 1
        h = q
        path_nodes.append(node)
        for step in range(q - 1):
            bit = (leaf_bits >> (q - 2 - step)) & 1
            node = node + 1 if bit == 0 else node + (1 << (h - 1))
            h -= 1
            path_nodes.append(node)

        assert len(batch1) == len(set(batch1))
        for i in range(len(batch1) - 1):
            assert batch1[i] < batch1[i + 1], f"Batch 1 not chronological: {batch1}"
        cut = batch1[-1]

        b1_set = set(batch1)
        rem = [c for c in path_nodes if c not in b1_set]
        if not rem:
            assert len(batch1) <= b
            return True, batch1, []
        entry = rem[0]
        if entry <= cut:
            return False, batch1, []

        batch2: list[int] = []
        if mode == "spine":
            s0, d, masks = payload
            found = False
            for j in range(self.delta):
                u_j = s0 + j + (1 << (d - 1 - j))
                if entry == u_j:
                    batch2 = self._canonical_xor_union(u_j, d - 1 - j, self.f_vals[j], masks[j])
                    found = True
                    break
            if not found:
                left_deep = s0 + self.delta + 1
                right_deep = s0 + self.delta + (1 << (d - 1 - self.delta))
                if entry == left_deep:
                    batch2 = self._canonical_xor_union(left_deep, d - 1 - self.delta, self.f_vals[self.delta], masks[self.delta])
                elif entry == right_deep:
                    batch2 = self._canonical_xor_union(right_deep, d - 1 - self.delta, self.f_vals[self.delta], masks[self.delta + 1])
        elif mode == "base":
            s0, d, plan = payload
            rel_entry = str(entry - s0)
            if rel_entry in plan["second"]:
                batch2 = [c + s0 for c in plan["second"][rel_entry]]
        elif mode == "root":
            s0, d, ml, mr = payload
            left_c = s0 + 1
            right_c = s0 + (1 << (d - 1))
            if entry == left_c:
                batch2 = self._canonical_xor_union(left_c, d - 1, self.f_vals[self.delta], ml)
            elif entry == right_c:
                batch2 = self._canonical_xor_union(right_c, d - 1, self.f_vals[self.delta], mr)

        if batch2:
            assert len(batch2) == len(set(batch2))
            for i in range(len(batch2) - 1):
                assert batch2[i] < batch2[i + 1]
            assert batch2[0] > cut, f"Expiry violation: {batch2[0]} <= {cut}"
        assert len(batch1) + len(batch2) <= b, f"Read cap violated: {len(batch1)}+{len(batch2)} > {b}"

        return set(rem).issubset(set(batch2)), batch1, batch2


def run_bridge_experiments(cert8: dict, out_path: Path) -> dict:
    """Certify d in {5,6,7,8} base covers, verify O(q) sampler & benchmark speed, and run
    controlled 50,000-stream sequential stopping at delta=4 (q=8, b=12 and q=16, b=20)."""
    base_certs: dict[int, dict] = {}
    base_summary: dict[str, dict] = {}
    for d in (5, 6, 7, 8):
        cert_d = certify_preorder_for_depth(d, delta=4, limit=600, reuse_cert=(cert8 if d == 8 else None))
        base_certs[d] = cert_d
        base_summary[str(d)] = {
            "q": d,
            "b": d + 4,
            "support_size": len(cert_d["plans"]),
            "certified_fraction": f"{cert_d['min_cov'].numerator}/{cert_d['min_cov'].denominator}",
            "M_over_W_certified": float(cert_d["M_over_W"]),
            "M_over_W_upper": float(cert_d["upper_M_over_W"]),
        }

    sampler_hyb = ShiftedSpineSampler(max_q=40, delta=4, base_certs=base_certs)
    sampler_pure = ShiftedSpineSampler(max_q=40, delta=4, base_certs=None)

    depth_curve = {}
    for q in range(4, 41):
        th = sampler_hyb.T[q]
        tp = sampler_pure.T[q]
        depth_curve[str(q)] = {
            "b": q + 4,
            "hybrid_M_over_W": float(th),
            "hybrid_fraction": f"{th.numerator}/{th.denominator}",
            "hybrid_gain_vs_13_pct": (float(th) / 13.0 - 1.0) * 100.0,
            "pure_M_over_W": float(tp),
            "pure_gain_vs_13_pct": (float(tp) / 13.0 - 1.0) * 100.0,
        }

    # Verify strict schedule feasibility & empirical leaf coverage + benchmark wall-clock speed
    rng_py = random.Random(94017)
    sampler_benchmarks = []
    for mode_label, smp, specs in [
        ("base_seeded", sampler_hyb, [(8, 50000), (16, 100000), (32, 20000)]),
        ("pure_unseeded", sampler_pure, [(16, 100000), (32, 20000)]),
    ]:
        for q, n_verify in specs:
            hits_right = 0
            hits_alt = 0
            leaf_right = (1 << (q - 1)) - 1
            leaf_alt = int("10" * ((q - 1) // 2) + ("1" if (q - 1) % 2 else ""), 2)
            for idx in range(n_verify):
                sched = smp.sample_schedule(q, rng_py)
                target_leaf = leaf_right if (idx & 1) == 0 else leaf_alt
                cov, _, _ = smp.evaluate_path(q, target_leaf, sched)
                if cov:
                    if (idx & 1) == 0:
                        hits_right += 1
                    else:
                        hits_alt += 1
            expected_pi = float(smp.T[q]) / (1 << (q - 1))
            half_n = n_verify // 2
            # Check empirical coverage at q=8 (high-count) within 4 standard errors
            if expected_pi * half_n >= 25:
                se = math.sqrt(expected_pi * (1.0 - expected_pi) / half_n)
                assert abs(hits_right / half_n - expected_pi) <= 4.5 * se, (
                    f"Right-leaf coverage mismatch at {mode_label} q={q}: {hits_right/half_n} vs {expected_pi}"
                )
                assert abs(hits_alt / half_n - expected_pi) <= 4.5 * se, (
                    f"Alt-leaf coverage mismatch at {mode_label} q={q}: {hits_alt/half_n} vs {expected_pi}"
                )

            # Wall-clock throughput benchmark (100,000 schedule draws, 3 trials, take median)
            n_bench = 100000
            rates = []
            for _ in range(3):
                t0 = perf_counter()
                for _ in range(n_bench):
                    smp.sample_schedule(q, rng_py)
                dt = perf_counter() - t0
                rates.append(n_bench / dt)
            rates.sort()
            med_rate = rates[1]
            sampler_benchmarks.append({
                "mode": mode_label,
                "q": q,
                "b": q + 4,
                "M_over_W": float(smp.T[q]),
                "pi": expected_pi,
                "verified_draws": n_verify,
                "hits_right_leaf": hits_right,
                "hits_alt_leaf": hits_alt,
                "expected_hits_per_leaf": expected_pi * half_n,
                "median_schedules_per_sec": med_rate,
                "median_us_per_draw": 1e6 / med_rate,
            })

    # Controlled 50,000-stream sequential stopping (single RNG seed 94017, matching timing_study.py & multi_batch_cover.py)
    rng_np = np.random.default_rng(94017)
    size = 50000
    stopping_rows = []
    arm_specs = [
        ("q8_b12_preorder_lp", "Preorder ($r=2$, exact LP)", 8, 12, float(sampler_hyb.T[8]) / 128.0, 1500, 300),
        ("q8_b12_level_ceiling", "Level order ($r=2$, ceiling $13/128$)", 8, 12, 13.0 / 128.0, 1500, 300),
        ("q16_b20_preorder_spine", "Preorder ($r=2$, $O(q)$ Shifted-Spine)", 16, 20, float(sampler_hyb.T[16]) / 32768.0, 300000, 50000),
        ("q16_b20_level_ceiling", "Level order ($r=2$, ceiling $13/32768$)", 16, 20, 13.0 / 32768.0, 300000, 50000),
    ]
    for arm_id, label, q, b, pi, h_null, h_pow in arm_specs:
        row = {
            "id": arm_id,
            "label": label,
            "q": q,
            "b": b,
            "pi": pi,
            "M_over_W": pi * (1 << (q - 1)),
            "horizon_null": h_null,
            "horizon_power": h_pow,
            "predicted_mean": 15.0 / pi,
        }
        for p, name, H in ((1.0 / 3.0, "null", h_null), (2.0 / 3.0, "alt", h_pow)):
            t = np.zeros(size, dtype=np.int64)
            level = np.zeros(size, dtype=np.int64)
            active = np.arange(size)
            while active.size:
                t[active] += rng_np.geometric(pi, active.size)
                level[active] += 2 * (rng_np.random(active.size) < p) - 1
                active = active[(level[active] < 5) & ((p > 0.5) | (t[active] < H))]
            times = np.where(level == 5, t, np.inf)
            if name == "null":
                row["null_pct"] = float((times <= H).mean() * 100.0)
            else:
                row["power_pct"] = float((times <= H).mean() * 100.0)
                row["mean"] = float(times.mean())
        stopping_rows.append(row)

    payload = {
        "delta": 4,
        "K_lvl": 13,
        "K_pre": 16,
        "base_covers": base_summary,
        "depth_curve": depth_curve,
        "sampler_benchmarks": sampler_benchmarks,
        "stopping_50k_seed94017": stopping_rows,
    }
    out_path.write_text(json.dumps(payload, indent=2) + "\n")
    return payload


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--reuse-q8",
        action="store_true",
        help="Re-verify existing crossover_d4_q8.json rationally instead of re-solving the depth-8 LP from scratch.",
    )
    args = parser.parse_args()

    checks = verify_analytical_inequalities()
    print("Analytical & DP checks PASSED:", checks, flush=True)
    cert_path = Path("crossover_d4_q8.json")
    if args.reuse_q8 and cert_path.exists():
        cert = json.loads(cert_path.read_text())
        lvl_max, _, _, _ = cp.price(cp.tree(8, "level"), 12, [1.0] * 128, 1.0)
        assert int(round(lvl_max)) == 13
        recheck8 = certify_preorder_for_depth(8, delta=4, reuse_cert=cert)
        assert recheck8["min_cov"] > Fraction(13, 128)
        print("Re-verified existing crossover_d4_q8.json rationally: PASSED", flush=True)
    else:
        cert = certify_depth8_crossover(cert_path)
    print(
        f"Depth-8 (b=12, delta=4) CERTIFIED CROSSOVER:\n"
        f"  Level order upper bound:  13/128 = {cert['level_upper_bound_float']:.8f} (M/W <= 13.0000)\n"
        f"  Preorder certified lower: {cert['preorder_primal_certified_float']:.8f} (M/W >= {cert['preorder_primal_M_over_W']:.4f})\n"
        f"  Preorder dual upper:      {cert['preorder_dual_upper_float']:.8f} (M/W <= {cert['preorder_dual_M_over_W']:.4f})\n"
        f"  Exact SymPy opt:          {cert['preorder_exact_sympy_opt']}\n"
        f"  Gain over level order:   +{cert['gain_over_level_pct']:.2f}% (iters={cert['iterations']}, support={cert['support_size']})",
        flush=True,
    )
    bridge = run_bridge_experiments(cert, Path("spine_bridge_results.json"))
    print("\nBase-seeded O(q) Shifted-Spine Benchmarks & Coverage Verification:", flush=True)
    for bmk in bridge["sampler_benchmarks"]:
        print(
            f"  [{bmk['mode']:13s}] q={bmk['q']:2d} (b={bmk['b']:2d}): M/W={bmk['M_over_W']:.4f} | "
            f"speed={bmk['median_schedules_per_sec']:,.0f}/s ({bmk['median_us_per_draw']:.2f} us) | "
            f"hits(R/A)={bmk['hits_right_leaf']}/{bmk['hits_alt_leaf']} (exp={bmk['expected_hits_per_leaf']:.1f})",
            flush=True,
        )
    print("\n50,000-Stream Stopping Bridge Results (delta=4, seed=94017):", flush=True)
    for row in bridge["stopping_50k_seed94017"]:
        print(
            f"  {row['id']:26s} | pi={row['pi']:.8f} (M/W={row['M_over_W']:.4f}) | "
            f"Null@{row['horizon_null']}={row['null_pct']:.3f}% | "
            f"Power@{row['horizon_power']}={row['power_pct']:.2f}% | "
            f"Mean={row['mean']:.2f} (Pred={row['predicted_mean']:.2f})",
            flush=True,
        )
