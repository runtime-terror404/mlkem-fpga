# lattice/

Four matplotlib animations built on the toy lattice Z². They show how the
choice of basis and the dimension affect LWE decoding.

## Same lattice, different bases

![Two bases of the same lattice](assets/lattice-basis.svg)

Both bases generate Z². With the good basis u = (1, 0), v = (0, 1), the point
P = (4, 1) has coordinates 4u + 1v. With the bad basis w1 = (5, 4),
w2 = (1, 1), the same point is 3w1 - 11w2: the vectors are long and almost
parallel, so finding the nearest lattice point needs a search instead of a
rounding step.

## Search space in 2D and 3D

![Search space in 2D and 3D](assets/lattice-search.svg)

The full grid is the search window of the animations: coefficients from -5 to
5 give 11 choices per dimension, so 11^2 = 121 candidates in 2D and
11^3 = 1,331 in 3D. Around the noisy point t = A·s + e, the dotted cell marks
the nearest lattice corners (4 in 2D, 8 in 3D); the ring is the nearest one.
With a good basis and small error, only those corners need checking.

## Brute force vs dimension

![Search space vs dimension](assets/lattice-growth.svg)

The candidate count is 11^d. At 10^9 checks per second it passes the
age-of-the-Universe line (about 4.4e26 checks) at d = 26. The chart uses a
logarithmic y-axis, which turns the exponential into a straight line:
log10(11^d) = 1.04 d.

## Animations

| script | rendered file | shows |
|---|---|---|
| `lattice_anim.py` | `lattice_anim.mp4` | tip-to-tail walks in both bases and the coordinates of P |
| `lwe_anim.py` | `lwe_anim.mp4` | the LWE point t = A·s + e: rounding works with the good basis and fails with the bad one |
| `search_anim.py` | `search_anim.mp4` | scanning 121 candidates in 2D, 1,331 in 3D, then the 11^d chart |
| `dim_anim.py` | `dim_anim.mp4` | the 2D and 3D point sets and the growth chart up to d = 30 |

## Run

The scripts need matplotlib. From the repository root, using the project
venv:

```bash
.venv/bin/python lattice/lattice_anim.py     # -> lattice/lattice_anim.mp4
.venv/bin/python lattice/lwe_anim.py         # -> lattice/lwe_anim.mp4
.venv/bin/python lattice/search_anim.py      # -> lattice/search_anim.mp4
.venv/bin/python lattice/dim_anim.py         # -> lattice/dim_anim.mp4
```

Each script also accepts `--gif` (writes a GIF instead) and `--show` (opens a
live window). The rendered `.mp4` files are included in this folder.
`search_anim.py` imports the other three scripts for constants and drawing
helpers.
