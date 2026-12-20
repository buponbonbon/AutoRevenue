"""Generate publication-grade vector figures for the Springer Computing manuscript.

Generates:
  - figures/retry-route.pdf  (Main Fig. 1: 4-level preorder retry rule & chronological expiry)
  - figures/cover-plan.pdf   (Main Fig. 2: balanced two-batch cover with Batch 1/2 branches)
  - figures/reversal.pdf     (Main Fig. 3: Theorem 3 Spine-Depth Paradox & depth-8 crossover)
  - figures/multibatch.pdf   (Main Fig. 4: Theorem 4 multi-batch deadline optimization)
  - figures/frontier.pdf     (Supp Fig. S1: Theorem 1 early-commitment frontier & 114 workflows)

Run from research/manuscript:
    python generate_figures.py [--only retry-route|cover-plan|reversal|multibatch|frontier]
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import matplotlib.patches as patches
from matplotlib.path import Path as MplPath
import matplotlib.pyplot as plt
import numpy as np

import cover_pricing as cp
import order_reversal as orv

# Unified Springer / Nature-inspired publication palette
TEAL_DARK = "#005F73"
TEAL_MID = "#0A9396"
TEAL_LIGHT = "#E0F2F1"
NAVY = "#0F4C81"
RUST = "#BB3E03"
RUST_LIGHT = "#FDF0EA"
GREEN = "#1B7F4C"
SLATE_DARK = "#1E293B"
SLATE_MID = "#64748B"
SLATE_LIGHT = "#CBD5E1"
BG_SOFT = "#F8FAFC"

plt.rcParams.update({
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "font.family": "sans-serif",
    "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
    "font.size": 8.5,
    "axes.titlesize": 9.0,
    "axes.labelsize": 8.5,
    "xtick.labelsize": 8.0,
    "ytick.labelsize": 8.0,
    "legend.fontsize": 7.5,
    "axes.spines.top": False,
    "axes.spines.right": False,
})

# Exact two-read fixed-pair / adaptive log-rate ratios across the 114 archived workflows
# (Appendix E.1 / Fig. S1b; median = 0.957329, min = 0.565286, max = 1.000000).
WORKFLOW_RATIOS_114 = [
    0.565286, 0.820841, 0.831001, 0.873657, 0.876582, 0.921010, 0.921010, 0.921010,
    0.931899, 0.935060, 0.936909, 0.937965, 0.946366, 0.946366, 0.947893, 0.952176,
    0.952499, 0.952511, 0.952511, 0.952511, 0.952511, 0.952511, 0.952511, 0.952511,
    0.954714, 0.954714, 0.954714, 0.954714, 0.954714, 0.954714, 0.954714, 0.954714,
    0.954714, 0.954714, 0.954714, 0.954714, 0.954714, 0.954714, 0.954714, 0.957131,
    0.957131, 0.957131, 0.957131, 0.957131, 0.957131, 0.957131, 0.957131, 0.957131,
    0.957131, 0.957131, 0.957131, 0.957131, 0.957131, 0.957131, 0.957131, 0.957131,
    0.957302, 0.957355, 0.958589, 0.958589, 0.958589, 0.958589, 0.958589, 0.960977,
    0.961219, 0.961872, 0.961990, 0.962147, 0.962571, 0.963886, 0.963886, 0.963886,
    0.963886, 0.963886, 0.963886, 0.963886, 0.963886, 0.963886, 0.965191, 0.966346,
    0.967142, 0.967142, 0.967142, 0.967142, 0.967898, 0.967898, 0.967898, 0.967898,
    0.967898, 0.968288, 0.968395, 0.968395, 0.968395, 0.968395, 0.968395, 0.968395,
    0.968395, 0.970699, 0.976863, 0.991809, 0.994763, 0.999946, 1.000000, 1.000000,
    1.000000, 1.000000, 1.000000, 1.000000, 1.000000, 1.000000, 1.000000, 1.000000,
    1.000000, 1.000000,
]


def _draw_hex(ax, cx: float, cy: float, rx: float, ry: float, facecolor: str, edgecolor: str, lw: float = 1.1, zorder: int = 4) -> None:
    pts = [
        (cx - rx, cy),
        (cx - 0.56 * rx, cy + ry),
        (cx + 0.56 * rx, cy + ry),
        (cx + rx, cy),
        (cx + 0.56 * rx, cy - ry),
        (cx - 0.56 * rx, cy - ry),
    ]
    ax.add_patch(patches.Polygon(pts, closed=True, facecolor=facecolor, edgecolor=edgecolor, lw=lw, zorder=zorder))


def _draw_bezier_arrow(ax, p0, p1, color: str, lw: float, zorder: int = 2, active: bool = False) -> None:
    x0, y0 = p0
    x1, y1 = p1
    dx = (x1 - x0) * 0.45
    verts = [(x0, y0), (x0 + dx, y0), (x1 - dx, y1), (x1, y1)]
    codes = [MplPath.MOVETO, MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4]
    path = MplPath(verts, codes)
    arrow = patches.FancyArrowPatch(
        path=path,
        arrowstyle="-|>",
        mutation_scale=9.5 if active else 7.5,
        lw=lw,
        color=color,
        shrinkA=0,
        shrinkB=0,
        zorder=zorder,
    )
    ax.add_patch(arrow)


def make_retry_route_figure() -> None:
    """Main Fig. 1: 4-level chronological preorder retry tree + expiry timeline."""
    fig, ax = plt.subplots(figsize=(7.1, 3.62))
    ax.set_xlim(0.0, 10.2)
    ax.set_ylim(-0.32, 4.88)
    ax.set_aspect("equal")
    ax.axis("off")

    # Subtle column header strip (clean publication look, no heavy box)
    ax.plot([0.15, 10.05], [4.76, 4.76], color=SLATE_DARK, lw=1.0)
    ax.plot([0.15, 10.05], [4.40, 4.40], color=SLATE_LIGHT, lw=0.7)
    headers = [
        (0.75, "Trigger"),
        (4.15, "Diagnostic slots (branch on reply)"),
        (7.70, "Retry slot"),
        (9.35, "Path"),
    ]
    for hx, txt in headers:
        ax.text(hx, 4.58, txt, ha="center", va="center", fontsize=8.3, fontweight="bold", color=SLATE_DARK)

    # Vertical soft zone tints for visual rhythm
    ax.add_patch(patches.Rectangle((7.15, 0.72), 1.10, 3.60, facecolor=BG_SOFT, edgecolor="none", zorder=0))
    ax.add_patch(patches.Rectangle((8.75, 0.72), 1.25, 3.60, facecolor=BG_SOFT, edgecolor="none", zorder=0))

    # Coordinates for tree nodes
    ys_leaf = [4.08, 3.62, 3.16, 2.70, 2.24, 1.78, 1.32, 0.86]
    x_trig = 0.75
    x_d1 = 2.10
    x_d2 = 3.95
    x_d3 = 5.80
    x_ret = 7.70
    x_path = 9.35

    y_d3 = [0.5 * (ys_leaf[2 * i] + ys_leaf[2 * i + 1]) for i in range(4)]
    y_d2 = [0.5 * (y_d3[0] + y_d3[1]), 0.5 * (y_d3[2] + y_d3[3])]
    y_d1 = 0.5 * (y_d2[0] + y_d2[1])

    diag_nodes = {
        1: (x_d1, y_d1),
        2: (x_d2, y_d2[0]),
        9: (x_d2, y_d2[1]),
        3: (x_d3, y_d3[0]),
        6: (x_d3, y_d3[1]),
        10: (x_d3, y_d3[2]),
        13: (x_d3, y_d3[3]),
    }
    retry_slots = [4, 5, 7, 8, 11, 12, 14, 15]
    retry_nodes = {slot: (x_ret, ys_leaf[i]) for i, slot in enumerate(retry_slots)}

    active_diags = {1, 9, 10}
    active_retry = 12
    active_edges = {(1, 9), (9, 10), (10, 12)}

    edges = [
        (1, 2), (1, 9),
        (2, 3), (2, 6),
        (9, 10), (9, 13),
        (3, 4), (3, 5),
        (6, 7), (6, 8),
        (10, 11), (10, 12),
        (13, 14), (13, 15),
    ]

    rx_hex, ry_hex = 0.42, 0.22
    r_circ = 0.19

    # Trigger -> Node 1
    _draw_bezier_arrow(ax, (x_trig + 0.34, y_d1), (x_d1 - rx_hex - 0.03, y_d1), TEAL_DARK, lw=2.0, zorder=3, active=True)

    # Trigger node
    trig_circ = patches.Circle((x_trig, y_d1), 0.30, facecolor=RUST_LIGHT, edgecolor=RUST, lw=1.4, zorder=4)
    ax.add_patch(trig_circ)
    ax.text(x_trig, y_d1, "×", ha="center", va="center", fontsize=14, fontweight="bold", color=RUST, zorder=5)
    ax.text(x_trig, y_d1 - 0.45, "SLA miss", ha="center", va="top", fontsize=7.5, color=RUST, fontweight="bold")

    # Tree edges
    for u, v in edges:
        x0, y0 = diag_nodes[u]
        if v in diag_nodes:
            x1, y1 = diag_nodes[v]
            end_x = x1 - rx_hex - 0.03
        else:
            x1, y1 = retry_nodes[v]
            end_x = x1 - r_circ - 0.03
        is_act = (u, v) in active_edges
        _draw_bezier_arrow(
            ax,
            (x0 + rx_hex, y0),
            (end_x, y1),
            color=TEAL_DARK if is_act else "#94A3B8",
            lw=2.1 if is_act else 0.9,
            zorder=3 if is_act else 2,
            active=is_act,
        )

    # Highlighted edge reply badges (0, 1, 0) placed cleanly off-edge
    reply_badges = [
        (0.5 * (x_d1 + x_d2) - 0.02, 0.5 * (y_d1 + y_d2[1]) - 0.22, "0"),
        (0.5 * (x_d2 + x_d3) - 0.02, 0.5 * (y_d2[1] + y_d3[2]) + 0.20, "1"),
        (0.5 * (x_d3 + x_ret) - 0.02, 0.5 * (y_d3[2] + ys_leaf[5]) - 0.18, "0"),
    ]
    for bx, by, lab in reply_badges:
        ax.add_patch(patches.Circle((bx, by), 0.135, facecolor="white", edgecolor=TEAL_DARK, lw=1.1, zorder=6))
        ax.text(bx, by, lab, ha="center", va="center", fontsize=7.6, fontweight="bold", color=TEAL_DARK, zorder=7)

    # Diagnostic hexagons
    for slot, (nx, ny) in diag_nodes.items():
        act = slot in active_diags
        _draw_hex(
            ax, nx, ny, rx_hex, ry_hex,
            facecolor=TEAL_DARK if act else "white",
            edgecolor=TEAL_DARK if act else "#64748B",
            lw=1.3 if act else 0.95,
            zorder=5,
        )
        ax.text(nx, ny, str(slot), ha="center", va="center", fontsize=8.3,
                fontweight="bold" if act else "normal",
                color="white" if act else SLATE_DARK, zorder=6)

    # Retry circles and path pills
    for i, slot in enumerate(retry_slots):
        nx, ny = retry_nodes[slot]
        act = slot == active_retry
        c = patches.Circle(
            (nx, ny), r_circ,
            facecolor=TEAL_DARK if act else "white",
            edgecolor=TEAL_DARK if act else "#64748B",
            lw=1.3 if act else 0.9,
            zorder=5,
        )
        ax.add_patch(c)
        ax.text(nx, ny, str(slot), ha="center", va="center", fontsize=7.8,
                fontweight="bold" if act else "normal",
                color="white" if act else SLATE_DARK, zorder=6)

        # Retry -> Path arrow
        _draw_bezier_arrow(
            ax, (nx + r_circ + 0.02, ny), (x_path - 0.42, ny),
            color=TEAL_DARK if act else "#94A3B8",
            lw=1.8 if act else 0.85,
            zorder=3 if act else 2,
            active=act,
        )
        # Path rounded pill
        pill = patches.FancyBboxPatch(
            (x_path - 0.36, ny - 0.15), 0.72, 0.30,
            boxstyle="round,pad=0.02,rounding_size=0.08",
            facecolor=TEAL_LIGHT if act else "white",
            edgecolor=TEAL_DARK if act else SLATE_LIGHT,
            lw=1.2 if act else 0.8,
            zorder=4,
        )
        ax.add_patch(pill)
        ax.text(x_path, ny, f"$p_{i+1}$", ha="center", va="center", fontsize=8.3,
                fontweight="bold" if act else "normal",
                color=TEAL_DARK if act else SLATE_DARK, zorder=5)

    # Compact inline legend (top-left clear space above root)
    ax.text(0.22, 4.10, "Branching rule:", fontsize=7.3, fontweight="bold", color=SLATE_DARK, va="center")
    ax.text(0.22, 3.84, "1 = timely (upper)", fontsize=7.1, color=TEAL_DARK, va="center")
    ax.text(0.22, 3.60, "0 = slow (lower)", fontsize=7.1, color=SLATE_MID, va="center")

    # Bottom chronological timeline bar (visually shows why skipped slots expire!)
    ax.plot([0.15, 10.05], [0.46, 0.46], color=SLATE_LIGHT, lw=0.7)
    ax.text(0.20, 0.18, "Chronological slots:", ha="left", va="center", fontsize=7.5, fontweight="bold", color=SLATE_DARK)
    t_xs = np.linspace(2.25, 8.35, 15)
    ax.annotate("", xy=(8.62, 0.18), xytext=(2.05, 0.18),
                arrowprops=dict(arrowstyle="-|>", color=SLATE_LIGHT, lw=1.1), zorder=1)
    active_all = {1, 9, 10, 12}
    for idx, tx in enumerate(t_xs, start=1):
        act = idx in active_all
        ax.add_patch(patches.Circle(
            (tx, 0.18), 0.135 if act else 0.115,
            facecolor=TEAL_DARK if act else "white",
            edgecolor=TEAL_DARK if act else "#94A3B8",
            lw=1.1 if act else 0.8,
            zorder=4,
        ))
        ax.text(tx, 0.18, str(idx), ha="center", va="center",
                fontsize=6.4, fontweight="bold" if act else "normal",
                color="white" if act else SLATE_MID, zorder=5)
    ax.text(8.72, 0.18, "Skipped slots\nexpire", ha="left", va="center", fontsize=6.9, color=RUST, style="italic")

    # Tiny bottom legend for timeline dots
    ax.add_patch(patches.Circle((2.35, -0.18), 0.08, facecolor=TEAL_DARK, edgecolor=TEAL_DARK, lw=0.8))
    ax.text(2.50, -0.18, "Observed on highlighted route $p_6$", ha="left", va="center", fontsize=6.9, color=SLATE_DARK)
    ax.add_patch(patches.Circle((5.65, -0.18), 0.08, facecolor="white", edgecolor="#94A3B8", lw=0.8))
    ax.text(5.80, -0.18, "Unobserved / expired", ha="left", va="center", fontsize=6.9, color=SLATE_MID)

    Path("figures").mkdir(exist_ok=True)
    fig.subplots_adjust(left=0.005, right=0.995, top=0.99, bottom=0.01)
    fig.savefig("figures/retry-route.pdf")
    plt.close(fig)
    print("Wrote figures/retry-route.pdf", flush=True)


def make_cover_plan_figure() -> None:
    """Main Fig. 2: balanced two-batch cover showing Batch 1, conditional Batch 2, and coverage."""
    fig, ax = plt.subplots(figsize=(7.1, 2.58))
    ax.set_xlim(0.0, 10.2)
    ax.set_ylim(0.0, 3.70)
    ax.set_aspect("equal")
    ax.axis("off")

    # Crisp table header lines
    ax.plot([0.10, 10.10], [3.56, 3.56], color=SLATE_DARK, lw=1.1)
    ax.plot([0.10, 10.10], [3.16, 3.16], color=SLATE_LIGHT, lw=0.75)

    ax.text(0.75, 3.36, "Plan (prob.)", ha="center", va="center", fontsize=8.0, fontweight="bold", color=SLATE_DARK)
    ax.text(1.95, 3.36, "Batch 1", ha="center", va="center", fontsize=8.0, fontweight="bold", color=SLATE_DARK)
    ax.text(4.15, 3.36, "Batch 2 (conditional on Batch 1)", ha="center", va="center", fontsize=8.0, fontweight="bold", color=SLATE_DARK)
    ax.text(7.95, 3.36, "Complete paths recovered ($b \\leq 6$)", ha="center", va="center", fontsize=8.0, fontweight="bold", color=SLATE_DARK)

    # Path column x positions
    p_xs = np.linspace(6.15, 9.75, 8)
    # Subtle vertical highlight on p_6 (index 5) linking to Fig. 1 (clipped cleanly at summary divider)
    ax.add_patch(patches.Rectangle((p_xs[5] - 0.24, 0.62), 0.48, 2.50, facecolor=TEAL_LIGHT, alpha=0.45, edgecolor="none", zorder=0))

    for i, px in enumerate(p_xs):
        ax.text(px, 2.94, f"$p_{i+1}$", ha="center", va="center", fontsize=7.9,
                fontweight="bold" if i == 5 else "normal",
                color=TEAL_DARK if i == 5 else SLATE_DARK)

    rows = [
        ("A", "1/3", "[1, 2]", "bit1=1: {3,4,5} or {6,7,8}\nbit1=0: {9,10,11,12}", [1, 1, 1, 1, 1, 1, 0, 0]),
        ("B", "1/3", "[1, 2]", "bit1=1: {3,4,5} or {6,7,8}\nbit1=0: {9,13,14,15}", [1, 1, 1, 1, 0, 0, 1, 1]),
        ("C", "1/3", "[1, 9]", "bit1=0: {10,11,12} or {13,14,15}\nbit1=1: early subtree expired", [0, 0, 0, 0, 1, 1, 1, 1]),
    ]
    row_ys = [2.36, 1.68, 1.00]

    for idx, ((name, prob, b1, b2, cov), ry) in enumerate(zip(rows, row_ys)):
        if idx % 2 == 1:
            ax.add_patch(patches.Rectangle((0.10, ry - 0.30), 10.00, 0.60, facecolor=BG_SOFT, edgecolor="none", zorder=0))

        # Plan badge
        badge = patches.FancyBboxPatch(
            (0.24, ry - 0.19), 0.98, 0.38,
            boxstyle="round,pad=0.02,rounding_size=0.10",
            facecolor=TEAL_LIGHT, edgecolor=TEAL_DARK, lw=1.0, zorder=3,
        )
        ax.add_patch(badge)
        ax.text(0.50, ry, name, ha="center", va="center", fontsize=8.8, fontweight="bold", color=TEAL_DARK, zorder=4)
        ax.text(0.96, ry, f"({prob})", ha="center", va="center", fontsize=7.1, color=SLATE_DARK, zorder=4)

        # Batch 1 pill
        b1_box = patches.FancyBboxPatch(
            (1.48, ry - 0.17), 0.94, 0.34,
            boxstyle="round,pad=0.02,rounding_size=0.08",
            facecolor="white", edgecolor=SLATE_MID, lw=0.9, zorder=3,
        )
        ax.add_patch(b1_box)
        ax.text(1.95, ry, b1, ha="center", va="center", fontsize=8.0, fontweight="bold", color=SLATE_DARK, zorder=4)

        # Arrow Batch 1 -> Batch 2
        ax.annotate("", xy=(2.66, ry), xytext=(2.46, ry),
                    arrowprops=dict(arrowstyle="-|>", color=SLATE_MID, lw=0.9), zorder=3)

        # Batch 2 text (two neat lines; highlight expiration in rust for Plan C)
        line1, line2 = b2.split("\n")
        ax.text(2.74, ry + 0.11, line1, ha="left", va="center", fontsize=6.9, color=SLATE_DARK, zorder=4)
        ax.text(2.74, ry - 0.12, line2, ha="left", va="center", fontsize=6.9,
                color=RUST if "expired" in line2 else SLATE_MID,
                style="italic" if "expired" in line2 else "normal", zorder=4)

        # Horizontal thin guide line through dots
        ax.plot([p_xs[0], p_xs[-1]], [ry, ry], color=SLATE_LIGHT, lw=0.7, zorder=1)

        # Coverage markers
        for px, hit in zip(p_xs, cov):
            if hit:
                ax.add_patch(patches.Circle((px, ry), 0.155, facecolor=TEAL_DARK, edgecolor=TEAL_DARK, lw=0.8, zorder=4))
                # Draw crisp vector checkmark
                ax.plot([px - 0.07, px - 0.015, px + 0.075],
                        [ry - 0.005, ry - 0.06, ry + 0.06],
                        color="white", lw=1.45, solid_capstyle="round", solid_joinstyle="round", zorder=5)
            else:
                ax.add_patch(patches.Circle((px, ry), 0.145, facecolor="white", edgecolor="#94A3B8", lw=0.9, zorder=4))

    # Bottom summary band: uniform 2/3 inclusion
    ax.plot([0.10, 10.10], [0.60, 0.60], color=SLATE_DARK, lw=0.9)
    ax.add_patch(patches.Rectangle((0.10, 0.10), 10.00, 0.48, facecolor=BG_SOFT, edgecolor="none", zorder=0))
    ax.text(0.24, 0.36, "Uniform inclusion  $\\pi_p = \\sum_{S\\ni p} a_S$",
            ha="left", va="center", fontsize=7.9, fontweight="bold", color=SLATE_DARK)
    ax.text(4.65, 0.36, "Sharp cover: $1/W(T) = 2/3$",
            ha="center", va="center", fontsize=7.6, color=TEAL_DARK, fontweight="bold")

    for i, px in enumerate(p_xs):
        pill = patches.FancyBboxPatch(
            (px - 0.18, 0.22), 0.36, 0.27,
            boxstyle="round,pad=0.015,rounding_size=0.06",
            facecolor=TEAL_DARK if i == 5 else TEAL_LIGHT,
            edgecolor=TEAL_DARK, lw=0.85, zorder=3,
        )
        ax.add_patch(pill)
        ax.text(px, 0.355, "2/3", ha="center", va="center", fontsize=7.2, fontweight="bold",
                color="white" if i == 5 else TEAL_DARK, zorder=4)

    ax.plot([0.10, 10.10], [0.08, 0.08], color=SLATE_DARK, lw=1.0)

    Path("figures").mkdir(exist_ok=True)
    fig.subplots_adjust(left=0.005, right=0.995, top=0.99, bottom=0.01)
    fig.savefig("figures/cover-plan.pdf")
    plt.close(fig)
    print("Wrote figures/cover-plan.pdf", flush=True)


def make_frontier_figure() -> None:
    """Supplementary Fig. S1: sharp Theorem 1 frontier (q=4) & 114-workflow two-read ratios."""
    def thm1_frac(q: int, h: int, b: int) -> float:
        k = q - h
        m_max = 1 << (k - 1)
        best = 1
        for s in range(1, m_max + 1):
            cost = sum(math.ceil(s / (1 << j)) for j in range(k))
            if cost <= b - h:
                best = s
        return best / m_max

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.1, 2.75), layout="constrained")

    # --- Panel a: Early-commitment frontier at q=4 ---
    series = [
        (0, list(range(4, 16)), NAVY, "o", 4.4, "No prefix ($h=0$, full at $b=15$)"),
        (1, list(range(4, 9)), TEAL_MID, "s", 4.6, "1 adaptive read ($h=1$, full at $b=8$)"),
        (2, list(range(4, 6)), RUST, "^", 5.2, "2 adaptive reads ($h=2$, full at $b=5$)"),
    ]
    for h, bs, col, mk, ms, lab in series:
        ys = [thm1_frac(4, h, b) for b in bs]
        # Slight x-offset ONLY on the vertical jump at b=5 so h=1 and h=2 never collide visually
        xs = np.array(bs, dtype=float)
        if h == 2:
            xs_plot = xs - 0.08
        elif h == 1:
            xs_plot = xs + 0.06
        else:
            xs_plot = xs
        ax1.step(xs_plot, ys, where="post", color=col, lw=1.6, zorder=3 + h)
        ax1.plot(
            xs_plot, ys, linestyle="none", marker=mk, ms=ms,
            color=col, markerfacecolor="white" if h == 1 else col,
            markeredgewidth=1.2, label=lab, zorder=5 + h,
        )

    ax1.axhline(1.0, color=SLATE_LIGHT, lw=0.8, ls=":", zorder=1)
    ax1.set_xticks([4, 6, 8, 10, 12, 14, 15])
    ax1.set_yticks([0.0, 0.25, 0.50, 0.75, 1.00])
    ax1.set_xlim(3.5, 15.6)
    ax1.set_ylim(-0.04, 1.09)
    ax1.set_xlabel("Total read budget $b$ (depth $q = 4$)")
    ax1.set_ylabel("Guaranteed log-rate fraction $m / M$")
    ax1.grid(axis="y", alpha=0.28, lw=0.6)
    ax1.legend(loc="lower right", frameon=True, framealpha=0.95, edgecolor=SLATE_LIGHT, fontsize=7.0)
    ax1.set_title(r"$\mathbf{a}$  Worst-case early-commitment frontier ($q=4$)", loc="left")

    # --- Panel b: 114 archived workflows ---
    ys = np.array(WORKFLOW_RATIOS_114, dtype=float)
    xs = np.arange(1, len(ys) + 1)
    med = float(np.median(ys))

    ax2.axhspan(0.44, 0.50, facecolor=RUST_LIGHT, edgecolor="none", alpha=0.85, zorder=0)
    ax2.axhline(0.50, color=RUST, lw=1.2, ls="--", zorder=2)
    ax2.axhline(med, color=TEAL_DARK, lw=1.0, ls=":", alpha=0.9, zorder=2)

    ax2.fill_between(xs, 0.50, ys, color=TEAL_LIGHT, alpha=0.45, zorder=1)
    ax2.plot(xs, ys, color=NAVY, lw=1.1, alpha=0.65, zorder=3)
    ax2.scatter(xs, ys, s=9, color=NAVY, linewidths=0, zorder=4)
    ax2.scatter([1], [ys[0]], s=24, color=RUST, edgecolor="white", lw=0.7, zorder=6)

    ax2.text(113, 0.512, "Universal floor = 0.500 (Theorem 1)", ha="right", va="bottom",
             fontsize=7.2, color=RUST, fontweight="bold")
    ax2.text(6, 0.985, f"Median = {med:.3f}", ha="left", va="bottom",
             fontsize=7.3, color=TEAL_DARK, fontweight="bold")
    ax2.annotate(
        f"Min = {ys[0]:.3f}",
        xy=(1, ys[0]), xytext=(16, 0.62),
        arrowprops=dict(arrowstyle="->", lw=0.8, color=RUST),
        fontsize=7.2, color=RUST, fontweight="bold",
    )
    ax2.text(113, 0.875, "12/114 reach 1.000", ha="right", va="top", fontsize=7.0, color=SLATE_MID)

    ax2.set_xticks([1, 25, 50, 75, 100, 114])
    ax2.set_yticks([0.5, 0.6, 0.7, 0.8, 0.9, 1.0])
    ax2.set_xlim(-2, 117)
    ax2.set_ylim(0.45, 1.04)
    ax2.set_xlabel("Archived workflows ordered by ratio ($n = 114$)")
    ax2.set_ylabel("Fixed-pair / adaptive log-rate ratio")
    ax2.grid(axis="y", alpha=0.25, lw=0.6)
    ax2.set_title(r"$\mathbf{b}$  Fitted two-read efficiency across workflows", loc="left")

    Path("figures").mkdir(exist_ok=True)
    fig.savefig("figures/frontier.pdf")
    plt.close(fig)
    print("Wrote figures/frontier.pdf", flush=True)


def make_reversal_figure() -> None:
    cert = json.loads(Path("crossover_d4_q8.json").read_text())
    bridge_path = Path("spine_bridge_results.json")
    bridge = json.loads(bridge_path.read_text()) if bridge_path.exists() else None

    deltas = np.arange(0, 65)
    k_pre = np.array([orv.k_preorder(int(d)) for d in deltas], dtype=float)
    k_lvl = np.array([orv.k_level(int(d))[0] for d in deltas], dtype=float)
    ratios = k_pre / k_lvl

    qs_lp = [4, 5, 6, 7, 8]
    pre_lp = []
    lvl_lp = []
    for q in qs_lp:
        m = 1 << (q - 1)
        if q < 8:
            if bridge is not None and str(q) in bridge["base_covers"]:
                pre_lp.append(bridge["base_covers"][str(q)]["M_over_W_certified"])
            else:
                rp = cp.solve(cp.tree(q, "preorder"), q + 4, 1.0, limit=600)
                pre_lp.append(rp["lower"] * m)
            rl = cp.solve(cp.tree(q, "level"), q + 4, 1.0, limit=600)
            lvl_lp.append(min(13.0, rl["lower"] * m))
        else:
            pre_lp.append(cert["preorder_primal_M_over_W"])
            lvl_lp.append(13.0)

    qs_spine = list(range(4, 41))
    spine_pure = [float(orv.shifted_spine_lower_bound(q, 4)) for q in qs_spine]
    qs_hyb = list(range(8, 41))
    spine_hyb = (
        [bridge["depth_curve"][str(q)]["hybrid_M_over_W"] for q in qs_hyb]
        if bridge is not None
        else None
    )

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.1, 2.75), layout="constrained")

    ax1.axhline(1.0, color=SLATE_MID, lw=0.8, ls="--")
    ax1.axhline(2.0, color=TEAL_DARK, lw=0.8, ls=":", alpha=0.85)
    ax1.plot(deltas, ratios, color=TEAL_DARK, lw=1.65)
    ax1.scatter([2], [ratios[2]], color=RUST, s=28, zorder=5)
    ax1.scatter([3], [ratios[3]], color=GREEN, s=28, zorder=5)
    ax1.annotate(
        r"$\delta=2$: $7/8$ (unique level win)",
        xy=(2, ratios[2]), xytext=(8, 0.86),
        arrowprops=dict(arrowstyle="->", lw=0.75, color=RUST),
        fontsize=7.3, color=RUST,
    )
    ax1.annotate(
        r"$\delta=3$: $11/10$ (reversal)",
        xy=(3, ratios[3]), xytext=(12, 1.06),
        arrowprops=dict(arrowstyle="->", lw=0.75, color=GREEN),
        fontsize=7.3, color=GREEN,
    )
    ax1.text(63, 1.94, r"Asymptote $2\times$", ha="right", va="top", fontsize=7.5, color=TEAL_DARK)
    ax1.set_xlabel(r"Read surplus $\delta = b - q$")
    ax1.set_ylabel(r"Asymptotic evidence ratio (preorder / level)")
    ax1.set_xlim(0, 64)
    ax1.set_ylim(0.78, 2.08)
    ax1.grid(axis="y", alpha=0.25, lw=0.6)
    ax1.set_title(r"$\mathbf{a}$  Order reversal across read surplus", loc="left")

    ax2.axhline(16.0, color=TEAL_DARK, lw=0.8, ls=":", alpha=0.85)
    ax2.axhline(13.0, color=RUST, lw=0.95, ls="--", alpha=0.85, label=r"Level ceiling $K_{\mathrm{lvl}}(4)=13$")
    ax2.plot(qs_lp, lvl_lp, color=RUST, marker="s", ms=4.0, lw=1.25, label="Level order (exact LP)")
    ax2.plot(qs_lp, pre_lp, color=TEAL_DARK, marker="o", ms=4.2, lw=1.55, label="Preorder (exact LP)")
    if spine_hyb is not None:
        ax2.plot(qs_hyb, spine_hyb, color=GREEN, lw=1.65, ls="-", label=r"Shifted-spine ($O(q)$, base $d\!\leq\!8$)")
        q16_val = bridge["depth_curve"]["16"]["hybrid_M_over_W"]
        ax2.scatter([16], [q16_val], color=GREEN, edgecolor="white", s=44, zorder=6)
        ax2.annotate(
            f"$q=16$: {q16_val:.2f} (+9.6%)",
            xy=(16, q16_val), xytext=(15.5, 15.38),
            arrowprops=dict(arrowstyle="->", lw=0.75, color=GREEN),
            fontsize=7.0, color=GREEN, fontweight="bold",
        )
    ax2.plot(qs_spine, spine_pure, color=SLATE_MID, lw=1.2, ls="-.", label=r"Shifted-spine ($O(q)$, unseeded)")
    ax2.scatter([8], [pre_lp[-1]], color=TEAL_DARK, edgecolor="white", s=44, zorder=6)
    ax2.annotate(
        f"$q=8$: {pre_lp[-1]:.2f} > 13",
        xy=(8, pre_lp[-1]), xytext=(4.1, 14.55),
        arrowprops=dict(arrowstyle="->", lw=0.75, color=TEAL_DARK),
        fontsize=7.0, color=TEAL_DARK, fontweight="bold",
    )
    ax2.text(39.5, 16.15, r"$K_{\mathrm{pre}}(4)=16$", ha="right", va="bottom", fontsize=7.2, color=TEAL_DARK)
    ax2.set_xlabel(r"Tree depth $q$ (with $b = q + 4$ reads)")
    ax2.set_ylabel(r"Normalized retention $2^{q-1} / W_2(T)$")
    ax2.set_xlim(3.5, 40.5)
    ax2.set_ylim(7.2, 17.2)
    ax2.grid(axis="y", alpha=0.25, lw=0.6)
    ax2.legend(loc="lower right", frameon=True, framealpha=0.95, edgecolor=SLATE_LIGHT, fontsize=6.6)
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

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.1, 2.65), layout="constrained")

    x = np.arange(len(qs))
    w = 0.20
    ax1.bar(x - 1.5 * w, naive, w, color=RUST, alpha=0.88, label="Naive lossless $r=2$")
    ax1.bar(x - 0.5 * w, r1, w, color=SLATE_MID, alpha=0.82, label="One batch ($r=1$)")
    ax1.bar(x + 0.5 * w, opt2, w, color=TEAL_DARK, alpha=0.92, label="Deadline-opt $r=2$")
    ax1.bar(x + 1.5 * w, opt3, w, color=GREEN, alpha=0.92, label="Deadline-opt $r=3$")
    ax1.set_xticks(x)
    ax1.set_xticklabels([f"q={q}\n(b={q+2})" for q in qs])
    ax1.set_ylabel("Worst-case retained fraction (%)")
    ax1.set_ylim(0, max(opt3) * 1.18)
    ax1.grid(axis="y", alpha=0.25, lw=0.6)
    ax1.legend(loc="upper right", frameon=True, framealpha=0.94, edgecolor=SLATE_LIGHT)
    ax1.set_title(r"$\mathbf{a}$  Preorder retention under $F_k=\min(k/4,1)$", loc="left")

    q6 = [d for d in deadlines if d["q"] == 6][0]
    curves = [
        ("Deadline-opt $r=3$", q6["opt_r3_delay"], GREEN, "-"),
        ("Deadline-opt $r=2$", q6["opt_r2_delay"], TEAL_DARK, "--"),
        ("One batch ($r=1$)", q6["r1"], SLATE_MID, ":"),
        ("Naive lossless $r=2$", q6["naive_r2_under_delay"], RUST, "-."),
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
    ax2.legend(loc="lower right", frameon=True, framealpha=0.94, edgecolor=SLATE_LIGHT,
               title="Mean stopping time", title_fontsize=7.3)
    ax2.set_title(r"$\mathbf{b}$  Depth-6 sequential stopping under deadlines", loc="left")

    Path("figures").mkdir(exist_ok=True)
    fig.savefig("figures/multibatch.pdf")
    plt.close(fig)
    print("Wrote figures/multibatch.pdf", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--only",
        choices=("retry-route", "cover-plan", "reversal", "multibatch", "frontier"),
        default=None,
    )
    args = parser.parse_args()
    dispatch = {
        "retry-route": make_retry_route_figure,
        "cover-plan": make_cover_plan_figure,
        "reversal": make_reversal_figure,
        "multibatch": make_multibatch_figure,
        "frontier": make_frontier_figure,
    }
    if args.only is not None:
        dispatch[args.only]()
    else:
        for fn in dispatch.values():
            fn()
