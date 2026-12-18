"""Generate publication-grade vector figures for Theorem 3 (reversal.pdf) and Theorem 4 (multibatch.pdf).

Run from research/manuscript after order_reversal.py and multi_batch_cover.py:
    python generate_figures.py [--only reversal|multibatch]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

import cover_pricing as cp
import order_reversal as orv

plt.rcParams.update({
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "font.size": 8.5,
    "axes.titlesize": 9.0,
    "axes.labelsize": 8.5,
    "xtick.labelsize": 8.0,
    "ytick.labelsize": 8.0,
    "legend.fontsize": 7.5,
    "axes.spines.top": False,
    "axes.spines.right": False,
})


def make_reversal_figure() -> None:
    cert = json.loads(Path("crossover_d4_q8.json").read_text())

    # Panel a: Asymptotic ratio K_pre(delta) / K_lvl(delta) for delta = 0..64
    deltas = np.arange(0, 65)
    k_pre = np.array([orv.k_preorder(int(d)) for d in deltas], dtype=float)
    k_lvl = np.array([orv.k_level(int(d))[0] for d in deltas], dtype=float)
    ratios = k_pre / k_lvl

    # Panel b: Finite-depth M / W_2(T, q + 4) at surplus delta = 4
    # Exact LP values for q=4..7 (plus certified q=8 from crossover_d4_q8.json)
    qs_lp = [4, 5, 6, 7, 8]
    pre_lp = []
    lvl_lp = []
    for q in qs_lp:
        m = 1 << (q - 1)
        if q < 8:
            rp = cp.solve(cp.tree(q, "preorder"), q + 4, 1.0, limit=600)
            rl = cp.solve(cp.tree(q, "level"), q + 4, 1.0, limit=600)
            pre_lp.append(rp["lower"] * m)
            lvl_lp.append(min(13.0, rl["lower"] * m))
        else:
            pre_lp.append(cert["preorder_primal_M_over_W"])
            lvl_lp.append(13.0)

    qs_spine = list(range(4, 41))
    spine_vals = [float(orv.shifted_spine_lower_bound(q, 4)) for q in qs_spine]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.1, 2.75), layout="constrained")

    # --- Panel a ---
    ax1.axhline(1.0, color="#64748b", lw=0.8, ls="--")
    ax1.axhline(2.0, color="#0f5c8a", lw=0.8, ls=":", alpha=0.8)
    ax1.plot(deltas, ratios, color="#0f5c8a", lw=1.6, label=r"$K_{\mathrm{pre}}(\delta)\,/\,K_{\mathrm{lvl}}(\delta)$")
    # Highlight delta=2 (unique level win) and delta=3 (reversal)
    ax1.scatter([2], [ratios[2]], color="#d95f02", s=28, zorder=5)
    ax1.scatter([3], [ratios[3]], color="#1b7f4c", s=28, zorder=5)
    ax1.annotate(
        r"$\delta=2$: $7/8$ (unique level win)",
        xy=(2, ratios[2]), xytext=(8, 0.86),
        arrowprops=dict(arrowstyle="->", lw=0.7, color="#d95f02"),
        fontsize=7.3, color="#b45309",
    )
    ax1.annotate(
        r"$\delta=3$: $11/10$ (reversal)",
        xy=(3, ratios[3]), xytext=(12, 1.06),
        arrowprops=dict(arrowstyle="->", lw=0.7, color="#1b7f4c"),
        fontsize=7.3, color="#1b7f4c",
    )
    ax1.text(63, 1.94, r"Asymptote $2\times$", ha="right", va="top", fontsize=7.5, color="#0f5c8a")
    ax1.set_xlabel(r"Read surplus $\delta = b - q$")
    ax1.set_ylabel(r"Asymptotic evidence ratio (preorder / level)")
    ax1.set_xlim(0, 64)
    ax1.set_ylim(0.78, 2.08)
    ax1.grid(axis="y", alpha=0.25, lw=0.6)
    ax1.set_title(r"$\mathbf{a}$  Order reversal across read surplus", loc="left")

    # --- Panel b ---
    ax2.axhline(16.0, color="#0f5c8a", lw=0.8, ls=":", alpha=0.8)
    ax2.axhline(13.0, color="#d95f02", lw=0.9, ls="--", alpha=0.85, label=r"Level-order ceiling $K_{\mathrm{lvl}}(4)=13$")
    ax2.plot(qs_lp, lvl_lp, color="#d95f02", marker="s", ms=4.2, lw=1.3, label="Level order (exact LP)")
    ax2.plot(qs_lp, pre_lp, color="#0f5c8a", marker="o", ms=4.4, lw=1.6, label="Preorder (exact LP)")
    ax2.plot(qs_spine, spine_vals, color="#1b7f4c", lw=1.4, ls="-.", label=r"Preorder shifted-spine ($O(q)$)")
    ax2.scatter([8], [pre_lp[-1]], color="#0f5c8a", edgecolor="white", s=46, zorder=6)
    ax2.annotate(
        f"$q=8$: {pre_lp[-1]:.2f} > 13",
        xy=(8, pre_lp[-1]), xytext=(12, 14.35),
        arrowprops=dict(arrowstyle="->", lw=0.7, color="#0f5c8a"),
        fontsize=7.3, color="#0f5c8a", fontweight="bold",
    )
    ax2.text(39.5, 16.15, r"$K_{\mathrm{pre}}(4)=16$", ha="right", va="bottom", fontsize=7.3, color="#0f5c8a")
    ax2.set_xlabel(r"Tree depth $q$ (with $b = q + 4$ reads)")
    ax2.set_ylabel(r"Normalized retention $2^{q-1} / W_2(T)$")
    ax2.set_xlim(3.5, 40.5)
    ax2.set_ylim(7.2, 17.0)
    ax2.grid(axis="y", alpha=0.25, lw=0.6)
    ax2.legend(loc="lower right", frameon=True, framealpha=0.92, edgecolor="#cbd5e1")
    ax2.set_title(r"$\mathbf{b}$  Finite-depth crossover at $\delta=4$", loc="left")

    Path("figures").mkdir(exist_ok=True)
    fig.savefig("figures/reversal.pdf")
    plt.close(fig)
    print("Wrote figures/reversal.pdf", flush=True)


def make_multibatch_figure() -> None:
    data = json.loads(Path("multibatch_results.json").read_text())
    deadlines = data["deadlines"]
    qs = [d["q"] for d in deadlines]
    r1 = [d["r1"] * 100 for d in deadlines]
    naive = [d["naive_r2_under_delay"] * 100 for d in deadlines]
    opt2 = [d["opt_r2_delay"] * 100 for d in deadlines]
    opt3 = [d["opt_r3_delay"] * 100 for d in deadlines]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.1, 2.75), layout="constrained")

    # --- Panel a: Multi-batch deadline retention across depths ---
    x = np.arange(len(qs))
    w = 0.20
    ax1.bar(x - 1.5 * w, naive, w, color="#b42318", alpha=0.85, label="Naive lossless $r=2$")
    ax1.bar(x - 0.5 * w, r1, w, color="#64748b", alpha=0.85, label="One batch ($r=1$)")
    ax1.bar(x + 0.5 * w, opt2, w, color="#0f5c8a", alpha=0.90, label="Deadline-opt $r=2$")
    ax1.bar(x + 1.5 * w, opt3, w, color="#1b7f4c", alpha=0.92, label="Deadline-opt $r=3$")
    ax1.set_xticks(x)
    ax1.set_xticklabels([f"q={q}\n(b={q+2})" for q in qs])
    ax1.set_ylabel("Worst-case retained fraction (%)")
    ax1.set_ylim(0, max(opt3) * 1.18)
    ax1.grid(axis="y", alpha=0.25, lw=0.6)
    ax1.legend(loc="upper right", frameon=True, framealpha=0.92, edgecolor="#cbd5e1")
    ax1.set_title(r"$\mathbf{a}$  Preorder retention under $F_k=\min(k/4,1)$", loc="left")

    # --- Panel b: Exact cumulative detection power at depth 6 under deadlines (F_k = min(k/4,1)) ---
    q6 = [d for d in deadlines if d["q"] == 6][0]
    curves = [
        ("Deadline-opt $r=3$", q6["opt_r3_delay"], "#1b7f4c", "-"),
        ("Deadline-opt $r=2$", q6["opt_r2_delay"], "#0f5c8a", "--"),
        ("One batch ($r=1$)", q6["r1"], "#64748b", ":"),
        ("Naive lossless $r=2$", q6["naive_r2_under_delay"], "#b42318", "-."),
    ]
    H = 600
    p = 2.0 / 3.0
    xs = np.arange(1, H + 1)
    for label, pi, col, ls in curves:
        live = np.zeros(H + 6)
        live[H + 1] = 1.0
        hit = []
        for _ in range(H):
            hit.append(live[-1] * pi * p)
            new = live * (1.0 - pi)
            new[1:] += live[:-1] * pi * p
            new[:-1] += live[1:] * pi * (1.0 - p)
            live = new
        ax2.plot(xs, np.cumsum(hit) * 100.0, color=col, ls=ls, lw=1.6, label=f"{label} ({15.0/pi:.0f} inc.)")

    ax2.set_xlabel("Incidents")
    ax2.set_ylabel("Detection power (%)")
    ax2.set_xlim(0, H)
    ax2.set_ylim(0, 103)
    ax2.grid(axis="y", alpha=0.25, lw=0.6)
    ax2.legend(loc="lower right", frameon=True, framealpha=0.92, edgecolor="#cbd5e1", title="Mean stopping time", title_fontsize=7.3)
    ax2.set_title(r"$\mathbf{b}$  Depth-6 sequential stopping under deadlines", loc="left")

    Path("figures").mkdir(exist_ok=True)
    fig.savefig("figures/multibatch.pdf")
    plt.close(fig)
    print("Wrote figures/multibatch.pdf", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", choices=("reversal", "multibatch"), default=None)
    args = parser.parse_args()
    if args.only in (None, "reversal"):
        make_reversal_figure()
    if args.only in (None, "multibatch"):
        make_multibatch_figure()
