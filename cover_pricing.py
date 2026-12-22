"""Two-batch path pricing with chronological expiry and independent reply loss."""
from __future__ import annotations

import argparse
from itertools import combinations
import json
from pathlib import Path
import random
from statistics import median
from time import perf_counter

import numpy as np
from scipy.optimize import linprog


def tree(depth, mode):
    nodes = list(range(1, 1 << depth))
    return nodes if mode == "level" else sorted(nodes, key=lambda i: bin(i)[2:])


def join(left, right, capacity):
    """Buying this vertex costs one. Entry k gives the best at most k reads."""
    result = [(0., 0)]
    for k in range(capacity):
        best, witness = 0., 0
        for j in range(k+1):
            value = left[j][0] + right[k-j][0]
            if value > best:
                best = value
                witness = left[j][1] | right[k-j][1]
        result.append((best, witness))
    return result


def price(order, b, weights, survival=1.):
    """Return best weight, first/second completion masks and a feasible cut."""
    m = len(weights)
    if not 0 < survival <= 1 or not 1 <= b <= len(order) or len(order) != 2*m-1:
        raise ValueError("Bad survival, budget or dimension")
    seen = {0}
    for v in order:
        if v//2 not in seen or v in seen or not 1 <= v <= len(order):
            raise ValueError("Invalid chronological order")
        seen.add(v)
    # Values for a single remaining batch in any untouched subtree.
    single = {}
    for v in reversed(order):
        if v >= m:
            single[v] = [(0., 0)] + [(weights[v-m], 1 << (v-m))]*b
        else:
            single[v] = join(single[2*v], single[2*v+1], b)
    optimum, chosen = single[1][b]
    answer = (survival*optimum, chosen, 0, len(order))
    for c in range(1, b):
        table = {}
        early = 0
        # A subtree whose root is later than the cut gets an independent
        # second-batch budget: only one such subtree can be reached.
        for v in order:
            gain, mask = single[v][b-c]
            table[v] = [(survival**2*gain, mask)]*(c+1)
        for t, v in enumerate(order, 1):
            if v >= m:
                early |= 1 << (v-m)
                table[v] = [(0., 0)] + [(survival*weights[v-m], 1 << (v-m))]*c
                v //= 2
            while v:
                table[v] = join(table[2*v], table[2*v+1], c)
                v //= 2
            gain, mask = table[1][c]
            if gain > answer[0]:
                answer = gain, mask & early, mask & ~early, t
    return answer


def schedule(order, b, first, second, cut):
    """Decode a dual witness into a first request and contingent second requests."""
    k = (len(order)+1)//2
    pos = {v: i for i, v in enumerate(order)}
    prefix, tails = set(), {}
    for i in range(k):
        if not ((first | second) >> i) & 1:
            continue
        v = k+i
        suffix = []
        while v:
            if pos[v] < cut:
                prefix.add(pos[v])
            else:
                suffix.append(pos[v])
            v //= 2
        if bool(suffix) != bool(second & (1 << i)):
            raise AssertionError("Incorrect completion round")
        if suffix:
            tails.setdefault(min(suffix), set()).update(suffix)
    if len(prefix)+max(map(len, tails.values()), default=0) > b:
        raise AssertionError("Chronological schedule exceeds read cap")
    return sorted(prefix), {str(i): sorted(coords) for i, coords in tails.items()}


def row(m, a, z, survival):
    return np.array([survival*((a >> i) & 1)+survival**2*((z >> i) & 1) for i in range(m)])


def solve(order, b, survival, limit=256):
    """Column generation. Lower and upper bound the guaranteed retained fraction."""
    m = (len(order)+1)//2
    if b < m.bit_length():
        raise ValueError("Budget below depth")
    pool = [(1 << i, 0, len(order)) for i in range(m)]
    for iteration in range(limit):
        data = np.array([row(m, a, z, survival) for a, z, _ in pool])
        lp = linprog(np.ones(len(pool)), A_ub=-data.T, b_ub=-np.ones(m), method="highs")
        if not lp.success:
            raise ArithmeticError(lp.message)
        prob = np.maximum(lp.x, 0.)
        prob /= prob.sum()
        weights = np.maximum(-lp.ineqlin.marginals, 0.)
        weights /= weights.sum()
        value, a, z, cut = price(order, b, weights.tolist(), survival)
        schedule(order, b, a, z, cut)
        lower = float(min(prob @ data))
        if value < lower-1e-8:
            raise AssertionError("Inconsistent primal and dual")
        if value-lower <= 1e-8 or iteration+1 == limit:
            plans = []
            for (u, w, t), p in zip(pool, prob, strict=True):
                if p > 0:
                    first, second = schedule(order, b, u, w, t)
                    plans.append(dict(probability=p, first=first, second=second,
                                      early=u, late=w))
            return dict(lower=lower, upper=value, iterations=iteration+1,
                        weights=weights.tolist(), plans=plans)
        pool.append((a, z, cut))


def enumerate_columns(order, b, survival):
    """Independent small case check. Enumerate path subsets, then all prefix lengths."""
    m = (len(order)+1)//2
    paths = [{order.index(v >> j) for j in range(v.bit_length())} for v in range(m, 2*m)]
    for n in range(1, m+1):
        for selected in combinations(range(m), n):
            union = sorted(set().union(*(paths[i] for i in selected)))
            for c in range(1, min(b, len(union))+1):
                requirement, coeff = {}, np.zeros(m)
                for i in selected:
                    remainder = paths[i].difference(union[:c])
                    if remainder:
                        requirement.setdefault(min(remainder), set()).update(remainder)
                    coeff[i] = survival**(1+bool(remainder))
                if c + max(map(len, requirement.values()), default=0) <= b:
                    yield coeff


def loss_check():
    """Verify the finite counts in the proof and compare to a separate LP."""
    order = tree(4, "preorder")
    cols = np.array(list(enumerate_columns(order, 6, .5)))
    early, late = cols == .5, cols == .25
    for u, v in zip(early, late, strict=True):
        a, d = v[:4].sum(), v[4:].sum()
        assert ((u.sum() == 2 and a+d == 0)
                or (u.sum() == 1 and a+d <= 2)
                or (u.sum() == 0 and (d <= 2 or a == 0)))
    grid = []
    for s in sorted({i/40 for i in range(1, 41)} | {1/3}):
        table = s*early + s*s*late
        full = linprog(np.ones(len(table)), A_ub=-table.T, b_ub=-np.ones(8), method="highs")
        bound = max(s/4, s*s/(1+s), 2*s*s/3)
        if not full.success or abs(1/full.fun-bound) > 1e-8:
            raise AssertionError("Loss envelope disagrees with direct LP")
        grid.append(dict(s=s, direct=1/full.fun, predicted=bound))
    return dict(columns=len(cols), grid=grid)


def audit():
    rng = random.Random(1612)
    comparisons = 0
    cases = []
    for q in range(1, 5):
        for mode in ("level", "preorder"):
            order = tree(q, mode)
            for b in range(q, min(2*q, len(order))+1):
                for survive in (1., .8, .6):
                    cols = np.array(list(enumerate_columns(order, b, survive)))
                    result = solve(order, b, survive)
                    full = linprog(np.ones(len(cols)), A_ub=-cols.T,
                                   b_ub=-np.ones(cols.shape[1]), method="highs")
                    if not full.success or abs(1/full.fun-result["lower"]) > 1e-8:
                        raise AssertionError("Disagreement with direct LP")
                    for _ in range(8):
                        weights = [rng.random() for _ in range(cols.shape[1])]
                        val, a, z, t = price(order, b, weights, survive)
                        schedule(order, b, a, z, t)
                        if abs(val-max(cols @ weights)) > 1e-9:
                            raise AssertionError("Pricing disagrees with subset enumeration")
                        comparisons += 1
                    cases.append(dict(q=q, mode=mode, b=b, survival=survive, **result))
    return {"checks": comparisons, "cases": cases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = audit()
    report["loss"] = loss_check()
    report["larger"] = []
    for q in range(5, 8):
        order = tree(q, "preorder")
        t = perf_counter()
        res = solve(order, q+2, 1.)
        report["larger"].append(dict(q=q, b=q+2, seconds=perf_counter()-t, **res))
        print(q, res["iterations"], res["lower"], res["upper"], flush=True)
    rng = random.Random(1612)
    report["timings"] = []
    for depth in range(4, 11):
        order = tree(depth, "preorder")
        samples = []
        for _ in range(5):
            weights = [rng.random() for _ in range(1 << (depth-1))]
            t = perf_counter()
            val, a, z, cut = price(order, depth+2, weights)
            samples.append((perf_counter()-t)*1000)
            schedule(order, depth+2, a, z, cut)
        report["timings"].append(dict(depth=depth, timings_ms=samples))
        print(depth, median(samples), flush=True)
    args.output.write_text(json.dumps(report, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
