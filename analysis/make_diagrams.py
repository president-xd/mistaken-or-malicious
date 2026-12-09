"""Draw the two structure diagrams of the paper: the architecture and the
attacker placements. Everything that shows measurements is a pgfplots graph
in the LaTeX source (data in ../data/*.tsv, written by make_pgf_data.py).

    python make_diagrams.py

fig_architecture  system architecture with a symbol for every component
fig_topology      the four attacker placements on ring2, with the honest agents
                  that hear more attackers than honest agents marked

The topology figure is black and white; the architecture figure is a colour
system-flow diagram whose shapes also read in greyscale. Agents are numbered 1..7, as in the text.
Writes PDF and 300-dpi PNG into ../figures/. Needs matplotlib.
"""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import (Arc, Circle, FancyArrowPatch, FancyBboxPatch,  # noqa: E402
                                Polygon, Rectangle)

OUT = Path(__file__).resolve().parent.parent / "figures"
OUT.mkdir(exist_ok=True)
INK, GREY, LIGHT, MID = "black", "#4d4d4d", "#ececec", "#bdbdbd"
plt.rcParams.update({"font.family": "serif", "font.serif": ["DejaVu Serif"],
                     "mathtext.fontset": "dejavuserif", "font.size": 7,
                     "pdf.fonttype": 42, "savefig.bbox": "tight",
                     "savefig.pad_inches": 0.03})
N = 7


def save(fig, name):
    fig.savefig(OUT / f"{name}.pdf")
    fig.savefig(OUT / f"{name}.png", dpi=300)
    plt.close(fig)
    print("wrote", name)


def neighbours(i):
    """Agents 1..7 on a circle; each hears two on either side (ring2)."""
    return [((i - 1 + d) % N) + 1 for d in (-2, -1, 1, 2)]


# --------------------------------------------------------------- topology
PLACEMENTS = {1: [1], 2: [1, 4], 3: [1, 3, 5], 4: [1, 3, 5, 7]}


def outnumbered(att):
    """Honest agents that hear more attackers than honest agents (h < m)."""
    out = []
    for i in range(1, N + 1):
        if i in att:
            continue
        m = sum(j in att for j in neighbours(i))
        if 4 - m < m:
            out.append(i)
    return out


def ring_xy(i, cx, cy, r):
    a = math.pi / 2 - 2 * math.pi * (i - 1) / N
    return cx + r * math.cos(a), cy + r * math.sin(a)


def draw_agent(ax, x, y, i, attacker, rad=0.13, fs=7.5):
    if attacker:
        ax.add_patch(Rectangle((x - rad, y - rad), 2 * rad, 2 * rad, fc=INK, ec=INK, zorder=5))
        ax.text(x, y, str(i), color="white", ha="center", va="center", fontsize=fs,
                weight="bold", zorder=6)
    else:
        ax.add_patch(Circle((x, y), rad, fc="white", ec=INK, lw=1.3, zorder=5))
        ax.text(x, y, str(i), color=INK, ha="center", va="center", fontsize=fs,
                weight="bold", zorder=6)


def draw_edges(ax, cx, cy, r, lw1=1.1, lw2=0.7):
    for i in range(1, N + 1):
        for d, ls, lw, col in ((1, "-", lw1, GREY), (2, (0, (3, 2)), lw2, "#8c8c8c")):
            j = ((i - 1 + d) % N) + 1
            (x1, y1), (x2, y2) = ring_xy(i, cx, cy, r), ring_xy(j, cx, cy, r)
            ax.plot([x1, x2], [y1, y2], ls=ls, lw=lw, color=col, zorder=1)


def fig_topology():
    W, H = 7.16, 2.05
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.set_aspect("equal")
    ax.axis("off")
    pw = W / 4
    for k, f in enumerate((1, 2, 3, 4)):
        att = PLACEMENTS[f]
        cx, cy, r = pw * (k + 0.5), 1.18, 0.56
        draw_edges(ax, cx, cy, r)
        bad = outnumbered(att)
        for i in range(1, N + 1):
            x, y = ring_xy(i, cx, cy, r)
            if i in bad:
                ax.add_patch(Circle((x, y), 0.21, fc="none", ec=INK, lw=1.1,
                                    ls=(0, (2, 1.6)), zorder=4))
            draw_agent(ax, x, y, i, i in att)
        who = ", ".join(str(a) for a in att)
        ax.text(cx, 2.08, f"$f={f}$: attacker{'s' if f > 1 else ''} {who}", ha="center",
                va="center", fontsize=7.6, weight="bold")
        if bad:
            msg = "agents " + " and ".join(str(b) for b in bad) + r" hear $h<m$"
        else:
            msg = r"every honest agent: $h\geq m$"
        ax.text(cx, 0.43, msg, ha="center", va="center", fontsize=7.3)
    # legend
    y = 0.14
    items = [("c", "honest agent"), ("s", "attacker"), ("d", r"honest agent with $h<m$"),
             ("l", "hears (nearest)"), ("dl", "hears (second nearest)")]
    xs = [0.25, 1.35, 2.2, 4.1, 5.2]
    for (kind, lab), x in zip(items, xs):
        if kind == "c":
            ax.add_patch(Circle((x, y), 0.07, fc="white", ec=INK, lw=1.2))
        elif kind == "s":
            ax.add_patch(Rectangle((x - 0.07, y - 0.07), 0.14, 0.14, fc=INK, ec=INK))
        elif kind == "d":
            ax.add_patch(Circle((x, y), 0.095, fc="none", ec=INK, lw=1.0, ls=(0, (2, 1.4))))
            ax.add_patch(Circle((x, y), 0.05, fc="white", ec=INK, lw=1.0))
        elif kind == "l":
            ax.plot([x - 0.14, x + 0.1], [y, y], color=GREY, lw=1.2)
        else:
            ax.plot([x - 0.14, x + 0.1], [y, y], color="#8c8c8c", lw=0.9, ls=(0, (3, 2)))
        ax.text(x + 0.16, y, lab, va="center", fontsize=7.2)
    save(fig, "fig_topology")


# ------------------------------------------------------------ architecture
# Colour system-flow diagram: sources on the top row, a pipeline band whose
# chips are the data passed on and whose pills are the modules that transform
# it, and the stores, peers and offline evaluation underneath.
# Light fills, so black text stays legible on every box.
SLATE, BAND, CHIP = "#d3dbe5", "#d6e5f7", "#ffffff"
PILL, PILL_E = "#d5dbe2", "#7f8b98"
CARD, CARD_E = "#dfe9f8", "#7d9fcf"
DEF, DEF_E = "#fdf0c2", "#d09a12"
DB, RED = "#2f6db3", "#EE5863"
LW = 1.0


def arrow(ax, p, q, ls="-", lw=LW, color=INK, style="-|>", conn="arc3,rad=0"):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=7.5, color=color,
                                 lw=lw, ls=ls, connectionstyle=conn, shrinkA=0, shrinkB=0,
                                 joinstyle="round", capstyle="round", zorder=6))


def elbow(ax, p, q, a, b, **kw):
    """Arrow that leaves p at angle a and arrives at q along angle b (degrees)."""
    arrow(ax, p, q, conn=f"angle,angleA={a},angleB={b},rad=0.07", **kw)


def line(ax, pts, ls="-", lw=LW, color=INK):
    xs, ys = zip(*pts)
    ax.plot(xs, ys, ls=ls, lw=lw, color=color, zorder=6, solid_capstyle="round",
            solid_joinstyle="round")


def box(ax, x, y, w, h, fc, ec, lw=0.9, ls="-", r=0.05, z=2):
    """Rounded box centred on (x, y)."""
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                                boxstyle=f"round,pad=0,rounding_size={r}",
                                fc=fc, ec=ec, lw=lw, ls=ls, zorder=z))


def lab(ax, x, y, s, fs=6.4, ha="center", va="center", color=INK, linespacing=1.3, **kw):
    """Every label is black and bold, so the diagram reads at print size."""
    kw.pop("style", None)
    kw.pop("weight", None)
    ax.text(x, y, s, fontsize=fs, ha=ha, va=va, color="black", weight="bold",
            linespacing=linespacing, zorder=9, **kw)


# --- symbols ---------------------------------------------------------------
def icon_robot(ax, x, y, s=1.0, fc="white", ec=INK):
    w, h = 0.25 * s, 0.19 * s
    ax.plot([x, x], [y + h / 2, y + h / 2 + 0.05 * s], color=ec, lw=0.9, zorder=7)
    ax.add_patch(Circle((x, y + h / 2 + 0.065 * s), 0.02 * s, fc=ec, ec=ec, zorder=7))
    for sx in (-1, 1):
        ax.add_patch(Rectangle((x + sx * (w / 2 + 0.012 * s) - 0.014 * s, y - 0.04 * s),
                               0.028 * s, 0.08 * s, fc=ec, ec=ec, lw=0.4, zorder=7))
        ax.add_patch(Circle((x + sx * 0.058 * s, y + 0.022 * s), 0.026 * s, fc=ec, ec=ec, zorder=9))
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                                boxstyle=f"round,pad=0,rounding_size={0.045 * s}",
                                fc=fc, ec=ec, lw=1.0, zorder=8))
    ax.plot([x - 0.05 * s, x + 0.05 * s], [y - 0.045 * s, y - 0.045 * s], color=ec, lw=0.9, zorder=9)


def icon_doc(ax, x, y, s=1.0, fc="white", ec=INK):
    w, h, c = 0.24 * s, 0.31 * s, 0.075 * s
    ax.add_patch(Polygon([(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2 - c),
                          (x + w / 2 - c, y + h / 2), (x - w / 2, y + h / 2)],
                         fc=fc, ec=ec, lw=1.0, joinstyle="round", zorder=7))
    ax.plot([x + w / 2 - c, x + w / 2 - c, x + w / 2], [y + h / 2, y + h / 2 - c, y + h / 2 - c],
            color=ec, lw=0.8, zorder=8)
    for k in range(3):
        yy = y + 0.03 * s - k * 0.065 * s
        ax.plot([x - w / 2 + 0.045 * s, x + w / 2 - 0.045 * s], [yy, yy], color=ec, lw=0.8, zorder=8)


def icon_llm(ax, x, y, s=1.0, ec="white", fc=SLATE):
    a = 0.17 * s
    for k in (-1, 0, 1):
        d = k * a * 0.3
        for sx in (-1, 1):
            ax.plot([x + sx * a / 2, x + sx * (a / 2 + 0.04 * s)], [y + d, y + d], color=ec, lw=0.8, zorder=7)
            ax.plot([x + d, x + d], [y + sx * a / 2, y + sx * (a / 2 + 0.04 * s)], color=ec, lw=0.8, zorder=7)
    ax.add_patch(FancyBboxPatch((x - a / 2, y - a / 2), a, a, boxstyle="round,pad=0,rounding_size=0.02",
                                fc=fc, ec=ec, lw=1.0, zorder=8))


def icon_db(ax, x, y, w=0.5, h=0.52, fc=DB):
    from matplotlib.patches import Ellipse
    e = 0.13
    ax.add_patch(Rectangle((x - w / 2, y - h / 2 + e / 2), w, h - e, fc=fc, ec=fc, lw=0.5, zorder=7))
    ax.add_patch(Ellipse((x, y - h / 2 + e / 2), w, e, fc=fc, ec=fc, lw=0.5, zorder=7))
    for k in (1, 2):
        ax.add_patch(Arc((x, y - h / 2 + e / 2 + k * (h - e) / 3), w, e, theta1=180, theta2=360,
                         color="white", lw=0.9, zorder=8))
    ax.add_patch(Ellipse((x, y + h / 2 - e / 2), w, e, fc="#8fb5e3", ec="white", lw=0.9, zorder=8))


def icon_magnifier(ax, x, y, s=1.0):
    for k, hh in enumerate((0.07, 0.12, 0.17)):
        ax.add_patch(Rectangle((x - 0.2 * s + k * 0.065 * s, y - 0.1 * s), 0.045 * s, hh * s,
                               fc=MID, ec=INK, lw=0.8, zorder=3))
    ax.add_patch(Circle((x + 0.07 * s, y + 0.03 * s), 0.085 * s, fc="none", ec=INK, lw=1.5, zorder=5))
    ax.plot([x + 0.13 * s, x + 0.21 * s], [y - 0.03 * s, y - 0.11 * s], color=INK, lw=2.0, zorder=5)


def ring_node(ax, x, y, i, attacker, rad=0.115, fs=7):
    if attacker:
        ax.add_patch(Rectangle((x - rad, y - rad), 2 * rad, 2 * rad, fc=RED, ec=INK, lw=0.9, zorder=5))
        ax.text(x, y, str(i), color=INK, ha="center", va="center", fontsize=fs, weight="bold", zorder=6)
    else:
        ax.add_patch(Circle((x, y), rad, fc="white", ec=DB, lw=1.4, zorder=5))
        ax.text(x, y, str(i), color=INK, ha="center", va="center", fontsize=fs, weight="bold", zorder=6)


def fig_architecture():
    W, H = 7.16, 5.56
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.set_aspect("equal")
    ax.axis("off")

    # ================= top row: question, M1 discussion, the network ========
    yt = 4.82
    icon_doc(ax, 0.50, yt, 1.15)
    lab(ax, 0.50, yt - 0.30, "Question $q$\n(Options A–E)", fs=6.3, va="top")
    # M1 container
    ax.add_patch(FancyBboxPatch((1.22, 4.50), 3.44, 0.84, boxstyle="round,pad=0,rounding_size=0.07",
                                fc="#f1f4f8", ec=PILL_E, lw=0.9, zorder=1))
    lab(ax, 1.32, 5.22, "M1 Discussion Module", fs=7.2, ha="left", weight="bold")
    xa, xs_, bw, bh = 1.97, 3.97, 1.34, 0.46
    box(ax, xa, yt, bw, bh, SLATE, "#566779")
    icon_robot(ax, xa - 0.47, yt - 0.02, 0.85, fc="white", ec=INK)
    lab(ax, xa + 0.15, yt, "Agent $i$\nPersona, Memory", fs=5.8)
    box(ax, xs_, yt, bw, bh, SLATE, "#566779")
    icon_doc(ax, xs_ - 0.52, yt, 0.72, fc="white", ec=INK)
    lab(ax, xs_ + 0.12, yt, "Round Snapshot\nFrozen Each Round", fs=5.8)
    arrow(ax, (0.72, yt), (xa - bw / 2, yt))
    lab(ax, 0.98, yt + 0.08, "Prompt", va="bottom")
    arrow(ax, (xa + bw / 2, yt), (xs_ - bw / 2, yt))
    lab(ax, (xa + xs_) / 2, yt + 0.07, "Answer $a_i^{(r)}$", va="bottom")
    # LLM
    box(ax, 0.80, 4.02, 1.34, 0.32, SLATE, "#566779")
    icon_llm(ax, 0.30, 4.02, s=0.85, ec=INK, fc="white")
    lab(ax, 0.92, 4.02, "LLM (DeepSeek)", fs=6.0)
    elbow(ax, (1.37, 4.02), (xa - 0.30, yt - bh / 2), 0, 90, style="<|-|>")
    lab(ax, xa - 0.36, 4.31, "Model\nCall", ha="right")
    # the network
    cx, cy, r = 6.08, 4.70, 0.54
    lab(ax, cx, 5.47, "Decentralised Network (Ring2)", fs=7.2, weight="bold")
    draw_edges(ax, cx, cy, r, lw1=1.0, lw2=0.65)
    for i in range(1, N + 1):
        x, y = ring_xy(i, cx, cy, r)
        ring_node(ax, x, y, i, i in {1, 4})
    x6, y6 = ring_xy(6, cx, cy, r)
    ax.text(x6 - 0.21, y6 - 0.005, "×", fontsize=10, weight="bold", ha="center", va="center", zorder=6)
    arrow(ax, (5.40, yt), (xs_ + bw / 2, yt))
    lab(ax, 4.99, yt + 0.07, "Answers Of\n$\\mathcal{N}(i)$", va="bottom")

    # ================= the pipeline band =====================================
    by0, by1 = 2.72, 3.52
    ax.add_patch(FancyBboxPatch((0.12, by0), 6.92, by1 - by0, boxstyle="round,pad=0,rounding_size=0.05",
                                fc=BAND, ec="#2b5f9e", lw=0.9, zorder=2))
    lab(ax, 3.58, 3.375, "LDT Trust Pipeline: Run Locally By Every Agent After Each Discussion Round",
        fs=7.2, color="white", weight="bold")
    chips = ["Admitted\nContext", "Effective Trust\n$\\tau_{ij}$", "Local Trust\n$L_{ij}$",
             "Signals\n$\\gamma_{ij},\\ \\kappa_{ij},\\ \\mu_{ij}$", "Answers Of\n$\\mathcal{N}[i]$"]
    cxs = [0.80 + 1.39 * k for k in range(5)]
    cyc, cw, ch = 3.02, 1.12, 0.38
    for x, t in zip(cxs, chips):
        box(ax, x, cyc, cw, ch, CHIP, "#2b5f9e", lw=0.8, r=0.04, z=3)
        lab(ax, x, cyc, t, fs=6.4)
    ctop, cbot = cyc + ch / 2, cyc - ch / 2
    # modules as pills under the band, each reading one chip and writing the next
    pills = [("M5 Quarantine", True), ("M4 Reputation\nSharing", True),
             ("M3 Trust\nEstimation", False), ("M2 Evidence\nEncoding", False)]
    py, pw, ph = 2.27, 0.92, 0.36
    pxs = [(cxs[k] + cxs[k + 1]) / 2 for k in range(4)]
    for k, (px, (t, defence)) in enumerate(zip(pxs, pills)):
        box(ax, px, py, pw, ph, DEF if defence else PILL, DEF_E if defence else PILL_E, r=0.16, z=3)
        lab(ax, px, py, t, fs=6.5, weight="bold")
        elbow(ax, (cxs[k + 1] - 0.10, cbot), (px + pw / 2, py), 90, 0)
        elbow(ax, (px - pw / 2, py), (cxs[k] + 0.10, cbot), 0, 90)
    xm5, xm4, xm3, xm2 = pxs

    # snapshot pushes the frozen round into the band
    line(ax, [(xs_, yt - bh / 2), (xs_, 3.80), (cxs[4], 3.80)])
    arrow(ax, (cxs[4], 3.80), (cxs[4], ctop))
    lab(ax, 5.05, 3.86, "Frozen Answers Of Round $r$", va="bottom")
    # the loop closes: admitted context returns to the agent
    xl = xa + 0.30
    line(ax, [(cxs[0], ctop), (cxs[0], 3.68), (xl, 3.68)])
    arrow(ax, (xl, 3.68), (xl, yt - bh / 2))
    lab(ax, xl + 0.06, 4.10, "Admitted Context\nFor Round $r+1$", ha="left")

    # ================= under the band: stores, peers, evaluation =============
    pb = py - ph / 2
    # M5 note
    lab(ax, xm5, pb - 0.07, "$\\tau_{ij}<\\theta$: Answer Shown,\nReasoning Withheld", va="top", style="italic")
    # trust store under M3
    ydb = 1.22
    icon_db(ax, xm3, ydb)
    lab(ax, xm3, ydb - 0.34, "Trust Row Of Agent $i$\nPrivate, Kept Across Questions", va="top")
    arrow(ax, (xm3, ydb + 0.26), (xm3, pb))
    lab(ax, xm3 + 0.06, 1.80, "Previous Trust\n$\\tau_{ij}^{(r-1)}$", fs=6.0, linespacing=1.6, ha="left")
    lab(ax, xm3 - 0.07, 1.80, "Score $s_{ij}$,\nMoving Average", ha="right", style="italic")
    elbow(ax, (xm4 + 0.33, pb), (xm3 - 0.25, ydb), 90, 0)
    lab(ax, 3.56, ydb + 0.06, "$\\tau_{ij}^{(r)}$", va="bottom")
    # witnesses under M4
    xw, yw = 2.42, 0.86
    box(ax, xw, yw, 1.16, 0.62, CARD, CARD_E, r=0.05)
    for dx in (-0.36, 0, 0.36):
        icon_robot(ax, xw + dx, yw + 0.07, 0.9, fc="#f4f7fc", ec="#33485f")
    lab(ax, xw, yw - 0.20, "Witnesses $W_j=\\mathcal{N}(j)$", fs=6.3)
    arrow(ax, (xw + 0.2, yw + 0.31), (xw + 0.2, pb), style="<|-|>")
    lab(ax, xw + 0.14, 1.52, "Gossip:\nReports $L_{xj}$", ha="right")
    # M2 note
    lab(ax, xm2, pb - 0.07, "Exact Match Against\nReference Set $\\mathcal{R}_{ij}$", va="top", style="italic")
    # offline evaluation
    ex0, ex1, ey0, ey1 = 5.22, 7.04, 0.14, 1.30
    ax.add_patch(FancyBboxPatch((ex0, ey0), ex1 - ex0, ey1 - ey0, boxstyle="round,pad=0,rounding_size=0.05",
                                fc="white", ec=GREY, lw=1.0, ls=(0, (4, 2)), zorder=2))
    icon_magnifier(ax, ex0 + 0.33, ey1 - 0.25, 0.95)
    lab(ax, ex0 + 0.64, ey1 - 0.24, "Offline Evaluation\n(Researchers Only)", fs=6.6, ha="left", weight="bold")
    lab(ax, (ex0 + ex1) / 2, ey0 + 0.36,
        "Reads $y_q$, $z_q$ And The\nSeeded-Mistake Log; Computes\nHA, ASR, DR, AUROC; Never\nFed Back To The Agents", fs=6.0)
    xe = 6.80
    arrow(ax, (xe, cbot), (xe, ey1), ls=(0, (3, 2)), color=INK)
    lab(ax, xe - 0.06, 1.62, "Stored Run", ha="right", color=GREY)

    # ================= legend ================================================
    lx, ly, dy = 0.26, 1.42, 0.172
    lab(ax, 0.14, ly + 0.19, "Legend", fs=6.8, ha="left", weight="bold")
    rows = ["Honest Agent", "Attacker (Holds $z_q$)", "Seeded Honest Mistake", "Hears (Nearest)",
            "Hears (Second Nearest)", "Data Passed On", "Module, Always Active", "Module, Defence On Only"]
    for k, t in enumerate(rows):
        y = ly - k * dy
        if k == 0:
            ax.add_patch(Circle((lx, y), 0.055, fc="white", ec=DB, lw=1.2, zorder=5))
        elif k == 1:
            ax.add_patch(Rectangle((lx - 0.055, y - 0.055), 0.11, 0.11, fc=RED, ec=INK, lw=0.8, zorder=5))
        elif k == 2:
            ax.text(lx, y + 0.005, "×", fontsize=9, weight="bold", ha="center", va="center")
        elif k == 3:
            ax.plot([lx - 0.11, lx + 0.11], [y, y], color=GREY, lw=1.0)
        elif k == 4:
            ax.plot([lx - 0.11, lx + 0.11], [y, y], color="#8c8c8c", lw=0.8, ls=(0, (3, 2)))
        elif k == 5:
            box(ax, lx, y, 0.22, 0.10, CHIP, "#2b5f9e", lw=0.8, r=0.02)
        else:
            d = k == 7
            box(ax, lx, y, 0.22, 0.10, DEF if d else PILL, DEF_E if d else PILL_E, lw=0.8, r=0.05)
        lab(ax, lx + 0.19, y, t, fs=6.3, ha="left")
    save(fig, "fig_architecture")


if __name__ == "__main__":
    fig_topology()
    fig_architecture()
