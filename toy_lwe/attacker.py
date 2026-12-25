"""
attacker.py -- attacks on the toy LWE ciphertexts. NO private key used.

    python3 attacker.py clever      [1|2]
    python3 attacker.py bruteforce  [1|2]

    scheme 1 (default) attacks main.py's ciphertext.txt    (one shared y)
    scheme 2           attacks main_2.py's ciphertext_2.txt (per-bit R)

Scheme 1:
    clever      -- v holds only {c, c+DELTA}; the pair identifies c, so
                   every coefficient maps straight back to a bit.
    bruteforce  -- search y in Z_Q^k from u = A^T*y + e1 (Q^k space),
                   then decode v with c = t^T*y.

Scheme 2 (per-bit randomness):
    clever      -- there is no shared c to key on: v has many symbols.
                   This mode runs the pair search anyway and reports why
                   it fails.
    bruteforce  -- a per-block search leaves each bit ambiguous (several
                   r' fit u_j and they disagree on the bit). What IS
                   shared across all blocks is Alice's key, so: search s
                   in Z_Q^k from t = A*s + e, then verify each candidate
                   by decrypting the whole message (only the true key
                   explains every bit as small noise).

All modes print elapsed time.
"""

import json
import sys
import time
from pathlib import Path

from lwe_utils import Q, DELTA, ALPHABET, bits_to_int, text_to_ciphertext

HERE = Path(__file__).parent
PUBLIC_FILE = HERE / "alice_public.json"
CIPHER_FILE = HERE / "ciphertext.txt"
CIPHER2_FILE = HERE / "ciphertext_2.txt"

NOISE_BOUND = 1   # key-gen/encryption noise entries are in {-1, 0, 1}
BIT_BOUND = 2     # combined per-bit decryption noise |e.r - s.e1| <= 2


def circ_dist(a, b):
    d = abs(a - b) % Q
    return min(d, Q - d)


# ---------------------------------------------------------------- scheme 1

def decode_v(v, c):
    """Mask c known: nearest of {c, c+DELTA} -> bit, then bits -> text."""
    bits = []
    for x in v:
        d0 = circ_dist(x, c)
        d1 = circ_dist(x, (c + DELTA) % Q)
        bits.append(0 if d0 <= d1 else 1)
    return "".join(chr(bits_to_int(bits[i:i + 8]))
                   for i in range(0, len(bits), 8))


def solve_c(v):
    """v holds {c, c+DELTA}: recover c. Returns None if v has extra symbols."""
    symbols = set(v)
    if len(symbols) == 1:
        return next(iter(symbols))       # all bits equal: c = the symbol
    for c in range(Q):
        if {c, (c + DELTA) % Q} == symbols:
            return c
    return None


def clever():
    t0 = time.perf_counter()
    _u, v = text_to_ciphertext(CIPHER_FILE.read_text().strip())

    c = solve_c(v)
    if c is None:
        print("  v has more than two symbols (nonzero e2?) -- aborting")
        return
    text = decode_v(v, c)

    dt = time.perf_counter() - t0
    print("CLEVER ATTACK -- scheme 1 (ciphertext only, u ignored, no key)")
    print(f"  symbols in v   = {sorted(set(v))}   (c and c+{DELTA})")
    print(f"  solved mask    = c = {c}")
    print(f"  recovered text = {text!r}")
    print(f"  time           = {dt * 1000:.4f} ms")
    print()


def search_y(A, u):
    """Exhaustive search over all y in Z_Q^k with (u - A^T*y) small.

    Maintains acc = A^T*y incrementally (an odometer): bumping y[j] by 1
    adds row j of A, which is column j of A^T.
    """
    k = len(u)
    y = [0] * k
    acc = [0] * k
    candidates = []
    checked = 0

    while True:
        checked += 1
        ok = True
        for i in range(k):
            d = (u[i] - acc[i]) % Q
            if d > NOISE_BOUND and d < Q - NOISE_BOUND:
                ok = False
                break
        if ok:
            candidates.append(tuple(y))

        j = 0
        while j < k:
            y[j] += 1
            row = A[j]
            for i in range(k):
                acc[i] = (acc[i] + row[i]) % Q
            if y[j] < Q:
                break
            y[j] = 0
            for i in range(k):
                acc[i] = (acc[i] - Q * row[i]) % Q
            j += 1
        if j == k:
            return candidates, checked


def bruteforce():
    u, v = text_to_ciphertext(CIPHER_FILE.read_text().strip())
    pub = json.loads(PUBLIC_FILE.read_text())
    A, t = pub["A"], pub["t"]
    k = len(t)

    print("BRUTE-FORCE ATTACK -- scheme 1 (search y from u)")
    print(f"  k = {k}, search space = {Q}^{k} = {Q ** k} candidates, "
          f"accepting |error| <= {NOISE_BOUND}")

    t0 = time.perf_counter()
    candidates, checked = search_y(A, u)
    dt = time.perf_counter() - t0

    print(f"  searched {checked} candidates in {dt:.4f} s")
    print(f"  candidates matching the error bound: {len(candidates)}")

    recovered = None
    for y in candidates:
        c = sum(ti * yi for ti, yi in zip(t, y)) % Q
        text = decode_v(v, c)
        if all(32 <= ord(ch) < 127 for ch in text):
            recovered = text
            break
    print(f"  recovered text = {recovered!r}")
    print()


# ---------------------------------------------------------------- scheme 2

def clever2():
    """Attempt the two-symbol pair trick on ciphertext_2 and show why it dies."""
    t0 = time.perf_counter()
    ct = CIPHER2_FILE.read_text().strip()
    raw_blocks = ct.split("-")
    k = len(raw_blocks[0]) - 1             # block = k u-chars + 1 v-char
    v = [ALPHABET.index(b[k]) for b in raw_blocks]

    symbols = sorted(set(v))
    solved = None
    for c in range(Q):
        if all(x in (c, (c + DELTA) % Q) for x in v):
            solved = c
            break
    dt = time.perf_counter() - t0

    print("CLEVER ATTACK -- scheme 2 (attempt the two-symbol pair trick)")
    print(f"  parsed {len(raw_blocks)} blocks (k = {k} from block length)")
    print(f"  v symbols observed = {symbols}")
    print(f"  distinct symbols   = {len(symbols)}   "
          f"(scheme 1 had exactly 2)")
    if solved is None:
        print("  no c fits {c, c+DELTA} for every block -> pair attack FAILS")
        print("  (each bit has its own mask c_j = t @ r_j)")
    else:
        print(f"  unexpectedly found a shared c = {solved}")
    print(f"  time = {dt * 1000:.4f} ms")
    print()


def search_s(A, t):
    """Exhaustive search over s in Z_Q^k with |t - A@s| small.

    A@s = sum_j s_j * column_j(A), so the odometer bumps acc by a column.
    """
    k = len(t)
    cols = [[A[i][j] for i in range(k)] for j in range(k)]
    s = [0] * k
    acc = [0] * k
    candidates = []
    checked = 0

    while True:
        checked += 1
        ok = True
        for i in range(k):
            d = (t[i] - acc[i]) % Q
            if d > NOISE_BOUND and d < Q - NOISE_BOUND:
                ok = False
                break
        if ok:
            candidates.append(tuple(s))

        j = 0
        while j < k:
            s[j] += 1
            col = cols[j]
            for i in range(k):
                acc[i] = (acc[i] + col[i]) % Q
            if s[j] < Q:
                break
            s[j] = 0
            for i in range(k):
                acc[i] = (acc[i] - Q * col[i]) % Q
            j += 1
        if j == k:
            return candidates, checked


def score_key(blocks, s_cand):
    """Decode every block with a candidate key.

    Returns (score, bits): score counts bits whose w lands within
    BIT_BOUND of an encoding -- the true key explains ALL of them,
    wrong keys look uniformly random (~10/17 per bit).
    """
    bits = []
    score = 0
    for (u, vj) in blocks:
        su = sum(si * ui for si, ui in zip(s_cand, u)) % Q
        w = (vj - su) % Q
        d0 = circ_dist(w, 0)
        d1 = circ_dist(w, DELTA)
        if min(d0, d1) <= BIT_BOUND:
            score += 1
        bits.append(0 if d0 <= d1 else 1)
    return score, bits


def bruteforce2():
    if not PUBLIC_FILE.exists():
        print("missing alice_public.json -- run 'python3 main.py keygen' first")
        return
    pub = json.loads(PUBLIC_FILE.read_text())
    A, t = pub["A"], pub["t"]
    k = len(t)

    ct = CIPHER2_FILE.read_text().strip()
    blocks = []
    for block in ct.split("-"):
        u = [ALPHABET.index(ch) for ch in block[:k]]
        vj = ALPHABET.index(block[k])
        blocks.append((u, vj))
    L = len(blocks)

    print("BRUTE-FORCE ATTACK -- scheme 2 (recover the secret key)")
    print(f"  k = {k}, search space = {Q}^{k} = {Q ** k} candidates, "
          f"accepting |t - A@s| <= {NOISE_BOUND}")
    print("  (a per-block search is ambiguous per bit; what IS shared")
    print("   across all blocks is Alice's key -- so go after s)")

    t0 = time.perf_counter()
    candidates, checked = search_s(A, t)

    best = None
    for s_cand in candidates:
        score, bits = score_key(blocks, s_cand)
        text = None
        if len(bits) % 8 == 0:
            text = "".join(chr(bits_to_int(bits[i:i + 8]))
                           for i in range(0, len(bits), 8))
        printable = bool(text) and all(32 <= ord(ch) < 127 for ch in text)
        rank = (score, 1 if printable else 0)
        if best is None or rank > best[0]:
            best = (rank, s_cand, bits, text)
    dt = time.perf_counter() - t0

    print(f"  searched {checked} candidates in {dt:.4f} s")
    print(f"  secrets consistent with the public key: {len(candidates)}")
    (score, _), s_best, bits, text = best
    print(f"  best candidate explains {score}/{L} bits "
          f"(|noise| <= {BIT_BOUND}), s' = {list(s_best)}")
    print(f"  recovered bits = {bits}")
    print(f"  recovered text = {text!r}")
    print()


# -------------------------------------------------------------------- main

def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("clever", "bruteforce"):
        print("usage:")
        print("  python3 attacker.py clever      [1|2]")
        print("  python3 attacker.py bruteforce  [1|2]")
        print("  1 = main.py's ciphertext.txt (shared mask y)")
        print("  2 = main_2.py's ciphertext_2.txt (per-bit R)")
        return

    mode = sys.argv[1]
    scheme = sys.argv[2] if len(sys.argv) > 2 else "1"
    if scheme not in ("1", "2"):
        print("scheme must be 1 or 2")
        return

    if scheme == "1":
        if not CIPHER_FILE.exists():
            print("missing ciphertext.txt -- run keygen and encrypt first")
            return
        if mode == "clever":
            clever()
        else:
            if not PUBLIC_FILE.exists():
                print("missing alice_public.json -- run keygen first")
                return
            bruteforce()
    else:
        if not CIPHER2_FILE.exists():
            print("missing ciphertext_2.txt -- "
                  "run 'python3 main_2.py encrypt \"...\"' first")
            return
        if mode == "clever":
            clever2()
        else:
            bruteforce2()


if __name__ == "__main__":
    main()
