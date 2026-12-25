"""
search_anim.py -- from rounding to searching, then dimension explosion.

Continues from lwe_anim.py: with the BAD basis, rounding the coordinates gave
the wrong point, so decoding must SEARCH instead:

  1. RECAP      bad basis, t = A·s + e, rounding gives the wrong point (3, 2).
  2. BOX        search window = a square of side a = 11 around t
                -> a^2 = 121 lattice points to test.
  3. SCAN       test all 121 candidates one by one; track the nearest so far;
                the winner is (1, 1) at d = 0.53  (the real A·s).
  4. 3-D        same window one dimension up: a cube -> a^3 = 1,331.
  5. CHART      d dimensions -> a^d = 11^d; by d = 26 it passes the
                "age of the Universe at 10^9 checks/s" line (~4.4e26).
                The y-axis is LOGARITHMIC, so the exponential looks like a
                straight line: log10(11^d) = 1.04*d.

Run:
    .venv/bin/python python/lattice/search_anim.py            # -> mp4
    .venv/bin/python python/lattice/search_anim.py --gif      # -> gif
    .venv/bin/python python/lattice/search_anim.py --show     # live window
"""

import argparse
from pathlib import Path

import numpy as np
from matplotlib.patches import Rectangle
from matplotlib.ticker import NullLocator

import lattice_anim as la
import lwe_anim as lw
import dim_anim as dim

HERE = Path(__file__).parent
FPS = la.FPS

LIM2 = 7.0
PTS2 = dim.PTS2              # 11 x 11 = 121 points in [-5, 5]^2
PTS3 = dim.PTS3
project = dim.project
M_MAX = dim.M_MAX
LIMIT = dim.LIMIT            # 4.35e26 = 13.8 Gyr at 1e9 checks/s

T_PT = lw.T_PT


def _scan_records():
    """One record per candidate: (current, k, best_so_far, best_distance)."""
    recs = []
    best, best_d = None, None
    for k, p in enumerate(PTS2, start=1):
        d = lw.dist_to_t(p)
        if best is None or d < best_d:
            best, best_d = p, d
        recs.append((p, k, best, best_d))
    return recs


SCAN = _scan_records()


# ---------------------------------------------------------------- timeline
def build_timeline():
    frames = []

    # ---- 1) recap of the last demo: bad basis -> rounding failed ---------
    frames += [{"phase": "recap", "cap": (
        "Last demo: bad basis → rounding gave the WRONG point",
        "so decode by SEARCH: test the lattice points around t, keep the closest")}] * 30

    # ---- 2) the square search window ------------------------------------
    frames += [{"phase": "box", "cap": (
        "Search window = a square of side a = 11 around t",
        "candidates to test = a² = 121  (every lattice point inside the box)")}] * 20

    # ---- 3) scan all 121 candidates -------------------------------------
    for cur, k, best, bd in SCAN:
        cap = ("Test all a² = 121 lattice points in the box",
               f"testing {lw.fmt_tup(cur)}  ({k}/121)   ·   nearest so far: "
               f"{lw.fmt_tup(best)}  d = {bd:.2f}")
        frames.append({"phase": "scan", "cur": cur, "k": k, "best": best,
                       "best_d": bd, "cap": cap})

    frames += [{"phase": "scan_done", "best": SCAN[-1][2],
                "best_d": SCAN[-1][3], "cap": (
        "2-D solved: nearest lattice point is (1, 1), d = 0.53 ✓",
        "121 checks = instant.  Now add a dimension…")}] * 25

    # ---- 4) 3-D: the square becomes a cube ------------------------------
    k = 0
    for m in range(0, M_MAX + 1):
        a = 2 * m + 1
        cap = (f"Dimension 3: the box is a cube, side a = {a} → a³ = {a ** 3}",
               "the search area a² became a volume a³ — same window, "
               "one more dimension")
        for _ in range(12):
            frames.append({"phase": "3d", "m": m, "az": 0.55 + k * 0.013,
                           "cap": cap})
            k += 1
    cap = ("Dimension 3: a³ = 11³ = 1,331 candidates — still easy",
           "but every new dimension multiplies the count by a = 11 again")
    for _ in range(30):
        frames.append({"phase": "3d", "m": M_MAX, "az": 0.55 + k * 0.013,
                       "cap": cap})
        k += 1

    # ---- 5) chart: a^d crosses the age of the Universe ------------------
    frames += [{"phase": "chart", "nd": 0, "show_limit": False,
                "cap": ("Now let the dimension d grow:  candidates = a^d = 11^d",
                        "each new dimension adds an axis and multiplies the "
                        "search space by 11")}] * 25

    cap_bars = ("Candidates explode exponentially with dimension",
                "each bar is one dimension: 11^d")
    for nd in range(1, 30):              # reveal bars for d = 2 .. 30
        frames += [{"phase": "chart", "nd": nd, "show_limit": False,
                    "cap": cap_bars}] * 2

    cap_lim = ("The volume a^d beats every computer",
               "brute force at 10⁹ checks/s:   d = 10 → 26 s   ·   d = 16 → 1.5 yr\n"
               "d = 26 → 2.7× the age of the Universe  (dashed line = 4.4×10²⁶ checks)")
    frames += [{"phase": "chart", "nd": 29, "show_limit": True,
                "cap": cap_lim}] * 40

    cap_end = ("Shortest Vector Problem: brute force is impossible at high d",
               "ML-KEM runs on lattices of dimension 512–1024 → 11^d is "
               "inconceivable there")
    frames += [{"phase": "chart", "nd": 29, "show_limit": True,
                "cap": cap_end}] * 70
    return frames


TIMELINE = build_timeline()
TOTAL = len(TIMELINE)


# ------------------------------------------------------------------ drawing
def _setup_2d(ax):
    ax.clear()
    ax.set_xlim(-LIM2, LIM2)
    ax.set_ylim(-LIM2, LIM2)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.plot([-LIM2, LIM2], [0, 0], color="#e5e7eb", lw=1.0, zorder=0)
    ax.plot([0, 0], [-LIM2, LIM2], color="#e5e7eb", lw=1.0, zorder=0)


def _draw_t(ax):
    ax.scatter([T_PT[0]], [T_PT[1]], marker="D", s=70, color=lw.C_T,
               edgecolors="white", linewidths=0.8, zorder=10)
    ax.text(T_PT[0] + 0.22, T_PT[1] - 0.02, "t", color=lw.C_T, fontsize=12,
            fontweight="bold", va="center", zorder=10)


def draw_recap(ax, state):
    """Same picture as the end of lwe_anim: bad basis + wrong rounding."""
    _setup_2d(ax)
    la.draw_dots(ax, PTS2, "#c9cfd6", size=14)
    la.draw_arrows(ax, lw.BAD_ARROWS)
    la.highlight_dot(ax, lw.AS, la.C_LATTICE)
    ax.text(0.72, 1.30, "A·s", color=la.C_LATTICE, fontsize=11,
            fontweight="bold", ha="right", va="bottom", zorder=9)
    la.arrow(ax, lw.AS, T_PT, lw.C_ERR, lw=2.4, mutation_scale=15)
    ax.text(1.10, 1.12, "e", color=lw.C_ERR, fontsize=11, fontweight="bold",
            ha="right", va="bottom", zorder=9)
    _draw_t(ax)
    ax.plot([lw.WRONG[0], T_PT[0]], [lw.WRONG[1], T_PT[1]], ls="--", lw=1.4,
            color=lw.C_WRONG, alpha=0.6, zorder=2)
    ax.scatter([lw.WRONG[0]], [lw.WRONG[1]], marker="X", s=130,
               color=lw.C_WRONG, zorder=9)
    ax.text(lw.WRONG[0] + 0.3, lw.WRONG[1] + 0.05,
            f"rounding guess {lw.fmt_tup(lw.WRONG)}", color=lw.C_WRONG,
            fontsize=10, va="center", zorder=9)
    title, sub = state["cap"]
    la.caption(ax, title, sub)


def draw_box(ax, state):
    _setup_2d(ax)
    la.draw_dots(ax, PTS2, la.C_LATTICE, size=22)
    ax.add_patch(Rectangle((-5.5, -5.5), 11, 11, fill=False,
                           edgecolor=la.C_LATTICE, lw=2.0, zorder=5))
    _draw_t(ax)
    title, sub = state["cap"]
    la.caption(ax, title, sub)


def draw_scan(ax, state):
    _setup_2d(ax)
    la.draw_dots(ax, PTS2, "#b8c0c9", size=18)
    ax.add_patch(Rectangle((-5.5, -5.5), 11, 11, fill=False,
                           edgecolor="#94a3b8", lw=1.5, zorder=2))
    cur = state["cur"]
    ax.scatter([cur[0]], [cur[1]], s=130, facecolors="none",
               edgecolors="#d97706", linewidths=2.0, zorder=8)
    b = state["best"]
    ax.scatter([b[0]], [b[1]], s=210, facecolors="none",
               edgecolors="#059669", linewidths=2.2, zorder=7)
    _draw_t(ax)
    title, sub = state["cap"]
    la.caption(ax, title, sub)


def draw_scan_done(ax, state):
    _setup_2d(ax)
    la.draw_dots(ax, PTS2, "#b8c0c9", size=18)
    b = state["best"]
    ax.scatter([b[0]], [b[1]], s=240, facecolors="none", edgecolors="#059669",
               linewidths=2.4, zorder=7)
    ax.text(b[0] + 0.35, b[1] + 0.35, f"nearest {lw.fmt_tup(b)}",
            color="#059669", fontsize=10.5, fontweight="bold", zorder=9)
    _draw_t(ax)
    title, sub = state["cap"]
    la.caption(ax, title, sub)


def draw_chart(ax, state):
    ax.clear()
    ax.set_xlim(1, 32)
    ax.set_ylim(1, 1e33)
    ax.set_yscale("log")
    ax.set_xlabel("dimension d", fontsize=11)
    ax.set_ylabel("candidates  (2m+1)^d = 11^d", fontsize=11)
    ax.set_xticks(list(range(2, 31, 2)))
    ax.tick_params(axis="x", labelsize=9)
    ax.set_yticks([1e0, 1e5, 1e10, 1e15, 1e20, 1e25, 1e30])
    ax.set_yticklabels([r"$10^0$", r"$10^5$", r"$10^{10}$", r"$10^{15}$",
                        r"$10^{20}$", r"$10^{25}$", r"$10^{30}$"], fontsize=9)
    ax.yaxis.set_minor_locator(NullLocator())
    ax.grid(True, axis="y", color="#e5e7eb", lw=0.7)
    ax.set_axisbelow(True)

    nd = state["nd"]
    for d in range(2, 2 + nd):
        v = 11 ** d
        col = "#1f77b4" if v < LIMIT else "#dc2626"
        ax.vlines(d, 1, v, color=col, lw=4.6, alpha=0.9)
        ax.scatter([d], [v], s=14, color=col, zorder=5)

    if state["show_limit"]:
        xs = list(range(2, 31))
        ax.plot(xs, [11 ** d for d in xs], color="#334155", lw=1.1,
                alpha=0.55, zorder=6)
        ax.axhline(LIMIT, ls="--", lw=1.4, color="#b91c1c")
        ax.text(2.2, LIMIT * 2.0,
                "age of the Universe at 10⁹ checks/s\n≈ 4.4×10²⁶ candidates",
                ha="left", va="bottom", fontsize=9, color="#b91c1c")
        ax.text(2.2, 3e23,
                "y-axis is LOGARITHMIC:  log₁₀(11^d) = 1.04·d\n"
                "→ the straight line IS the exponential 11^d",
                ha="left", va="bottom", fontsize=9.5, color="#374151")

    title, sub = state["cap"]
    la.caption(ax, title, sub)


def draw_state(ax, state):
    p = state["phase"]
    if p == "recap":
        draw_recap(ax, state)
    elif p == "box":
        draw_box(ax, state)
    elif p == "scan":
        draw_scan(ax, state)
    elif p == "scan_done":
        draw_scan_done(ax, state)
    elif p == "3d":
        dim.draw_3d(ax, state)      # identical 3-D scene to dim_anim
    else:
        draw_chart(ax, state)


# -------------------------------------------------------------------- main
def main():
    parser = argparse.ArgumentParser(
        description="From nearest-vector search in 2-D to the dimension "
                    "explosion (age-of-Universe chart).")
    parser.add_argument("--gif", action="store_true",
                        help="save a GIF instead of MP4")
    parser.add_argument("--show", action="store_true",
                        help="open a live animation window")
    parser.add_argument("--out", type=Path, default=None,
                        help="output file")
    args = parser.parse_args()

    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation, FFMpegWriter, PillowWriter

    fig, ax = plt.subplots(figsize=(7.6, 7.6), dpi=110)
    fig.subplots_adjust(left=0.06, right=0.97, top=0.98, bottom=0.08)

    anim = FuncAnimation(fig, lambda i: draw_state(ax, TIMELINE[i]),
                         frames=TOTAL, interval=1000 / FPS, repeat=False)

    if args.show:
        plt.show()
        return

    if args.out is not None:
        out = args.out
    elif args.gif:
        out = HERE / "search_anim.gif"
    else:
        out = HERE / "search_anim.mp4"

    if args.gif:
        anim.save(str(out), writer=PillowWriter(fps=FPS))
    else:
        anim.save(str(out), writer=FFMpegWriter(fps=FPS))
    print(f"wrote {out}  ({TOTAL} frames, {TOTAL / FPS:.1f} s at {FPS} fps)")


if __name__ == "__main__":
    main()
