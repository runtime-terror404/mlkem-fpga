"""
dim_anim.py -- why the Shortest Vector Problem becomes impossible in
higher dimensions (the last act of the lattice story).

Brute-force SVP in dimension d:
    try every coefficient vector (c1..cd) with |ci| <= m, compute the
    vector's length, keep the shortest      ->  (2m+1)^d = 11^d candidates.

Scene 1 (2D):  the search box is a square of side a -> a^2 candidates.
Scene 2 (3D):  the box is a cube -> a^3 candidates (rotating point cloud).
Scene 3 (log chart):  d = 2..30 -> 11^d explodes; by d = 26 it passes the
    "age of the Universe at 10^9 checks/s" line (~4.4e26 checks).
    ML-KEM lives at lattice dimension 512-1024.

Run:
    .venv/bin/python python/lattice/dim_anim.py            # -> mp4
    .venv/bin/python python/lattice/dim_anim.py --gif      # -> gif
    .venv/bin/python python/lattice/dim_anim.py --show     # live window
"""

import argparse
from pathlib import Path

import numpy as np
from matplotlib.patches import Rectangle
from matplotlib.ticker import NullLocator

import lattice_anim as la

HERE = Path(__file__).parent
FPS = la.FPS

LIM2 = 7.0                    # 2D view half-width
M_MAX = 5                     # coefficients in [-5, 5]
A_SIDE = 2 * M_MAX + 1        # a = 11

# 13.8 billion years, at 1e9 candidate checks per second
LIMIT = 1e9 * 13.8e9 * 3.15576e7

PTS2 = [(x, y) for x in range(-M_MAX, M_MAX + 1)
                for y in range(-M_MAX, M_MAX + 1)]
PTS3 = np.array([(x, y, z)
                 for x in range(-M_MAX, M_MAX + 1)
                 for y in range(-M_MAX, M_MAX + 1)
                 for z in range(-M_MAX, M_MAX + 1)], dtype=float)


def project(P, az, el=0.38):
    """Cheap oblique projection of 3-D points to 2-D for a spinning view."""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    c, s = np.cos(az), np.sin(az)
    x1 = c * x - s * y
    y1 = s * x + c * y
    return x1, np.cos(el) * z + np.sin(el) * y1


# ---------------------------------------------------------------- timeline
def build_timeline():
    frames = []

    # ---- scene 1: 2D square ---------------------------------------------
    for m in range(0, M_MAX + 1):
        a = 2 * m + 1
        cap = (f"Dimension 2:  search box side a = {a}  →  a² = {a * a} candidates",
               "brute-force SVP: try every coefficient pair (c₁, c₂) ∈ [−m, m]², "
               "keep the shortest vector")
        frames += [{"phase": "2d", "m": m, "cap": cap}] * 8
    a = A_SIDE
    frames += [{"phase": "2d", "m": M_MAX,
                "cap": (f"Dimension 2:  a² = {a}² = {a * a} candidates — still trivial",
                        "we can just look at the grid and see every short vector")}] * 25

    # ---- scene 2: 3D cube spinning --------------------------------------
    k = 0
    for m in range(0, M_MAX + 1):
        a = 2 * m + 1
        cap = (f"Dimension 3:  cube side a = {a}  →  a³ = {a ** 3} candidates",
               "same idea in 3-D: the search box is a cube and the count is a³")
        for _ in range(12):
            frames.append({"phase": "3d", "m": m, "az": 0.55 + k * 0.013,
                           "cap": cap})
            k += 1
    cap = (f"Dimension 3:  a³ = {a}³ = {a ** 3} — small too",
           "the box is a volume now — and the next dimensions have no picture")
    for _ in range(30):
        frames.append({"phase": "3d", "m": M_MAX, "az": 0.55 + k * 0.013,
                       "cap": cap})
        k += 1

    # ---- scene 3: log chart d = 2..30 -----------------------------------
    cap0 = ("Now let the dimension d grow:  candidates = a^d = 11^d",
            "brute-force SVP: test every coefficient vector in [−5, 5]^d "
            "→ 11^d vectors")
    frames += [{"phase": "chart", "nd": 0, "show_limit": False,
                "cap": cap0}] * 25

    cap_bars = ("Candidates explode exponentially with dimension",
                "each bar is one dimension: 11^d — the 2-D area a² becomes "
                "a d-dimensional volume a^d")
    for nd in range(1, 30):              # reveal bars for d = 2 .. 30
        frames += [{"phase": "chart", "nd": nd, "show_limit": False,
                    "cap": cap_bars}] * 2

    cap_lim = ("The volume a^d beats every computer",
               "brute force at 10⁹ checks/s:   d = 10 → 26 s   ·   d = 16 → 1.5 yr\n"
               "d = 26 → 2.7× the age of the Universe  (dashed line = 4.4×10²⁶ checks)")
    frames += [{"phase": "chart", "nd": 29, "show_limit": True,
                "cap": cap_lim}] * 35

    cap_end = ("Shortest Vector Problem: brute force is impossible at high d",
               "ML-KEM runs on lattices of dimension 512–1024 → 11^d is "
               "inconceivable there")
    frames += [{"phase": "chart", "nd": 29, "show_limit": True,
                "cap": cap_end}] * 70
    return frames


TIMELINE = build_timeline()
TOTAL = len(TIMELINE)


# ------------------------------------------------------------------ drawing
def draw_2d(ax, state):
    ax.clear()
    ax.set_xlim(-LIM2, LIM2)
    ax.set_ylim(-LIM2, LIM2)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.plot([-LIM2, LIM2], [0, 0], color="#e5e7eb", lw=1.0, zorder=0)
    ax.plot([0, 0], [-LIM2, LIM2], color="#e5e7eb", lw=1.0, zorder=0)

    m = state["m"]
    a = 2 * m + 1
    la.draw_dots(ax, PTS2, "#c9cfd6", size=16)
    inside = [p for p in PTS2 if max(abs(p[0]), abs(p[1])) <= m]
    la.draw_dots(ax, inside, la.C_LATTICE, size=30)
    ax.add_patch(Rectangle((-m - 0.5, -m - 0.5), a, a, fill=False,
                           edgecolor=la.C_LATTICE, lw=2.0, zorder=5))
    title, sub = state["cap"]
    la.caption(ax, title, sub)


def draw_3d(ax, state):
    ax.clear()
    ax.set_xlim(-9, 9)
    ax.set_ylim(-9, 9)
    ax.set_aspect("equal")
    ax.axis("off")

    m, az = state["m"], state["az"]
    a = 2 * m + 1
    sx, sy = project(PTS3, az)
    mask = np.max(np.abs(PTS3), axis=1) <= m
    ax.scatter(sx[mask], sy[mask], s=9, color=la.C_LATTICE, alpha=0.75,
               linewidths=0, zorder=3)

    # wireframe of the search cube [-m-0.5, m+0.5]^3
    half = m + 0.5
    corners = np.array([(dx, dy, dz)
                        for dx in (-half, half)
                        for dy in (-half, half)
                        for dz in (-half, half)], dtype=float)
    cx, cy = project(corners, az)
    for i in range(8):
        for j in range(i + 1, 8):
            if np.sum(corners[i] != corners[j]) == 1:
                ax.plot([cx[i], cx[j]], [cy[i], cy[j]],
                        color="#a5b4fc", lw=1.1, zorder=2)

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
        ax.axhline(LIMIT, ls="--", lw=1.4, color="#b91c1c")
        ax.text(2.2, LIMIT * 2.0,
                "age of the Universe at 10⁹ checks/s\n≈ 4.4×10²⁶ candidates",
                ha="left", va="bottom", fontsize=9, color="#b91c1c")

    title, sub = state["cap"]
    la.caption(ax, title, sub)


def draw_state(ax, state):
    if state["phase"] == "2d":
        draw_2d(ax, state)
    elif state["phase"] == "3d":
        draw_3d(ax, state)
    else:
        draw_chart(ax, state)


# -------------------------------------------------------------------- main
def main():
    parser = argparse.ArgumentParser(
        description="Dimension scaling: a^2 -> a^3 -> a^d and impossible SVP.")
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
        out = HERE / "dim_anim.gif"
    else:
        out = HERE / "dim_anim.mp4"

    if args.gif:
        anim.save(str(out), writer=PillowWriter(fps=FPS))
    else:
        anim.save(str(out), writer=FFMpegWriter(fps=FPS))
    print(f"wrote {out}  ({TOTAL} frames, {TOTAL / FPS:.1f} s at {FPS} fps)")


if __name__ == "__main__":
    main()
