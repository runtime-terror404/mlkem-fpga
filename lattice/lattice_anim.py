"""
lattice_anim.py -- two different bases, one identical lattice.

Three scenes:

  1. Good basis   u = (1, 0), v = (0, 1)
     For each point, a moving arrow walks a·u tip-to-tail, then continues
     with b·v; the lattice dot appears where the walk lands.

  2. Bad basis    w1 = (5, 4), w2 = (1, 1)
     det = 5·1 - 4·1 = 1  ->  unimodular  ->  the SAME lattice Z²,
     but the vectors are nearly parallel (~6.3°) and the same dots
     need huge coefficients (the walk shoots off-screen).

  3. Comparison   P = (4, 1)
     good basis coords (4, 1)    P =  4·u + 1·v
     bad  basis coords (3, -11)  P =  3·w1 - 11·w2

Run with the project venv:
    .venv/bin/python python/lattice/lattice_anim.py            # -> mp4
    .venv/bin/python python/lattice/lattice_anim.py --gif      # -> gif
    .venv/bin/python python/lattice/lattice_anim.py --show     # live window
"""

import argparse
import math
from pathlib import Path

import numpy as np
from matplotlib.patches import Arc

HERE = Path(__file__).parent

# ---------------------------------------------------------------- constants
LIM = 7.0                     # half-width of the view, in lattice units
MAX_N = 4                     # visible lattice points: -4..4 -> 9x9 = 81 dots
SEG_FRAMES = 5                # frames per growing-arrow segment (higher = slower)

GOOD = ((1, 0), (0, 1))
BAD = ((5, 4), (1, 1))        # det = 5*1 - 4*1 = 1 -> same lattice as GOOD
P = (4, 1)                    # the point used for the coordinate comparison

FPS = 30

# colours
C_LATTICE = "#1f77b4"         # good-basis dots
C_U = "#1f77b4"               # u arrow
C_V = "#ff7f0e"               # v arrow
C_W1 = "#7c3aed"              # w1 arrow
C_W2 = "#0d9488"              # w2 arrow
C_FAINT = "#bfc5cd"           # grey background lattice
C_REVEAL = "#d97706"          # bad-basis dots being revealed
C_STAR = "#dc2626"            # highlighted point P
C_TEXT = "#111827"
C_SUBTEXT = "#374151"


def coords_in(pt, basis):
    """Integer (a, b) with pt = a*basis[0] + b*basis[1] (basis is unimodular)."""
    B = np.column_stack(basis).astype(float)      # columns = basis vectors
    a, b = np.linalg.solve(B, np.array(pt, float))
    return int(round(a)), int(round(b))


def angle_between(v1, v2):
    dot = v1[0] * v2[0] + v1[1] * v2[1]
    n1, n2 = math.hypot(*v1), math.hypot(*v2)
    return math.degrees(math.acos(max(-1.0, min(1.0, dot / (n1 * n2)))))


def fmt_int(k):
    return str(k).replace("-", "−")


def fmt_combo(a, b, n1, n2):
    out = f"{fmt_int(a)}·{n1}"
    out += f" + {b}·{n2}" if b >= 0 else f" − {abs(b)}·{n2}"
    return out


# ------------------------------------------------------------------ lattice
POINTS = [(x, y) for x in range(-MAX_N, MAX_N + 1)
                for y in range(-MAX_N, MAX_N + 1)]

COORDS_BAD = {p: coords_in(p, BAD) for p in POINTS}
ORDER_GOOD = sorted(POINTS, key=lambda p: (max(abs(p[0]), abs(p[1])),
                                           math.atan2(p[1], p[0])))
ORDER_BAD = sorted(POINTS, key=lambda p: (max(abs(COORDS_BAD[p][0]),
                                              abs(COORDS_BAD[p][1])),
                                          math.atan2(p[1], p[0])))

ANGLE = angle_between(BAD[0], BAD[1])                            # ~6.34°
DET = BAD[0][0] * BAD[1][1] - BAD[0][1] * BAD[1][0]              # 1
MAX_BAD_COEFF = max(max(abs(a), abs(b)) for a, b in COORDS_BAD.values())

# static scene durations (walk frames are generated per point below)
T_INTRO = 30
T_HOLD1 = 15
T_HOLD2 = 15
T_S3 = 75

# arrow drawing specs: (vector, colour, label, label pos, ha, va)
GOOD_ARROWS = [
    ((1, 0), C_U, "u = (1, 0)", (1.0, -0.35), "center", "top"),
    ((0, 1), C_V, "v = (0, 1)", (-0.25, 1.0), "right", "center"),
]
BAD_ARROWS = [
    ((5, 4), C_W1, "w₁ = (5, 4)", (5.0, 4.55), "center", "bottom"),
    ((1, 1), C_W2, "w₂ = (1, 1)", (1.35, 0.72), "left", "top"),
]


# ---------------------------------------------------------------- timeline
def build_timeline():
    """Frame states for all scenes.

    For each point we build a tip-to-tail walk:
        origin --(a·basis[0])--> midway --(b·basis[1])--> point
    Each segment is animated over SEG_FRAMES frames; the dot is added
    to `placed` only after the walk arrives.
    """
    frames = [{"phase": "intro"} for _ in range(T_INTRO)]

    for phase, order, basis, colors in (
        ("good", ORDER_GOOD, GOOD, (C_U, C_V)),
        ("bad", ORDER_BAD, BAD, (C_W1, C_W2)),
    ):
        placed = 0
        for pt in order:
            a, b = coords_in(pt, basis)
            end_a = (a * basis[0][0], a * basis[0][1])       # tip of a·basis[0]
            segs = []
            if a != 0:
                segs.append(((0, 0), end_a, colors[0]))
            if b != 0:
                segs.append((end_a, pt, colors[1]))

            if not segs:                                      # origin
                placed += 1
                frames.append({"phase": phase, "placed": placed,
                               "walk": None, "pt": pt})
                continue

            trail = None
            for s, e, color in segs:
                for f in range(1, SEG_FRAMES + 1):
                    frames.append({
                        "phase": phase, "placed": placed,
                        "walk": {"pt": pt, "a": a, "b": b,
                                 "start": s, "end": e, "color": color,
                                 "t": f / SEG_FRAMES, "trail": trail},
                    })
                trail = (s, e, color)
            placed += 1

        frames += [{"phase": "hold1" if phase == "good" else "hold2"}
                   for _ in range(T_HOLD1 if phase == "good" else T_HOLD2)]

    frames += [{"phase": "cmp"} for _ in range(T_S3)]
    return frames


TIMELINE = build_timeline()
TOTAL = len(TIMELINE)


# ------------------------------------------------------------------ drawing
def setup_axes(ax):
    ax.clear()
    ax.set_xlim(-LIM, LIM)
    ax.set_ylim(-LIM, LIM)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.plot([-LIM, LIM], [0, 0], color="#e5e7eb", lw=1.0, zorder=0)
    ax.plot([0, 0], [-LIM, LIM], color="#e5e7eb", lw=1.0, zorder=0)


def arrow(ax, p0, p1, color, lw=2.6, alpha=1.0, mutation_scale=18):
    ax.annotate("", xy=p1, xytext=p0,
                arrowprops=dict(arrowstyle="-|>", color=color, lw=lw,
                                alpha=alpha, mutation_scale=mutation_scale,
                                shrinkA=0, shrinkB=0),
                annotation_clip=False, zorder=6)


def draw_dots(ax, pts, color, size=24, z=3):
    if not pts:
        return
    xs, ys = zip(*pts)
    ax.scatter(xs, ys, s=size, color=color, linewidths=0, zorder=z)


def highlight_dot(ax, pt, color):
    ax.scatter([pt[0]], [pt[1]], s=120, color=color, edgecolors="black",
               linewidths=1.1, zorder=7)


def draw_arrows(ax, specs):
    for vec, color, label, lpos, ha, va in specs:
        arrow(ax, (0, 0), vec, color)
        ax.text(lpos[0], lpos[1], label, color=color, fontsize=11,
                fontweight="bold", ha=ha, va=va, zorder=7)


def draw_walk(ax, walk):
    """Growing arrow for the active segment; faded trail for finished ones."""
    if walk["trail"] is not None:
        s0, s1, sc = walk["trail"]
        arrow(ax, s0, s1, sc, lw=2.0, alpha=0.4, mutation_scale=14)
    s, e, t = walk["start"], walk["end"], walk["t"]
    cur = (s[0] + t * (e[0] - s[0]), s[1] + t * (e[1] - s[1]))
    arrow(ax, s, cur, walk["color"], lw=3.0, mutation_scale=20)
    # if the arrowhead is off-screen, mark its direction on the view edge
    m = max(abs(cur[0]), abs(cur[1]))
    if m > LIM:
        f = (LIM - 0.15) / m
        ax.scatter([cur[0] * f], [cur[1] * f], s=40, color=walk["color"],
                   alpha=0.85, zorder=8)


def caption(ax, title, sub=None):
    ax.text(0.02, 0.98, title, transform=ax.transAxes, ha="left", va="top",
            fontsize=12.5, fontweight="bold", color=C_TEXT)
    if sub:
        ax.text(0.02, 0.935, sub, transform=ax.transAxes, ha="left", va="top",
                fontsize=10.5, color=C_SUBTEXT)


# ------------------------------------------------------------------ frames
def draw_frame(ax, i):
    state = TIMELINE[i]
    phase = state["phase"]
    setup_axes(ax)

    # ---- intro: good basis arrows only -----------------------------------
    if phase == "intro":
        draw_arrows(ax, GOOD_ARROWS)
        caption(ax, "Good basis:  u = (1, 0),  v = (0, 1)",
                "Start with two vectors — watch a·u + b·v walk tip-to-tail "
                "to place each dot")
        return

    # ---- scene 1: good basis, tip-to-tail walk per point -----------------
    if phase == "good":
        placed = state["placed"]
        draw_arrows(ax, GOOD_ARROWS)
        draw_dots(ax, ORDER_GOOD[:placed], C_LATTICE)
        highlight_dot(ax, ORDER_GOOD[placed - 1], C_LATTICE)
        walk = state["walk"]
        if walk is not None:
            draw_walk(ax, walk)
            caption(ax, "Good basis:  u = (1, 0),  v = (0, 1)",
                    f"walk {fmt_combo(walk['a'], walk['b'], 'u', 'v')}"
                    f"  →  lands on ({fmt_int(walk['pt'][0])}, "
                    f"{fmt_int(walk['pt'][1])})")
        else:
            caption(ax, "Good basis:  u = (1, 0),  v = (0, 1)",
                    "a·u + b·v — each combination lands on a lattice point")
        return

    # ---- hold: full good lattice -----------------------------------------
    if phase == "hold1":
        draw_arrows(ax, GOOD_ARROWS)
        draw_dots(ax, ORDER_GOOD, C_LATTICE)
        caption(ax, "Good basis generates the full square lattice Z²",
                f"{len(POINTS)} dots: every integer point (x, y) with "
                f"|x|, |y| ≤ {MAX_N}")
        return

    # ---- scene 2: bad basis, same walks with huge coefficients -----------
    if phase == "bad":
        placed = state["placed"]
        draw_arrows(ax, BAD_ARROWS)
        draw_dots(ax, POINTS, C_FAINT, size=16)       # same dots, faint
        draw_dots(ax, ORDER_BAD[:placed], C_REVEAL)
        highlight_dot(ax, ORDER_BAD[placed - 1], C_REVEAL)
        walk = state["walk"]
        if walk is not None:
            draw_walk(ax, walk)
            caption(ax, "Bad basis:  w₁ = (5, 4),  w₂ = (1, 1)   "
                        "— det = 1, SAME lattice",
                    f"walk {fmt_combo(walk['a'], walk['b'], 'w₁', 'w₂')}"
                    f"  →  lands on ({fmt_int(walk['pt'][0])}, "
                    f"{fmt_int(walk['pt'][1])})")
        else:
            caption(ax, "Bad basis:  w₁ = (5, 4),  w₂ = (1, 1)   "
                        "— det = 1, SAME lattice",
                    "same dots — but the walk needs growing coefficients")
        return

    # ---- hold: full bad-basis lattice ------------------------------------
    if phase == "hold2":
        draw_arrows(ax, BAD_ARROWS)
        draw_dots(ax, POINTS, C_REVEAL, size=18)
        caption(ax, "Same lattice points — generated by combinations of w₁, w₂",
                f"coefficients had to grow up to |b| = {MAX_BAD_COEFF}  "
                f"(the bad pair is only {ANGLE:.1f}° apart)")
        return

    # ---- scene 3: same point, different coordinates ----------------------
    draw_arrows(ax, BAD_ARROWS)
    draw_dots(ax, POINTS, C_FAINT, size=16)

    px, py = P
    ga, gb = coords_in(P, GOOD)
    ba, bb = coords_in(P, BAD)

    ax.scatter([px], [py], marker="*", s=260, color=C_STAR, edgecolors="white",
               linewidths=1.0, zorder=8)
    ax.text(px + 0.35, py - 0.55, f"P = ({px}, {py})", color=C_STAR,
            fontsize=12, fontweight="bold", zorder=8)

    # angle arc between the bad basis vectors
    ax.add_patch(Arc((0, 0), 3.8, 3.8, angle=0,
                     theta1=math.degrees(math.atan2(*BAD[0][::-1])),
                     theta2=math.degrees(math.atan2(*BAD[1][::-1])),
                     color="#6b7280", lw=1.4, zorder=4))
    ax.text(2.15 * math.cos(math.radians(46.0)),
            2.15 * math.sin(math.radians(46.0)),
            f"{ANGLE:.1f}°", color="#6b7280", fontsize=9.5, ha="left",
            bbox=dict(facecolor="white", edgecolor="none", alpha=0.85, pad=1.0),
            zorder=9)

    lines = [
        ("Same lattice, same point — different coordinates",
         12.5, "bold", C_TEXT),
        (f"det(w₁, w₂) = 5·1 − 4·1 = {fmt_int(DET)}  ⇒  unimodular  ⇒  "
         "same lattice Z²", 10.5, "normal", C_SUBTEXT),
        (f"angle between w₁ and w₂ ≈ {ANGLE:.1f}°  "
         "(nearly parallel — hard to use)", 10.5, "normal", C_SUBTEXT),
        ("", 6, "normal", C_SUBTEXT),
        (f"P = ({px}, {py})", 11, "bold", C_TEXT),
        (f"   good basis:   P = {fmt_combo(ga, gb, 'u', 'v')}"
         f"      coords ({fmt_int(ga)}, {fmt_int(gb)})", 10.5, "normal", C_SUBTEXT),
        (f"   bad  basis:   P = {fmt_combo(ba, bb, 'w₁', 'w₂')}"
         f"      coords ({fmt_int(ba)}, {fmt_int(bb)})", 10.5, "normal", C_SUBTEXT),
    ]
    y = 0.98
    for text, size, weight, color in lines:
        if text:
            ax.text(0.02, y, text, transform=ax.transAxes, ha="left", va="top",
                    fontsize=size, fontweight=weight, color=color)
            y -= 0.045
        else:
            y -= 0.02


# -------------------------------------------------------------------- main
def main():
    parser = argparse.ArgumentParser(
        description="Animate two bases generating the same lattice.")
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

    anim = FuncAnimation(fig, lambda i: draw_frame(ax, i), frames=TOTAL,
                         interval=1000 / FPS, repeat=False)

    if args.show:
        plt.show()
        return

    if args.out is not None:
        out = args.out
    elif args.gif:
        out = HERE / "lattice_anim.gif"
    else:
        out = HERE / "lattice_anim.mp4"

    if args.gif:
        anim.save(str(out), writer=PillowWriter(fps=FPS))
    else:
        anim.save(str(out), writer=FFMpegWriter(fps=FPS))
    print(f"wrote {out}  ({TOTAL} frames, {TOTAL / FPS:.1f} s at {FPS} fps)")


if __name__ == "__main__":
    main()
