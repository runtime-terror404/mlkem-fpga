"""
lwe_anim.py -- LWE in the lattice picture:  t = A·s + e.

Continues from the populated grid of lattice_anim.py (same lattice Z²,
same GOOD/BAD bases). No dot-filling animation here -- the grid is
already there.

Scene 1 -- GOOD basis  A = [[1,0],[0,1]] = [u v]:
    secret s = (1, 1),  walk 1·u + 1·v  ->  A·s = (1, 1)  (lattice point)
    error e = (0.4, -0.35)  ->  t = A·s + e = (1.4, 0.65)
    Decoding: coordinates of t in this basis are (1.4, 0.65);
              rounding gives (1, 1) = s   ->  EASY.

Scene 2 -- BAD basis   A = [w1 w2] with w1=(5,4), w2=(1,1):
    det = 1, so the SAME lattice, the SAME point A·s = (1, 1) is
    now 0·w1 + 1·w2  (secret s = (0, 1)),  the SAME error e,
    the SAME t = (1.4, 0.65).
    But now  A⁻¹·t = (0.75, -2.35)  ->  rounding gives (1, -2)
    -> 1·w1 - 2·w2 = (3, 2), a WRONG point (distance 2.09 instead of 0.53).
    A⁻¹ stretched the tiny error to (0.75, -3.35) in coefficient space:
    the bad basis forces a SEARCH instead of one rounding step.

Run:
    .venv/bin/python python/lattice/lwe_anim.py            # -> mp4
    .venv/bin/python python/lattice/lwe_anim.py --gif      # -> gif
    .venv/bin/python python/lattice/lwe_anim.py --show     # live window
"""

import argparse
import math
from pathlib import Path

import numpy as np

import lattice_anim as la        # reuse: constants, colours, drawing helpers

HERE = Path(__file__).parent
FPS = la.FPS

# ---------------------------------------------------------------- the data
AS = (1, 1)                     # lattice point A·s
E = (0.4, -0.35)                # small error (continuous picture)
T_PT = (AS[0] + E[0], AS[1] + E[1])          # t = A·s + e = (1.3, 0.75)

# good basis: A = [[1,0],[0,1]] -> A⁻¹ = identity
EST_GOOD = T_PT
ROUND_GOOD = (round(EST_GOOD[0]), round(EST_GOOD[1]))

# bad basis: A = [w1 w2] = [[5,1],[4,1]] -> A⁻¹ = [[1,-1],[-4,5]]
def bad_coords(x, y):
    """Coordinates of (x, y) in the bad basis: A⁻¹·(x, y)."""
    return (x - y, -4 * x + 5 * y)

EST_BAD = bad_coords(*T_PT)                   # (0.55, -1.45)
ROUND_BAD = (round(EST_BAD[0]), round(EST_BAD[1]))    # (1, -1)
WRONG = (ROUND_BAD[0] * la.BAD[0][0] + ROUND_BAD[1] * la.BAD[1][0],
         ROUND_BAD[0] * la.BAD[0][1] + ROUND_BAD[1] * la.BAD[1][1])   # (4, 3)
E_BAD = bad_coords(*E)                        # (0.55, -2.45): A⁻¹ amplifies e

D_AS = math.hypot(T_PT[0] - AS[0], T_PT[1] - AS[1])
D_WRONG = math.hypot(T_PT[0] - WRONG[0], T_PT[1] - WRONG[1])


def dist_to_t(p):
    return math.hypot(p[0] - T_PT[0], p[1] - T_PT[1])


NEAREST = sorted(la.POINTS, key=dist_to_t)
N0, N1, N2 = NEAREST[0], NEAREST[1], NEAREST[2]

# local bad-basis arrow specs (w2 label moved clear of the t marker)
BAD_ARROWS = [
    ((5, 4), la.C_W1, "w₁ = (5, 4)", (5.0, 4.55), "center", "bottom"),
    ((1, 1), la.C_W2, "w₂ = (1, 1)", (-0.25, 0.5), "right", "center"),
]

C_T = "#dc2626"                 # t marker
C_ERR = "#111827"               # error arrow e
C_WRONG = "#dc2626"             # wrong rounding guess
C_GRID = "#c9cfd6"              # populated lattice dots

S_WALK = 10                     # frames per walk segment
S_ERR = 15                      # frames to grow the error arrow


def fmt_f(v):
    return f"{v:.2f}".replace("-", "−")


def fmt_tup(p):
    return f"({la.fmt_int(p[0])}, {la.fmt_int(p[1])})"


# ---------------------------------------------------------------- timeline
def build_timeline():
    frames = []

    def add(state, n=1):
        frames.extend([state] * n)

    # ================= scene 1: good basis =================
    add({"basis": "good", "walk": None, "as_dot": False,
         "err_t": None, "t_marker": False, "wrong_marker": False,
         "cap": ("t = A·s + e  —  a point near the lattice",
                 "grid is already populated (from the last demo). "
                 "Pick the secret s = (1, 1)")}, 20)

    for f in range(1, S_WALK + 1):              # walk 1·u
        add({"basis": "good",
             "walk": {"start": (0, 0), "end": (1, 0), "t": f / S_WALK,
                      "color": la.C_U, "trail": None},
             "as_dot": False, "err_t": None, "t_marker": False,
             "wrong_marker": False,
             "cap": ("A·s = 1·u + 1·v  →  build it tip-to-tail",
                     "step 1: grow 1·u from the origin")})

    for f in range(1, S_WALK + 1):              # walk 1·v
        add({"basis": "good",
             "walk": {"start": (1, 0), "end": (1, 1), "t": f / S_WALK,
                      "color": la.C_V,
                      "trail": ((0, 0), (1, 0), la.C_U)},
             "as_dot": False, "err_t": None, "t_marker": False,
             "wrong_marker": False,
             "cap": ("A·s = 1·u + 1·v  →  build it tip-to-tail",
                     "step 2: continue with 1·v from the tip of u")})

    add({"basis": "good", "walk": None, "as_dot": True,
         "err_t": None, "t_marker": False, "wrong_marker": False,
         "cap": ("A·s = (1, 1)  is a lattice point",
                 "s is the coefficient vector — A·s lands exactly on a dot")},
        20)

    for f in range(1, S_ERR + 1):               # grow error arrow e
        add({"basis": "good", "walk": None, "as_dot": True,
             "err_t": f / S_ERR, "t_marker": False, "wrong_marker": False,
             "cap": ("Add the error:  t = A·s + e",
                     f"e = ({fmt_f(E[0])}, {fmt_f(E[1])})  —  small next to "
                     "the basis vectors")})

    add({"basis": "good", "walk": None, "as_dot": True,
         "err_t": 1.0, "t_marker": True, "wrong_marker": False,
         "cap": ("t = A·s + e  sits near the lattice — but not ON it",
                 "decoding = find the nearest lattice point (that is A·s), "
                 "then read its coordinates = s")}, 35)

    add({"basis": "good", "walk": None, "as_dot": True,
         "err_t": 1.0, "t_marker": True, "wrong_marker": False,
         "cap": ("GOOD basis:  decode = one rounding step",
                 f"t in this basis is just ({fmt_f(EST_GOOD[0])}, "
                 f"{fmt_f(EST_GOOD[1])})  →  round  →  "
                 f"({ROUND_GOOD[0]}, {ROUND_GOOD[1]}) = A·s  ✓\n"
                 f"error e stays small in coefficient space  (‖e‖ = {D_AS:.2f})")},
        55)

    # ================= scene 2: bad basis =================
    add({"basis": "bad", "walk": None, "as_dot": True,
         "err_t": 1.0, "t_marker": True, "wrong_marker": False,
         "cap": ("Now BAD basis  A = [w₁ w₂]:  det = 1 → the SAME lattice",
                 "w₁ = (5, 4),  w₂ = (1, 1);  the same dot (1, 1) is now "
                 "0·w₁ + 1·w₂  →  secret s = (0, 1)")}, 30)

    for f in range(1, S_WALK + 1):              # walk 1·w2
        add({"basis": "bad",
             "walk": {"start": (0, 0), "end": (1, 1), "t": f / S_WALK,
                      "color": la.C_W2, "trail": None},
             "as_dot": False, "err_t": None, "t_marker": False,
             "wrong_marker": False,
             "cap": ("Same lattice point, built from the bad basis",
                     "A·s = 0·w₁ + 1·w₂  →  grow 1·w₂ from the origin")})

    add({"basis": "bad", "walk": None, "as_dot": True,
         "err_t": None, "t_marker": False, "wrong_marker": False,
         "cap": ("Same A·s = (1, 1) — same dot",
                 f"secret s = (0, 1) in this basis;  the error is still "
                 f"e = ({fmt_f(E[0])}, {fmt_f(E[1])})")}, 15)

    for f in range(1, S_ERR + 1):               # same error again
        add({"basis": "bad", "walk": None, "as_dot": True,
             "err_t": f / S_ERR, "t_marker": False, "wrong_marker": False,
             "cap": ("Add the SAME error e:  t = A·s + e",
                     "t lands in exactly the same place as before")})

    add({"basis": "bad", "walk": None, "as_dot": True,
         "err_t": 1.0, "t_marker": True, "wrong_marker": False,
         "cap": ("Try to decode in the bad basis:  round the coordinates",
                 f"A⁻¹·t = ({fmt_f(EST_BAD[0])}, {fmt_f(EST_BAD[1])})   "
                 "(A⁻¹ = [[1, −1], [−4, 5]])")}, 35)

    add({"basis": "bad", "walk": None, "as_dot": True,
         "err_t": 1.0, "t_marker": True, "wrong_marker": True,
         "cap": (f"Rounding gives  {fmt_tup(ROUND_BAD)}  →  "
                 f"{la.fmt_combo(ROUND_BAD[0], ROUND_BAD[1], 'w₁', 'w₂')} "
                 f"= {fmt_tup(WRONG)}   ✗ WRONG point",
                 f"distance to t = {D_WRONG:.2f},  while A·s is only {D_AS:.2f} away.\n"
                 f"Why?  A⁻¹ stretched the small error:  "
                 f"A⁻¹·e = ({fmt_f(E_BAD[0])}, {fmt_f(E_BAD[1])})")}, 55)

    add({"basis": "bad", "walk": None, "as_dot": True,
         "err_t": 1.0, "t_marker": True, "wrong_marker": True,
         "cap": ("So decode by SEARCH: test nearby lattice points, keep the closest",
                 f"nearest: {fmt_tup(N0)} d = {dist_to_t(N0):.2f} ✓   next: "
                 f"{fmt_tup(N1)} d = {dist_to_t(N1):.2f}, "
                 f"{fmt_tup(N2)} d = {dist_to_t(N2):.2f}\n"
                 "good basis: one rounding step.  bad basis: a search — "
                 "this is the lattice decoding problem")}, 65)
    return frames


TIMELINE = build_timeline()
TOTAL = len(TIMELINE)


# ------------------------------------------------------------------ drawing
def draw_state(ax, state):
    la.setup_axes(ax)
    la.draw_dots(ax, la.POINTS, C_GRID, size=16)     # populated lattice

    la.draw_arrows(ax, la.GOOD_ARROWS if state["basis"] == "good"
                   else BAD_ARROWS)

    if state["walk"] is not None:
        la.draw_walk(ax, state["walk"])

    if state["as_dot"]:
        la.highlight_dot(ax, AS, la.C_LATTICE)

        ax.text(0.72, 1.30, "A·s", color=la.C_LATTICE, fontsize=11,
                fontweight="bold", ha="right", va="bottom", zorder=9)

    if state["err_t"] is not None:
        cur = (AS[0] + state["err_t"] * E[0], AS[1] + state["err_t"] * E[1])
        la.arrow(ax, AS, cur, C_ERR, lw=2.4, mutation_scale=15)
        if state["err_t"] > 0.6:
            ax.text(1.10, 1.12, "e", color=C_ERR, fontsize=11,
                    fontweight="bold", ha="right", va="bottom", zorder=9)

    if state["t_marker"]:
        ax.scatter([T_PT[0]], [T_PT[1]], marker="D", s=70, color=C_T,
                   edgecolors="white", linewidths=0.8, zorder=10)
        ax.text(T_PT[0] + 0.22, T_PT[1] - 0.02, "t", color=C_T, fontsize=12,
                fontweight="bold", va="center", zorder=10)

    if state["wrong_marker"]:
        ax.plot([WRONG[0], T_PT[0]], [WRONG[1], T_PT[1]], ls="--", lw=1.4,
                color=C_WRONG, alpha=0.6, zorder=2)
        ax.scatter([WRONG[0]], [WRONG[1]], marker="X", s=130, color=C_WRONG,
                   zorder=9)
        ax.text(WRONG[0] + 0.3, WRONG[1] + 0.05,
                f"rounding guess ({WRONG[0]}, {WRONG[1]})",
                color=C_WRONG, fontsize=10, va="center", zorder=9)
        ax.text(2.35, 1.5, f"d = {D_WRONG:.2f}", color=C_WRONG,
                fontsize=9.5, zorder=9)

    title, sub = state["cap"]
    la.caption(ax, title, sub)


# -------------------------------------------------------------------- main
def main():
    parser = argparse.ArgumentParser(
        description="Animate t = A·s + e on the lattice (LWE picture).")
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
    fig.subplots_adjust(left=0.02, right=0.98, top=0.98, bottom=0.02)

    anim = FuncAnimation(fig, lambda i: draw_state(ax, TIMELINE[i]),
                         frames=TOTAL, interval=1000 / FPS, repeat=False)

    if args.show:
        plt.show()
        return

    if args.out is not None:
        out = args.out
    elif args.gif:
        out = HERE / "lwe_anim.gif"
    else:
        out = HERE / "lwe_anim.mp4"

    if args.gif:
        anim.save(str(out), writer=PillowWriter(fps=FPS))
    else:
        anim.save(str(out), writer=FFMpegWriter(fps=FPS))
    print(f"wrote {out}  ({TOTAL} frames, {TOTAL / FPS:.1f} s at {FPS} fps)")


if __name__ == "__main__":
    main()
