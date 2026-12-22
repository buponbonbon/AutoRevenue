"""SOTA baseline benchmark suite for expiring chronological probe scheduling.

Compares our exact bounded-horizon cut-sweep compiler (Theorem 4) and O(q) Shifted-Spine Lottery
(Theorem 3) against five published SOTA baseline paradigms adapted to the identical expiring
chronological observation contract:
  1. BFS-Level (Round-Optimal Breadth-First Order; Branzei et al., EC '21 / Corollary 2)
  2. Lossless-CG (Maximin Inspection Game ignoring delay; Dahan et al., OR '22; Bahamondes & Dahan, EC '25)
  3. StochProbe-Greedy (Adaptive Stochastic Probing / Submodular Greedy Cover; Gupta et al., SODA '17; Ghuge et al., OR '24)
  4. Dist-Greedy (Distributional Prefix-and-Pack Tree Search; Hellerstein et al., WAOA '22; Dinitz & Dong, 2026)
  5. EXP3-Bandit (Adversarial Online Schedule Bandit; Auer et al., SIAM J. Comput. '02; Tsuchiya et al., ICML '24)

Run from research/manuscript with Python 3.10+, numpy, scipy:
    python sota_baselines.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.optimize import linprog

import cover_pricing as cp
import multi_batch_cover as mbc


def _solve_master_lp_maximin(cols: np.ndarray) -> tuple[float, np.ndarray, np.ndarray]:
    """Given M x K column matrix (entry D_{p,u} in [0,1]), solve max_a min_p (D a)_p.

    Returns (best_min_pi, weights_a, dual_y_normalized).
    """
    M, K = cols.shape
    # Variables: [a_0..a_{K-1}, z] maximize z s.t. -D a + z <= 0, sum(a) = 1, a >= 0, z >= 0
    c = np.zeros(K + 1)
    c[K] = -1.0
    A_ub = np.hstack([-cols, np.ones((M, 1))])
    b_ub = np.zeros(M)
    A_eq = np.zeros((1, K + 1))
    A_eq[0, :K] = 1.0
    b_eq = np.array([1.0])
    bounds = [(0.0, None)] * (K + 1)
    res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
    assert res.success, f"Master LP failed: {res.message}"
    a = np.maximum(0.0, res.x[:K])
    a /= a.sum()
    z = float((cols @ a).min())
    # Dual weights on path constraints (nonnegative, normalized to sum 1)
    y = np.maximum(0.0, -res.ineqlin.marginals)
    if y.sum() <= 1e-15:
        y = np.ones(M) / M
    else:
        y /= y.sum()
    return z, a, y


def _greedy_submodular_oracle(pricer: mbc.MultiBatchPricer, b: int, weights: np.ndarray) -> np.ndarray:
    """Faithful adaptive greedy stochastic probing oracle (Gupta et al. SODA '17 / Ghuge et al. OR '24)
    for r=2 chronological batches under deadlines F_k = min(k/D, 1).

    In batch 1, greedily grows a rooted prefix tree one node at a time by maximizing immediate
    expected weighted completion per added read (considering myopic greedy batch-2 packing on each
    unexpired frontier subtree). Returns exact per-path timely completion vector D_{., u} in [0, 1]^M.
    """
    M = pricer.m
    n = pricer.n
    pos = pricer.pos
    path_coords = pricer.path_coords
    s = pricer.s

    # Map node -> list of paths passing through node, and path -> heap nodes
    path_nodes = []
    node_paths: dict[int, list[int]] = {v: [] for v in range(1, n + 1)}
    for i in range(M):
        v = M + i
        nds = []
        while v:
            nds.append(v)
            node_paths[v].append(i)
            v //= 2
        nds.reverse()
        path_nodes.append(nds)

    def eval_first_batch_greedy_tail(first_nodes: set[int]) -> tuple[float, np.ndarray]:
        c = len(first_nodes)
        if c == 0 or c > b:
            return 0.0, np.zeros(M)
        cut = max(pos[v] for v in first_nodes)
        rem_b = b - c
        vec = np.zeros(M)
        # Group paths by their earliest unobserved node after batch 1
        frontier_groups: dict[int, list[tuple[int, list[int]]]] = {}
        for i in range(M):
            rem = [v for v in path_nodes[i] if v not in first_nodes]
            if not rem:
                vec[i] = s
                continue
            entry = rem[0]
            if pos[entry] <= cut:
                # Expired before batch 1 completed
                continue
            frontier_groups.setdefault(entry, []).append((i, rem))

        # Inside each frontier subtree independently, greedily pack paths by weight / marginal reads
        for entry, items in frontier_groups.items():
            f_mult = s * s * pricer.F(pos[entry] - cut)
            if f_mult <= 0.0 or rem_b <= 0:
                continue
            used: set[int] = set()
            chosen: list[int] = []
            remaining = list(items)
            while remaining:
                best_ratio = -1.0
                best_idx = -1
                best_add = None
                for idx, (pi, rnodes) in enumerate(remaining):
                    add = [u for u in rnodes if u not in used]
                    if len(used) + len(add) <= rem_b:
                        cost = max(1, len(add))
                        ratio = float(weights[pi]) / cost
                        if ratio > best_ratio:
                            best_ratio = ratio
                            best_idx = idx
                            best_add = add
                if best_idx < 0:
                    break
                pi, _ = remaining.pop(best_idx)
                used.update(best_add)
                chosen.append(pi)
            for pi in chosen:
                vec[pi] = f_mult
        return float(weights @ vec), vec

    # Start with single-batch greedy (no feedback) as baseline candidate
    best_val = -1.0
    best_vec = np.zeros(M)
    # Single-batch greedy packing from root
    used_single: set[int] = set()
    vec_single = np.zeros(M)
    rem_all = list(range(M))
    while rem_all:
        best_r = -1.0
        best_k = -1
        best_add = None
        for idx, pi in enumerate(rem_all):
            add = [u for u in path_nodes[pi] if u not in used_single]
            if len(used_single) + len(add) <= b:
                r_score = float(weights[pi]) / max(1, len(add))
                if r_score > best_r:
                    best_r = r_score
                    best_k = idx
                    best_add = add
        if best_k < 0:
            break
        pi = rem_all.pop(best_k)
        used_single.update(best_add)
        vec_single[pi] = s
    best_val = float(weights @ vec_single)
    best_vec = vec_single

    # Adaptive myopic greedy expansion of batch-1 prefix tree (rooted at 1)
    first_set: set[int] = {1}
    val, vec = eval_first_batch_greedy_tail(first_set)
    if val > best_val:
        best_val, best_vec = val, vec

    while len(first_set) < b - 1:
        # Candidate nodes whose parent is already in first_set
        cands = []
        for v in first_set:
            if v < M:
                for ch in (2 * v, 2 * v + 1):
                    if ch not in first_set:
                        cands.append(ch)
        if not cands:
            break
        step_best_val = -1.0
        step_best_node = -1
        step_best_vec = None
        for cand in cands:
            v_try, vec_try = eval_first_batch_greedy_tail(first_set | {cand})
            if v_try > step_best_val + 1e-15:
                step_best_val = v_try
                step_best_node = cand
                step_best_vec = vec_try
        if step_best_val <= val + 1e-12:
            # Stop greedy expansion if no strictly positive myopic gain
            break
        first_set.add(step_best_node)
        val = step_best_val
        if step_best_val > best_val:
            best_val = step_best_val
            best_vec = step_best_vec

    return best_vec


def _dist_greedy_oracle(pricer: mbc.MultiBatchPricer, b: int, weights: np.ndarray) -> np.ndarray:
    """Distributional prefix-and-pack greedy tree heuristic (Hellerstein et al. WAOA '22; Dinitz & Dong 2026)
    matching timing_study.greedy: tests every affordable complete level prefix h=0..q-1 and greedily packs
    remaining routes in descending weight order subject to chronological non-expiration and read cap b.
    """
    M = pricer.m
    pos = pricer.pos
    s = pricer.s
    path_nodes = []
    for i in range(M):
        v = M + i
        nds = []
        while v:
            nds.append(v)
            v //= 2
        nds.reverse()
        path_nodes.append(nds)

    best_val = -1.0
    best_vec = np.zeros(M)
    order_paths = sorted(range(M), key=lambda i: (-float(weights[i]), i))

    for h in range(pricer.q):
        prefix_count = (1 << h) - 1
        cap = b - prefix_count
        if cap < pricer.q - h:
            break
        prefix_nodes = set(range(1, 1 << h)) if h > 0 else set()
        cut = max((pos[v] for v in prefix_nodes), default=-1)
        used_by_entry: dict[int, set[int]] = {}
        vec = np.zeros(M)
        for pi in order_paths:
            rem = path_nodes[pi][h:]
            entry = rem[0]
            if h > 0 and pos[entry] <= cut:
                continue
            grp = used_by_entry.setdefault(entry, set())
            new_union = grp.union(rem)
            if len(new_union) <= cap:
                grp.update(rem)
                vec[pi] = (s * s * pricer.F(pos[entry] - cut)) if h > 0 else s
        val = float(weights @ vec)
        if val > best_val:
            best_val = val
            best_vec = vec
    return best_vec


def solve_oracle_cover(pricer: mbc.MultiBatchPricer, b: int, oracle_fn, max_iters: int = 120) -> dict:
    """Wrap any SOTA scheduling oracle inside exact master-LP column generation (best possible
    randomized fractional cover attainable by that SOTA oracle)."""
    M = pricer.m
    # Seed with single-path covers so master LP is immediately feasible
    col_list = []
    seen = set()
    for i in range(M):
        v = np.zeros(M)
        v[i] = pricer.s
        key = tuple(np.round(v, 10))
        if key not in seen:
            seen.add(key)
            col_list.append(v)
    # Add uniform-weight oracle column
    v0 = oracle_fn(pricer, b, np.ones(M) / M)
    k0 = tuple(np.round(v0, 10))
    if k0 not in seen:
        seen.add(k0)
        col_list.append(v0)

    for it in range(max_iters):
        cols = np.column_stack(col_list)
        z, a, y = _solve_master_lp_maximin(cols)
        # Query SOTA oracle on current dual weights y (plus slight deterministic perturbation if stalled)
        cand = oracle_fn(pricer, b, y)
        val = float(y @ cand)
        if val <= z + 1e-9:
            break
        key = tuple(np.round(cand, 10))
        if key in seen:
            break
        seen.add(key)
        col_list.append(cand)

    cols = np.column_stack(col_list)
    z, a, y = _solve_master_lp_maximin(cols)
    # Also report single deterministic schedule (uniform weights) value on average & worst case
    det_vec = oracle_fn(pricer, b, np.ones(M) / M)
    return {
        "randomized_min_pi": float(z),
        "deterministic_mean_pi": float(det_vec.mean()),
        "deterministic_min_pi": float(det_vec.min()),
        "columns_generated": len(col_list),
        "weights": a.tolist(),
        "cols": cols,
    }


def eval_lossless_under_delay(q: int, b: int, r: int, delay_slots: int = 4) -> float:
    """Solve Lossless-CG (Dahan et al. OR '22 / Bahamondes & Dahan EC '25) with D=1,
    then evaluate its exact worst-case timely retention under delivery deadline F_k = min(k/D, 1)."""
    order_pre = cp.tree(q, "preorder")
    pricer_lossless = mbc.MultiBatchPricer(order_pre, survival=1.0, delay_slots=1)
    sol_lossless = pricer_lossless.solve_cover(b, r, limit=400)
    pricer_d = mbc.MultiBatchPricer(order_pre, survival=1.0, delay_slots=delay_slots)
    cov = np.zeros(pricer_d.m)
    for pl in sol_lossless["active"]:
        vec_d = pricer_d.verify_plan(pl["plan"], b, r)
        cov += pl["probability"] * vec_d
    return float(cov.min())


def run_exp3_stopping_test(
    cols: np.ndarray,
    worst_path_idx: int,
    horizon_null: int = 1500,
    horizon_power: int = 300,
    size: int = 50000,
    seed: int = 94017,
) -> dict:
    """Evaluate online EXP3 adversarial schedule bandit (Auer et al., SIAM J. Comput. 2002) in
    controlled 50,000-stream sequential SLA stopping against the worst-case route.

    At each incident t, EXP3 draws arm k_t ~ p_t over K candidate schedules (reward r_t = 1 if
    the realized route completes, 0 otherwise) while the evidence martingale updates whenever
    the incident's terminal retry bit is observed (exact same stopping threshold 32, p0=1/3, p1=2/3).
    """
    M, K = cols.shape
    # Candidate completion probabilities on the fixed adversarial route
    arm_pi = cols[worst_path_idx, :]  # shape (K,)
    # Standard EXP3 learning rate for horizon T=300 (min(1, sqrt(K ln K / ((e-1) T))))
    gamma = min(0.5, math.sqrt(K * math.log(max(2, K)) / ((math.e - 1.0) * horizon_power)))
    eta = gamma / K

    rng = np.random.default_rng(seed)

    def sim_exp3(p_true: float, max_t: int, uncensored: bool) -> tuple[float, float]:
        # Vectorized across chunks of 2,500 streams for speed & exactness
        chunk = 2500
        stop_times = np.full(size, np.inf, dtype=np.float64)
        for start in range(0, size, chunk):
            bs = min(chunk, size - start)
            log_w = np.zeros((bs, K), dtype=np.float64)
            level = np.zeros(bs, dtype=np.int32)
            active = np.arange(bs)
            t = 0
            while active.size > 0:
                t += 1
                if not uncensored and t > max_t:
                    break
                # Safeguard cap for uncensored streams (never hit in practice)
                if uncensored and t > 20000:
                    break
                lw = log_w[active]
                lw -= lw.max(axis=1, keepdims=True)
                w = np.exp(lw)
                probs = (1.0 - gamma) * (w / w.sum(axis=1, keepdims=True)) + (gamma / K)
                # Sample arms
                cdf = np.cumsum(probs, axis=1)
                cdf[:, -1] = 1.0
                u = rng.random(active.size)[:, None]
                arms = (u > cdf).sum(axis=1)
                p_chosen = probs[np.arange(active.size), arms]
                pi_drawn = arm_pi[arms]
                obs = rng.random(active.size) < pi_drawn
                # EXP3 unbiased reward update (reward = 1 if observed else 0)
                if obs.any():
                    obs_idx = np.where(obs)[0]
                    log_w[active[obs_idx], arms[obs_idx]] += eta / p_chosen[obs_idx]
                    # Martingale update on observed outcomes
                    succ = rng.random(obs_idx.size) < p_true
                    level[active[obs_idx]] += np.where(succ, 1, -1)
                    hit = level[active[obs_idx]] >= 5
                    if hit.any():
                        hit_global = start + active[obs_idx[hit]]
                        stop_times[hit_global] = t
                active = active[level[active] < 5]
        rate_at_h = float((stop_times <= max_t).mean() * 100.0)
        mean_t = float(stop_times.mean()) if uncensored else float("nan")
        return rate_at_h, mean_t

    null_pct, _ = sim_exp3(1.0 / 3.0, horizon_null, uncensored=False)
    power_pct, mean_alt = sim_exp3(2.0 / 3.0, horizon_power, uncensored=True)
    return {
        "K_arms": int(K),
        "gamma": float(gamma),
        "null_pct": null_pct,
        "power_pct": power_pct,
        "mean_alt": mean_alt,
    }


def run_stopping_exact_pi(pi: float, rng: np.random.Generator, h_null: int = 1500, h_pow: int = 300, size: int = 50000) -> dict:
    res = {"pi": pi, "predicted_mean": 15.0 / pi}
    for p, name, H in ((1.0 / 3.0, "null", h_null), (2.0 / 3.0, "alt", h_pow)):
        t = np.zeros(size, dtype=np.int64)
        level = np.zeros(size, dtype=np.int64)
        active = np.arange(size)
        while active.size:
            t[active] += rng.geometric(pi, active.size)
            level[active] += 2 * (rng.random(active.size) < p) - 1
            active = active[(level[active] < 5) & ((p > 0.5) | (t[active] < H))]
        times = np.where(level == 5, t, np.inf)
        if name == "null":
            res["null_pct"] = float((times <= H).mean() * 100.0)
        else:
            res["power_pct"] = float((times <= H).mean() * 100.0)
            res["mean_alt"] = float(times.mean())
    return res


def _worker_task(job: tuple) -> tuple[str, dict]:
    """Run one independent SOTA baseline solve in a worker process (up to 8 parallel workers)."""
    kind, q, b, r, delay_slots = job
    t0 = perf_counter()
    if kind == "ours":
        pr = mbc.MultiBatchPricer(cp.tree(q, "preorder"), survival=1.0, delay_slots=delay_slots)
        sol = pr.solve_cover(b, r, limit=400)
        out = {"val": float(sol["lower"]), "upper": float(sol["upper"]), "sec": perf_counter() - t0}
        if q == 6 and r == 2:
            supp_cols = np.column_stack([pr.verify_plan(pl["plan"], b, 2) for pl in sol["active"]])
            out["supp_cols"] = supp_cols.tolist()
        return f"{kind}_q{q}_r{r}", out
    if kind == "bfs_level":
        pr = mbc.MultiBatchPricer(cp.tree(q, "level"), survival=1.0, delay_slots=delay_slots)
        sol = pr.solve_cover(b, r, limit=400)
        return f"{kind}_q{q}_r{r}", {"val": float(sol["lower"]), "upper": float(sol["upper"]), "sec": perf_counter() - t0}
    if kind == "lossless_cg":
        pr_ll = mbc.MultiBatchPricer(cp.tree(q, "preorder"), survival=1.0, delay_slots=1)
        sol_ll = pr_ll.solve_cover(b, r, limit=(260 if (q == 7 and r == 3) else 400))
        pr_d = mbc.MultiBatchPricer(cp.tree(q, "preorder"), survival=1.0, delay_slots=delay_slots)
        cov = np.zeros(pr_d.m)
        for pl in sol_ll["active"]:
            cov += pl["probability"] * pr_d.verify_plan(pl["plan"], b, r)
        return f"{kind}_q{q}_r{r}", {"val": float(cov.min()), "sec": perf_counter() - t0}
    if kind == "stochprobe":
        pr = mbc.MultiBatchPricer(cp.tree(q, "preorder"), survival=1.0, delay_slots=delay_slots)
        res = solve_oracle_cover(pr, b, _greedy_submodular_oracle, max_iters=100)
        return f"{kind}_q{q}_r{r}", {
            "val": float(res["randomized_min_pi"]),
            "det_mean": float(res["deterministic_mean_pi"]),
            "sec": perf_counter() - t0,
        }
    if kind == "dist_greedy":
        pr = mbc.MultiBatchPricer(cp.tree(q, "preorder"), survival=1.0, delay_slots=delay_slots)
        res = solve_oracle_cover(pr, b, _dist_greedy_oracle, max_iters=100)
        return f"{kind}_q{q}_r{r}", {
            "val": float(res["randomized_min_pi"]),
            "det_mean": float(res["deterministic_mean_pi"]),
            "sec": perf_counter() - t0,
        }
    raise ValueError(kind)


def main() -> None:
    from concurrent.futures import ProcessPoolExecutor
    import os

    n_workers = min(8, os.cpu_count() or 1)
    print(f"=== SOTA BASELINE COMPARISON UNDER F_k = min(k/4, 1) (b = q+2) using {n_workers} parallel workers ===", flush=True)

    # Reuse already-certified exact q=7 ours_r3 from multibatch_results.json if present (identical LP)
    mbc_cache = {}
    mbc_path = Path("multibatch_results.json")
    if mbc_path.exists():
        raw_mb = json.loads(mbc_path.read_text())
        for row in raw_mb.get("deadlines", []):
            mbc_cache[row["q"]] = row

    jobs = []
    for q in (7, 6, 5, 4):
        b = q + 2
        if not (q == 7 and 7 in mbc_cache):
            jobs.append(("ours", q, b, 3, 4))
        jobs.append(("ours", q, b, 2, 4))
        jobs.append(("bfs_level", q, b, 2, 4))
        jobs.append(("lossless_cg", q, b, 2, 4))
        jobs.append(("lossless_cg", q, b, 3, 4))
        jobs.append(("stochprobe", q, b, 2, 4))
        jobs.append(("dist_greedy", q, b, 2, 4))

    t_all = perf_counter()
    results_map: dict[str, dict] = {}
    with ProcessPoolExecutor(max_workers=n_workers) as pool:
        for key, val in pool.map(_worker_task, jobs):
            results_map[key] = val
            print(f"  done {key:20s}: {val['val']*100:5.2f}% ({val['sec']:.1f}s)", flush=True)

    if 7 in mbc_cache:
        results_map["ours_q7_r3"] = {"val": float(mbc_cache[7]["opt_r3_delay"]), "sec": 0.0}

    deadline_table = []
    for q in (4, 5, 6, 7):
        b = q + 2
        m = 1 << (q - 1)
        row = {
            "q": q,
            "b": b,
            "paths": m,
            "ours_cutsweep_r2_pct": results_map[f"ours_q{q}_r2"]["val"] * 100.0,
            "ours_cutsweep_r3_pct": results_map[f"ours_q{q}_r3"]["val"] * 100.0,
            "sota_bfs_level_r2_pct": results_map[f"bfs_level_q{q}_r2"]["val"] * 100.0,
            "sota_lossless_cg_r2_pct": results_map[f"lossless_cg_q{q}_r2"]["val"] * 100.0,
            "sota_lossless_cg_r3_pct": results_map[f"lossless_cg_q{q}_r3"]["val"] * 100.0,
            "sota_stochprobe_greedy_r2_pct": results_map[f"stochprobe_q{q}_r2"]["val"] * 100.0,
            "sota_dist_greedy_r2_pct": results_map[f"dist_greedy_q{q}_r2"]["val"] * 100.0,
            "sota_dist_greedy_det_mean_pct": results_map[f"dist_greedy_q{q}_r2"]["det_mean"] * 100.0,
            "sota_stochprobe_det_mean_pct": results_map[f"stochprobe_q{q}_r2"]["det_mean"] * 100.0,
            "one_batch_pct": (2.0 / m) * 100.0,
        }
        deadline_table.append(row)
        print(
            f"SUMMARY q={q} (b={b}): "
            f"Ours(r=3)={row['ours_cutsweep_r3_pct']:5.2f}% | "
            f"Ours(r=2)={row['ours_cutsweep_r2_pct']:5.2f}% | "
            f"BFS-Lvl(r=2)={row['sota_bfs_level_r2_pct']:5.2f}% | "
            f"StochProbe(r=2)={row['sota_stochprobe_greedy_r2_pct']:5.2f}% | "
            f"Dist-Gr(r=2)={row['sota_dist_greedy_r2_pct']:5.2f}% | "
            f"Lossless-CG(r=2/3)={row['sota_lossless_cg_r2_pct']:5.2f}%/{row['sota_lossless_cg_r3_pct']:5.2f}%",
            flush=True,
        )

    print(f"\nAll q=4..7 deadline SOTA solves finished in {perf_counter()-t_all:.1f}s ({n_workers} workers).", flush=True)
    print("\n=== 50,000-STREAM SEQUENTIAL STOPPING SOTA COMPARISON AT q=6, b=8, F_k=min(k/4,1) ===", flush=True)
    rng_np = np.random.default_rng(94017)
    stopping_sota = []
    for key, label, pi_val in [
        ("ours_r3", "Cut-Sweep Opt r=3 (Ours)", results_map["ours_q6_r3"]["val"]),
        ("ours_r2", "Cut-Sweep Opt r=2 (Ours)", results_map["ours_q6_r2"]["val"]),
        ("bfs_r2", "BFS-Level Opt r=2 (Branzei '21)", results_map["bfs_level_q6_r2"]["val"]),
        ("stochprobe_r2", "StochProbe-Greedy r=2 (Ghuge '24)", results_map["stochprobe_q6_r2"]["val"]),
        ("dist_greedy_r2", "Dist-Greedy r=2 (Hellerstein '22)", results_map["dist_greedy_q6_r2"]["val"]),
        ("lossless_r2", "Lossless-CG r=2 (Dahan '22)", results_map["lossless_cg_q6_r2"]["val"]),
        ("lossless_r3", "Lossless-CG r=3 (Dahan '22)", results_map["lossless_cg_q6_r3"]["val"]),
    ]:
        st = run_stopping_exact_pi(pi_val, rng_np, h_null=1500, h_pow=300, size=50000)
        st["id"] = key
        st["label"] = label
        stopping_sota.append(st)
        print(
            f"  {label:36s} | pi={pi_val*100:5.2f}% | Null={st['null_pct']:.3f}% | "
            f"Power@300={st['power_pct']:5.2f}% | Mean={st['mean_alt']:6.2f} (Pred={st['predicted_mean']:6.2f})",
            flush=True,
        )

    # SOTA Baseline 5: Online EXP3 Bandit over the exact optimal r=2 support pool at q=6 (worst-case route)
    supp_cols = np.array(results_map["ours_q6_r2"]["supp_cols"], dtype=float)
    worst_p = int(np.argmin(supp_cols.mean(axis=1)))
    t0 = perf_counter()
    exp3_res = run_exp3_stopping_test(supp_cols, worst_p, horizon_null=1500, horizon_power=300, size=50000, seed=94017)
    exp3_res["id"] = "exp3_bandit_r2"
    exp3_res["label"] = "EXP3 Online Bandit r=2 (Auer '02)"
    exp3_res["uniform_pool_pi_on_worst"] = float(supp_cols[worst_p].mean())
    exp3_res["elapsed_s"] = perf_counter() - t0
    stopping_sota.append(exp3_res)
    print(
        f"  {exp3_res['label']:36s} | K={exp3_res['K_arms']:2d} arms | Null={exp3_res['null_pct']:.3f}% | "
        f"Power@300={exp3_res['power_pct']:5.2f}% | Mean={exp3_res['mean_alt']:6.2f} ({exp3_res['elapsed_s']:.1f}s)",
        flush=True,
    )

    out = {
        "parallel_workers": n_workers,
        "deadline_comparison_q4_to_q7": deadline_table,
        "stopping_sota_q6_b8_delay4": stopping_sota,
    }
    Path("sota_benchmark_results.json").write_text(json.dumps(out, indent=2) + "\n")
    print("\nSaved sota_benchmark_results.json", flush=True)


if __name__ == "__main__":
    main()
