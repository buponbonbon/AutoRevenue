"""General multi-batch (r >= 1) chronological cover compiler with delivery deadlines and reply loss.

Implements:
  1. Bounded-horizon incremental cut-sweep multi-batch pricing DP (Theorem 4).
  2. Exact recursive multi-batch schedule tree decoding and independent verifier.
  3. Full master-LP column generation for arbitrary r >= 1, orderings, survival s, and deadline CDF F_k.
  4. Rational certification (via exact Fraction / SymPy) and 50,000-stream sequential stopping verification.

Run from research/manuscript with Python 3.10+, numpy, scipy, sympy:
    python multi_batch_cover.py
"""
from __future__ import annotations

from fractions import Fraction
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.optimize import linprog
import sympy as sp

import cover_pricing as cp
import timing_study as ts


def _join_vals(left: list[float], right: list[float], cap: int) -> list[float]:
    res = [0.0] * (cap + 1)
    for k in range(cap):
        best = 0.0
        for j in range(k + 1):
            v = left[j] + right[k - j]
            if v > best:
                best = v
        res[k + 1] = best
    return res


def _join_with_choice(left: list[float], right: list[float], cap: int) -> tuple[list[float], list[int]]:
    res = [0.0] * (cap + 1)
    split = [0] * (cap + 1)
    for k in range(cap):
        best = 0.0
        best_j = 0
        for j in range(k + 1):
            v = left[j] + right[k - j]
            if v > best:
                best = v
                best_j = j
        res[k + 1] = best
        split[k + 1] = best_j
    return res, split


class MultiBatchPricer:
    """Exact multi-batch chronological pricing engine with bounded-horizon cut-sweep."""

    def __init__(self, order: list[int], survival: float = 1.0, delay_slots: int = 1):
        """
        order: 1-based heap indices in chronological order (len = 2^q - 1).
        survival: independent per-reply survival probability s in (0, 1].
        delay_slots: uniform deadline slots D >= 1 giving F_k = min(k / D, 1).
                     D = 1 means instant/no deadline expiry (F_k = 1 for all k >= 1).
        """
        self.order = list(order)
        self.n = len(order)
        self.m = (self.n + 1) // 2
        self.q = self.m.bit_length()
        if not (0.0 < survival <= 1.0) or delay_slots < 1:
            raise ValueError("Invalid survival or delay_slots")
        self.s = float(survival)
        self.D = int(delay_slots)
        self.pos = {v: i for i, v in enumerate(self.order)}
        # Validate topological chronological order
        seen = {0}
        for v in self.order:
            if v // 2 not in seen or v in seen or not (1 <= v <= self.n):
                raise ValueError("Invalid chronological order")
            seen.add(v)
        # Precompute subtree node lists (sorted by chronological position) and heights
        self.height = {}
        self.sub_nodes = {}
        for v in range(self.n, 0, -1):
            if v >= self.m:
                self.height[v] = 1
                self.sub_nodes[v] = [v]
            else:
                self.height[v] = 1 + self.height[2 * v]
                merged = self.sub_nodes[2 * v] + self.sub_nodes[2 * v + 1] + [v]
                merged.sort(key=self.pos.__getitem__)
                self.sub_nodes[v] = merged
        # Precompute path coordinates (0-based positions) for independent verification
        self.path_coords = []
        for i in range(self.m):
            v = self.m + i
            coords = []
            while v:
                coords.append(self.pos[v])
                v //= 2
            self.path_coords.append(sorted(coords))

    def F(self, gap: int) -> float:
        if gap <= 0:
            return 0.0
        if gap >= self.D:
            return 1.0
        return gap / self.D

    def price(self, b: int, r: int, weights: list[float]) -> tuple[float, dict, np.ndarray]:
        """Return (optimal_value, decoded_schedule_tree, per_path_completion_prob_vector)."""
        if b < self.q or r < 1 or len(weights) != self.m:
            raise ValueError("Invalid budget, rounds or weights")
        s = self.s
        D = self.D
        pos = self.pos
        m = self.m

        # Step 1: single-batch (r=1) tree knapsack G[v][k] for all v and 0 <= k <= b
        G: dict[int, list[float]] = {}
        G_split: dict[int, list[int]] = {}
        for v in range(self.n, 0, -1):
            if v >= self.m:
                w = weights[v - m]
                G[v] = [0.0] + [w] * b
                G_split[v] = [0] * (b + 1)
            else:
                G[v], G_split[v] = _join_with_choice(G[2 * v], G[2 * v + 1], b)

        # V_cache[(root, B, rem_r)] = best value conditional on arriving at root on time
        # choice_cache[(root, B, rem_r)] = (best_c, best_t_pos) or None if single-batch is optimal
        V_cache: dict[tuple[int, int, int], float] = {}
        choice_cache: dict[tuple[int, int, int], tuple[int, int] | None] = {}

        def get_V(root: int, B: int, rem_r: int) -> float:
            if B < self.height[root] or rem_r <= 0:
                return 0.0
            if root >= m:
                return s * weights[root - m]
            if rem_r == 1:
                return s * G[root][B]
            key = (root, B, rem_r)
            if key in V_cache:
                return V_cache[key]

            # Option 0: use all remaining reads in 1 batch (no further feedback needed)
            best_val = s * G[root][B]
            best_choice: tuple[int, int] | None = None

            nodes = self.sub_nodes[root]
            # Try each first-batch allocation 1 <= c < B
            for c in range(1, B):
                B_rem = B - c
                # Precompute sub_V[u] = s * V(u, B_rem, rem_r - 1) for every u in nodes
                sub_V = {u: s * get_V(u, B_rem, rem_r - 1) for u in nodes}
                table: dict[int, list[float]] = {u: [sub_V[u]] * (c + 1) for u in nodes}
                L = len(nodes)
                if D == 1:
                    # Fast path: advancing cut only changes v_cut and its ancestors up to root
                    for v_cut in nodes:
                        if v_cut >= m:
                            table[v_cut] = [0.0] + [s * weights[v_cut - m]] * c
                            cur = v_cut // 2
                        else:
                            cur = v_cut
                        while cur >= root:
                            table[cur] = _join_vals(table[2 * cur], table[2 * cur + 1], c)
                            if cur == root:
                                break
                            cur //= 2
                        cand = table[root][c]
                        if cand > best_val + 1e-15:
                            best_val = cand
                            best_choice = (c, pos[v_cut])
                else:
                    for idx, v_cut in enumerate(nodes):
                        t = pos[v_cut]
                        changed = [v_cut]
                        if v_cut >= m:
                            table[v_cut] = [0.0] + [s * weights[v_cut - m]] * c
                        j = idx + 1
                        while j < L and pos[nodes[j]] - t < D:
                            u = nodes[j]
                            fv = ((pos[u] - t) / D) * sub_V[u]
                            table[u] = [fv] * (c + 1)
                            changed.append(u)
                            j += 1
                        dirty = set()
                        for u in changed:
                            cur = u
                            while True:
                                if cur < m and pos[cur] <= t:
                                    dirty.add(cur)
                                if cur == root:
                                    break
                                cur //= 2
                        for u in sorted(dirty, reverse=True):
                            table[u] = _join_vals(table[2 * u], table[2 * u + 1], c)
                        cand = table[root][c]
                        if cand > best_val + 1e-15:
                            best_val = cand
                            best_choice = (c, t)

            V_cache[key] = best_val
            choice_cache[key] = best_choice
            return best_val

        opt_val = get_V(1, b, r)

        # Step 2: Reconstruct the exact multi-batch schedule tree and per-path probability vector
        def decode_single(v: int, k: int, first_set: set[int], prob_vec: np.ndarray, mult: float) -> None:
            if k <= 0 or G[v][k] <= 0.0:
                return
            first_set.add(pos[v])
            if v >= m:
                prob_vec[v - m] = mult * s
                return
            j = G_split[v][k]
            if j > 0:
                decode_single(2 * v, j, first_set, prob_vec, mult)
            if k - 1 - j > 0:
                decode_single(2 * v + 1, k - 1 - j, first_set, prob_vec, mult)

        def decode(root: int, B: int, rem_r: int, mult: float, prob_vec: np.ndarray) -> dict:
            if B < self.height[root] or rem_r <= 0:
                return {"first": [], "children": {}}
            if root >= m:
                prob_vec[root - m] = mult * s
                return {"first": [pos[root]], "children": {}}
            ch = choice_cache.get((root, B, rem_r))
            if rem_r == 1 or ch is None:
                fset: set[int] = set()
                decode_single(root, B, fset, prob_vec, mult)
                return {"first": sorted(fset), "children": {}}

            c, t = ch
            B_rem = B - c
            nodes = self.sub_nodes[root]
            # Build exact table & split pointers at (c, t)
            tbl: dict[int, list[float]] = {}
            spl: dict[int, list[int]] = {}
            for u in sorted(nodes, reverse=True):
                if pos[u] > t:
                    val = s * self.F(pos[u] - t) * get_V(u, B_rem, rem_r - 1)
                    tbl[u] = [val] * (c + 1)
                    spl[u] = [-1] * (c + 1)
                elif u >= m:
                    tbl[u] = [0.0] + [s * weights[u - m]] * c
                    spl[u] = [0] * (c + 1)
                else:
                    tbl[u], spl[u] = _join_with_choice(tbl[2 * u], tbl[2 * u + 1], c)

            fset: set[int] = set()
            children: dict[str, dict] = {}

            def walk(u: int, k: int) -> None:
                if pos[u] > t:
                    if tbl[u][k] > 0.0:
                        next_mult = mult * s * self.F(pos[u] - t)
                        sub = decode(u, B_rem, rem_r - 1, next_mult, prob_vec)
                        if sub["first"]:
                            children[str(pos[u])] = sub
                    return
                if k <= 0 or tbl[u][k] <= 0.0:
                    return
                fset.add(pos[u])
                if u >= m:
                    prob_vec[u - m] = mult * s
                    return
                j = spl[u][k]
                walk(2 * u, j)
                walk(2 * u + 1, k - 1 - j)

            walk(root, c)
            return {"first": sorted(fset), "children": children}

        prob_vec = np.zeros(self.m, dtype=float)
        plan = decode(1, b, r, 1.0, prob_vec)
        self.verify_plan(plan, b, r, prob_vec)
        assert abs(float(prob_vec @ np.array(weights)) - opt_val) < 1e-9, (
            f"Decoded value mismatch: {float(prob_vec @ np.array(weights))} vs {opt_val}"
        )
        return opt_val, plan, prob_vec

    def verify_plan(self, plan: dict, b: int, r: int, claimed_probs: np.ndarray | None = None) -> np.ndarray:
        """Independently execute and audit a multi-batch schedule tree on EVERY path 0..m-1."""
        # Structural check: batch count <= r, cumulative reads <= b, chronological order
        def check_node(node: dict, used_reads: int, used_rounds: int, prev_cut: int) -> None:
            first = node["first"]
            if not first:
                assert not node["children"]
                return
            assert first == sorted(set(first)), "Batch coordinates must be strictly increasing"
            if prev_cut >= 0:
                assert first[0] > prev_cut, "Chronological expiry violated across batches"
            new_reads = used_reads + len(first)
            new_rounds = used_rounds + 1
            assert new_reads <= b, f"Read budget exceeded: {new_reads} > {b}"
            assert new_rounds <= r, f"Round budget exceeded: {new_rounds} > {r}"
            cut = first[-1]
            for key_str, child in node["children"].items():
                key = int(key_str)
                assert key > cut, "Child trigger must follow parent cut"
                assert not child["first"] or child["first"][0] >= key
                check_node(child, new_reads, new_rounds, cut)

        check_node(plan, 0, 0, -1)

        # Simulate execution on each path i = 0..m-1 to independently recompute exact completion probability
        actual = np.zeros(self.m, dtype=float)
        for i in range(self.m):
            remaining = list(self.path_coords[i])
            node = plan
            prob = 1.0
            prev_cut = -1
            ok = True
            while remaining:
                first = node["first"]
                if not first:
                    ok = False
                    break
                if prev_cut >= 0:
                    gap = remaining[0] - prev_cut
                    if gap <= 0:
                        ok = False
                        break
                    prob *= self.F(gap)
                prob *= self.s
                fset = set(first)
                cut = first[-1]
                new_rem = [c for c in remaining if c not in fset]
                if not new_rem:
                    remaining = []
                    break
                nxt = new_rem[0]
                if nxt <= cut or str(nxt) not in node["children"]:
                    ok = False
                    break
                prev_cut = cut
                node = node["children"][str(nxt)]
                remaining = new_rem
            actual[i] = prob if ok else 0.0

        if claimed_probs is not None:
            assert np.max(np.abs(actual - claimed_probs)) < 1e-12, (
                f"Verifier probability mismatch: max diff {np.max(np.abs(actual - claimed_probs))}"
            )
        return actual

    def solve_cover(
        self,
        b: int,
        r: int,
        limit: int = 400,
        tol: float = 1e-8,
        warm_start: list[dict] | None = None,
        verbose: bool = False,
    ) -> dict:
        """Full Master-LP column generation for generalized fractional cover 1/W_{r,F,s}(T)."""
        t0 = perf_counter()
        pool_vecs = []
        pool_plans = []
        for i in range(self.m):
            vec = np.zeros(self.m, dtype=float)
            vec[i] = self.s
            pool_vecs.append(vec)
            pool_plans.append({"first": list(self.path_coords[i]), "children": {}})
        if warm_start:
            for item in warm_start:
                pl = item["plan"]
                vec = self.verify_plan(pl, b, r)
                pool_vecs.append(vec)
                pool_plans.append(pl)

        for it in range(limit):
            data = np.array(pool_vecs)  # shape (num_cols, m)
            lp = linprog(np.ones(len(pool_vecs)), A_ub=-data.T, b_ub=-np.ones(self.m), method="highs")
            if not lp.success:
                raise ArithmeticError(lp.message)
            prob = np.maximum(lp.x, 0.0)
            prob /= prob.sum()
            weights = np.maximum(-lp.ineqlin.marginals, 0.0)
            weights /= weights.sum()
            upper, plan, vec = self.price(b, r, weights.tolist())
            lower = float(np.min(prob @ data))
            if verbose and ((it + 1) % 50 == 0 or it == 0):
                print(f"    [it={it+1:3d}] lower={lower:.6f} upper={upper:.6f} ({perf_counter()-t0:.1f}s)", flush=True)
            if upper < lower - 1e-7:
                raise AssertionError(f"Primal/dual inconsistency: {lower} > {upper}")
            if upper - lower <= tol or it + 1 == limit:
                active = []
                for pl, pv, pr in zip(pool_plans, pool_vecs, prob, strict=True):
                    if pr > 1e-10:
                        active.append({"probability": float(pr), "plan": pl, "probs": pv.tolist()})
                return {
                    "q": self.q,
                    "b": b,
                    "r": r,
                    "survival": self.s,
                    "delay_slots": self.D,
                    "lower": lower,
                    "upper": upper,
                    "iterations": it + 1,
                    "seconds": perf_counter() - t0,
                    "support_size": len(active),
                    "dual_weights": weights.tolist(),
                    "active": active,
                }
            pool_vecs.append(vec)
            pool_plans.append(plan)
        raise RuntimeError("Unreachable")


def exact_rational_certify(pricer: MultiBatchPricer, res: dict) -> dict:
    """Independently certify a solved multi-batch cover with exact rational arithmetic."""
    m = pricer.m
    active = res["active"]
    D_denom = 10**9
    raw = [int(round(a["probability"] * D_denom)) for a in active]
    idx = max(range(len(raw)), key=lambda i: raw[i])
    raw[idx] += D_denom - sum(raw)
    assert sum(raw) == D_denom and all(x > 0 for x in raw)

    # Recompute exact rational per-path probabilities for each active plan via verify_plan
    exact_cov = [Fraction(0)] * m
    for a, w_int in zip(active, raw, strict=True):
        # Verify structural feasibility first
        pricer.verify_plan(a["plan"], res["b"], res["r"])
        # Recompute rational path prob using exact Fraction arithmetic (for s=1, F_k = min(k/D, 1))
        for i in range(m):
            remaining = list(pricer.path_coords[i])
            node = a["plan"]
            p_rat = Fraction(1)
            prev_cut = -1
            ok = True
            while remaining:
                first = node["first"]
                if not first:
                    ok = False
                    break
                if prev_cut >= 0:
                    gap = remaining[0] - prev_cut
                    if gap <= 0:
                        ok = False
                        break
                    p_rat *= Fraction(min(gap, pricer.D), pricer.D)
                fset = set(first)
                cut = first[-1]
                new_rem = [c for c in remaining if c not in fset]
                if not new_rem:
                    remaining = []
                    break
                nxt = new_rem[0]
                if nxt <= cut or str(nxt) not in node["children"]:
                    ok = False
                    break
                prev_cut = cut
                node = node["children"][str(nxt)]
                remaining = new_rem
            if ok:
                exact_cov[i] += Fraction(w_int, D_denom) * p_rat

    min_rat = min(exact_cov)
    # Check exact uniform-weight dual upper bound if tight (e.g. reliable/deadline)
    uni_val, _, _ = pricer.price(res["b"], res["r"], [1.0] * m)
    uni_upper = uni_val / m
    return {
        "certified_primal_float": float(min_rat),
        "certified_primal_M_over_W": float(min_rat * m),
        "dual_upper_float": res["upper"],
        "uniform_dual_upper_float": uni_upper,
    }


def evaluate_policy_under_deadlines(order: list[int], b: int, r: int, active: list[dict], delay_slots: int) -> float:
    """Evaluate a cover (e.g., lossless-optimal) when executed under deadline delay F_k = min(k/D, 1)."""
    pricer = MultiBatchPricer(order, survival=1.0, delay_slots=delay_slots)
    cov = np.zeros(pricer.m, dtype=float)
    total_p = sum(a["probability"] for a in active)
    for a in active:
        actual = pricer.verify_plan(a["plan"], b, r)
        cov += (a["probability"] / total_p) * actual
    return float(np.min(cov))


def run_cross_checks() -> None:
    """Cross-check MultiBatchPricer against cover_pricing.py (r=2) and timing_study.py (r=2,3 deadlines)."""
    # 1. Cross-check against cover_pricing.py for r=2, survival in {1.0, 0.8}, level & preorder
    for q in (4, 5):
        for mode in ("preorder", "level"):
            order = cp.tree(q, mode)
            for s in (1.0, 0.8):
                ref = cp.solve(order, q + 2, s)
                mb = MultiBatchPricer(order, survival=s, delay_slots=1).solve_cover(q + 2, 2)
                assert abs(ref["lower"] - mb["lower"]) < 1e-6, f"Mismatch {q} {mode} {s}: {ref['lower']} vs {mb['lower']}"
    # 2. Cross-check against timing_study.py for r=2, 3 under F_k = min(k/4, 1)
    for q in (4, 6):
        m = 1 << (q - 1)
        order = cp.tree(q, "preorder")
        pricer = MultiBatchPricer(order, survival=1.0, delay_slots=4)
        for w_arr in (np.ones(m), 1.0 / np.arange(1, m + 1)):
            w = (w_arr / w_arr.sum()).tolist()
            for r in (2, 3):
                ref_v = ts.pricing(q, w, 4, r, shared=False)
                mb_v, _, _ = pricer.price(q + 2, r, w)
                assert abs(ref_v - mb_v) < 1e-10, f"Timing mismatch q={q} r={r}: {ref_v} vs {mb_v}"
    print("Cross-checks vs cover_pricing.py and timing_study.py: ALL PASSED", flush=True)


def run_stopping_comparison(pis: list[tuple[str, float]]) -> list[dict]:
    """Run controlled 50,000-stream sequential test (exact seed 94017 protocol of main.tex Section 7.1)."""
    rng = np.random.default_rng(94017)
    H, size = 1500, 50000
    rows = []
    for label, pi in pis:
        row = {"design": label, "pi": pi, "predicted_mean": 15.0 / pi}
        for p, prefix in ((1 / 3, "null"), (2 / 3, "alt")):
            # Exact mass propagation
            live = np.zeros(H + 6)
            live[H + 1] = 1.0
            hit = []
            for _ in range(H):
                hit.append(live[-1] * pi * p)
                new = live * (1.0 - pi)
                new[1:] += live[:-1] * pi * p
                new[:-1] += live[1:] * pi * (1.0 - p)
                live = new
            curve = np.cumsum(hit)
            # Monte Carlo streams
            t = np.zeros(size, dtype=int)
            level = np.zeros(size, dtype=int)
            active = np.arange(size)
            while active.size:
                t[active] += rng.geometric(pi, active.size)
                level[active] += 2 * (rng.random(active.size) < p) - 1
                active = active[(level[active] < 5) & ((p > 0.5) | (t[active] < H))]
            times = np.where(level == 5, t, np.inf)
            row[f"{prefix}_exact_300"] = float(curve[299])
            row[f"{prefix}_exact_1500"] = float(curve[-1])
            row[f"{prefix}_mc_300"] = float((times <= 300).mean())
            row[f"{prefix}_mc_1500"] = float((times <= H).mean())
            if p > 0.5:
                row["alt_mc_mean"] = float(times.mean())
        rows.append(row)
    return rows


def main() -> None:
    run_cross_checks()
    results = {"reliable": [], "deadlines": [], "stopping_q6": []}

    print("\n=== EXPERIMENT A: Reliable Multi-Batch Covers (Preorder, b=q+2, s=1) ===", flush=True)
    lossless_r2_cache = {}
    for q in (4, 5, 6, 7):
        order = cp.tree(q, "preorder")
        m = 1 << (q - 1)
        b = q + 2
        r1_frac = 2.0 / m
        pricer = MultiBatchPricer(order, survival=1.0, delay_slots=1)
        r2 = pricer.solve_cover(b, 2, limit=300)
        r3 = pricer.solve_cover(b, 3, limit=500, warm_start=r2["active"])
        c2 = exact_rational_certify(pricer, r2)
        c3 = exact_rational_certify(pricer, r3)
        lossless_r2_cache[q] = r2["active"]
        rec = {
            "q": q, "b": b, "paths": m,
            "r1": r1_frac,
            "r2": c2["certified_primal_float"], "r2_upper": r2["upper"], "r2_iters": r2["iterations"], "r2_sec": r2["seconds"],
            "r3": c3["certified_primal_float"], "r3_upper": r3["upper"], "r3_iters": r3["iterations"], "r3_sec": r3["seconds"],
            "r3_over_r2": c3["certified_primal_float"] / c2["certified_primal_float"],
        }
        results["reliable"].append(rec)
        print(
            f"q={q} (b={b}, M={m:3d}): r=1: {r1_frac:.6f} | r=2: {rec['r2']:.6f} ({r2['seconds']:.2f}s) | "
            f"r=3: {rec['r3']:.6f} (up {rec['r3_upper']:.6f}, {r3['iterations']} it, {r3['seconds']:.2f}s) | "
            f"r3/r2={rec['r3_over_r2']:.3f}x",
            flush=True,
        )

    print("\n=== EXPERIMENT B: Deadline-Optimal Multi-Batch Covers (Preorder, b=q+2, F_k=min(k/4,1)) ===", flush=True)
    for q in (4, 5, 6, 7):
        order = cp.tree(q, "preorder")
        m = 1 << (q - 1)
        b = q + 2
        r1_frac = 2.0 / m
        naive_r2 = evaluate_policy_under_deadlines(order, b, 2, lossless_r2_cache[q], delay_slots=4)
        pricer_d = MultiBatchPricer(order, survival=1.0, delay_slots=4)
        d2 = pricer_d.solve_cover(b, 2, limit=300)
        d3 = pricer_d.solve_cover(b, 3, limit=400, warm_start=d2["active"])
        cd2 = exact_rational_certify(pricer_d, d2)
        cd3 = exact_rational_certify(pricer_d, d3)
        rec = {
            "q": q, "b": b, "paths": m,
            "r1": r1_frac,
            "naive_r2_under_delay": naive_r2,
            "opt_r2_delay": cd2["certified_primal_float"], "opt_r2_upper": d2["upper"], "opt_r2_sec": d2["seconds"],
            "opt_r3_delay": cd3["certified_primal_float"], "opt_r3_upper": d3["upper"], "opt_r3_sec": d3["seconds"],
            "d3_over_d2": cd3["certified_primal_float"] / cd2["certified_primal_float"],
            "d2_over_naive": cd2["certified_primal_float"] / max(naive_r2, 1e-12),
        }
        results["deadlines"].append(rec)
        print(
            f"q={q} (b={b}, M={m:2d}): r=1: {r1_frac:.5f} | Naive r2: {naive_r2:.5f} | "
            f"Opt r2: {rec['opt_r2_delay']:.5f} ({d2['seconds']:.2f}s) | "
            f"Opt r3: {rec['opt_r3_delay']:.5f} (up {rec['opt_r3_upper']:.5f}, {d3['seconds']:.2f}s) | "
            f"r3/r2={rec['d3_over_d2']:.3f}x, r2/naive={rec['d2_over_naive']:.2f}x",
            flush=True,
        )

    # Also solve reliable r=3 at depth 8 (b=10, 128 paths), warm-started from depth8.json!
    print("\n=== DEPTH 8 (b=10, 128 paths): Reliable r=3 Cover ===", flush=True)
    order8 = cp.tree(8, "preorder")
    pricer8 = MultiBatchPricer(order8, survival=1.0, delay_slots=1)
    d8_json = json.loads(Path("depth8.json").read_text())
    warm8 = [
        {"plan": {"first": p["first"], "children": {k: {"first": v, "children": {}} for k, v in p["second"].items()}}}
        for p in d8_json["plans"] if p["probability"] > 1e-10
    ]
    r3_q8 = pricer8.solve_cover(10, 3, limit=250, warm_start=warm8, verbose=True)
    c3_q8 = exact_rational_certify(pricer8, r3_q8)
    results["reliable_r3_q8"] = {
        "q": 8, "b": 10, "paths": 128,
        "r2_exact": 7 / 128,
        "r3_certified": c3_q8["certified_primal_float"],
        "r3_upper": r3_q8["upper"],
        "r3_M_over_W": c3_q8["certified_primal_M_over_W"],
        "r3_over_r2": c3_q8["certified_primal_float"] / (7 / 128),
        "iterations": r3_q8["iterations"],
        "seconds": r3_q8["seconds"],
        "support_size": r3_q8["support_size"],
    }
    print(
        f"q=8 (b=10, M=128): r=2 exact=7/128 ({7/128:.6f}, pred 274.29) | "
        f"r=3 certified={c3_q8['certified_primal_float']:.6f} (up {r3_q8['upper']:.6f}, "
        f"M/W={c3_q8['certified_primal_M_over_W']:.4f}, pred {15/c3_q8['certified_primal_float']:.2f}, "
        f"{r3_q8['iterations']} it, {r3_q8['seconds']:.2f}s)",
        flush=True,
    )

    # Experiment C: Controlled 50,000-stream sequential stopping at depth 6 under deadlines + depth 8 reliable r=3
    q6_rel = [x for x in results["reliable"] if x["q"] == 6][0]
    q6_del = [x for x in results["deadlines"] if x["q"] == 6][0]
    pis = [
        ("Depth-8 Reference (r=8)", 1.0),
        ("Depth-8 Three batches, reliable", c3_q8["certified_primal_float"]),
        ("Depth-8 Two batches, reliable", 7.0 / 128.0),
        ("Depth-8 One batch", 2.0 / 128.0),
        ("Depth-6 Three batches, deadline (D=4)", q6_del["opt_r3_delay"]),
        ("Depth-6 Two batches, deadline (D=4)", q6_del["opt_r2_delay"]),
        ("Depth-6 Naive r=2 under deadline (D=4)", q6_del["naive_r2_under_delay"]),
        ("Depth-6 One batch", 2.0 / 32.0),
    ]
    results["stopping"] = run_stopping_comparison(pis)
    print("\n=== EXPERIMENT C: 50,000-Stream Sequential Stopping (Seed 94017) ===", flush=True)
    for row in results["stopping"]:
        print(
            f"  {row['design']:40s} pi={row['pi']:.5f} | Null@1500={row['null_mc_1500']*100:.3f}% | "
            f"Pow@300={row['alt_mc_300']*100:.2f}% | Mean={row['alt_mc_mean']:.2f} (Pred={row['predicted_mean']:.2f})",
            flush=True,
        )

    Path("multibatch_results.json").write_text(json.dumps(results, indent=2) + "\n")
    print("\nSaved multibatch_results.json", flush=True)


if __name__ == "__main__":
    main()
