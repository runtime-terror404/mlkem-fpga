"""
main_2.py -- the same toy LWE scheme, but with per-bit randomness (R).

Kept separate so main.py (the hand-calculated scheme with a single random
vector y) stays exactly as it is. Compare them side by side.

main.py -- ONE shared mask for the whole message:
    u   = A^T @ y + e1
    v_i = c + e2_i + DELTA*m_i        with one c = t @ y for every bit
    -> v only ever contains two symbols; the message pattern is readable.

main_2.py -- one ciphertext column per bit (the R matrix):
    R = [r_0 ... r_(L-1)]   k x L, a fresh random column per bit
    U = A^T @ R + E1        k x L        bit j uses u_j = U[:, j]
    c = t @ R               L            bit j has its OWN mask c_j
    v = c + DELTA*m         L
    -> masks are independent per bit; no two-symbol structure to exploit.

Ciphertext format: one block per bit = k u_j characters + 1 v_j character
(base-17 ASCII: 0-9, A-G for 10-16), blocks joined by '-'.
Written to ciphertext_2.txt.

Keys are SHARED with main.py -- run keygen there first:
    python3 main.py keygen            (or keygen 5)
    python3 main.py   encrypt "hello world!"     -> ciphertext.txt
    python3 main_2.py encrypt "hello world!"     -> ciphertext_2.txt
    python3 main.py   decrypt
    python3 main_2.py decrypt
"""

import json
import random
import sys
from pathlib import Path

import numpy as np

from lwe_utils import Q, DELTA, ALPHABET, bits_of, bits_to_int

HERE = Path(__file__).parent
PUBLIC_FILE = HERE / "alice_public.json"
PRIVATE_FILE = HERE / "alice_private.json"
CIPHER2_FILE = HERE / "ciphertext_2.txt"


def small_noise(k):
    """Toy noise: exactly one +/-1, rest 0 (same rule as main.py).

    Per-bit noise stays within +/-2 of 0, below the DELTA/2 = 4 boundary.
    """
    v = [0] * k
    v[random.randrange(k)] = random.choice([-1, 1])
    return v


def circ_dist(a, b):
    d = abs(a - b) % Q
    return min(d, Q - d)


def decode_bit(w):
    d0 = circ_dist(w, 0)
    d1 = circ_dist(w, DELTA)
    return (0 if d0 <= d1 else 1), d0, d1


def encode_blocks(blocks):
    """blocks[j] = (u_j, v_j) -> ASCII: k u-chars + 1 v-char per bit."""
    return "-".join(
        "".join(ALPHABET[int(x)] for x in u) + ALPHABET[int(v)]
        for (u, v) in blocks)


def decode_blocks(s, k):
    """Inverse of encode_blocks."""
    blocks = []
    for block in s.split("-"):
        u = [ALPHABET.index(ch) for ch in block[:k]]
        v = ALPHABET.index(block[k])
        blocks.append((u, v))
    return blocks


def do_encrypt(text):
    if not PUBLIC_FILE.exists():
        print("no public key yet -- run 'python3 main.py keygen [k]' first")
        return
    pub = json.loads(PUBLIC_FILE.read_text())
    A = np.array(pub["A"])
    t = np.array(pub["t"])
    k = len(t)

    print("=" * 62)
    print(f"STEP 2 -- Bob encrypts with PER-BIT randomness: {text!r}")
    print("=" * 62)

    bits = []
    for ch in text:
        code = ord(ch)
        ch_bits = bits_of(code)
        print(f"  {ch!r} -> ASCII {code} -> {''.join(str(b) for b in ch_bits)}")
        bits.extend(ch_bits)
    L = len(bits)
    m = np.array(bits)
    print(f"  {len(text)} character(s) -> {L} bits")
    print()
    print("  Every bit gets its own ciphertext column, with its own mask")
    print("  c_j = t @ r_j. No mask is shared between bits.")
    print()

    R = np.array([small_noise(k) for _ in range(L)]).T    # k x L
    E1 = np.array([small_noise(k) for _ in range(L)]).T   # k x L
    U = (A.T @ R + E1) % Q                                # k x L
    c = (t @ R) % Q                                       # L
    v = ((c + DELTA * m) % Q).tolist()                    # L

    print("  Bit 0 in full detail (column 0 of every matrix):")
    print(f"    r_0  = {R[:, 0].tolist()}")
    print(f"    e1_0 = {E1[:, 0].tolist()}")
    print(f"    u_0  = A^T @ r_0 + e1_0 = {U[:, 0].tolist()}   (mod {Q})")
    print(f"    c_0  = t @ r_0 = {int(c[0])}   (mod {Q})")
    print(f"    v_0  = c_0 + {DELTA}*m_0 = {v[0]}   (mod {Q})")
    print(f"  Bits 1..{L - 1}: same recipe, each with fresh r_j, e1_j.")
    print()

    blocks = [(U[:, j].tolist(), v[j]) for j in range(L)]
    ct = encode_blocks(blocks)
    CIPHER2_FILE.write_text(ct + "\n")
    shown = ct if len(ct) <= 240 else ct[:240] + f"...  ({len(ct)} chars total)"
    print(f"  ciphertext_2 = {shown}")
    print(f"  wrote {CIPHER2_FILE.name}"
          f"   ({L} blocks x ({k} u-chars + 1 v-char))")
    print()


def do_decrypt():
    if not PRIVATE_FILE.exists() or not CIPHER2_FILE.exists():
        print("missing alice_private.json or ciphertext_2.txt -- "
              "run keygen and 'main_2.py encrypt' first")
        return
    priv = json.loads(PRIVATE_FILE.read_text())
    s = np.array(priv["s"])
    k = len(s)
    blocks = decode_blocks(CIPHER2_FILE.read_text().strip(), k)

    print("=" * 62)
    print(f"STEP 3 -- Alice decrypts per bit:  w_j = v_j - s @ u_j  (mod {Q})")
    print("=" * 62)
    print(f"  private key s = {s.tolist()}")
    print()

    w = []
    bits = []
    for j, (u, vj) in enumerate(blocks):
        su = int(s @ np.array(u)) % Q
        wj = (vj - su) % Q
        bit, d0, d1 = decode_bit(wj)
        w.append(wj)
        bits.append(bit)
        if j == 0:
            print("  Bit 0 in full detail:")
            print(f"    s @ u_0 = {su}   (mod {Q})")
            print(f"    w_0 = v_0 - s @ u_0 = {vj} - {su} = {wj}   (mod {Q})")
            print(f"    d(w,0) = {d0}, d(w,{DELTA}) = {d1}  ->  bit {bit}")
            print(f"  Bits 1..{len(blocks) - 1}: same recipe.")
            print()

    print(f"  all w = {w}")
    print(f"  recovered bits = {bits}")
    if len(bits) % 8 == 0:
        codes = [bits_to_int(bits[i:i + 8]) for i in range(0, len(bits), 8)]
        text = "".join(chr(code) for code in codes)
        print(f"  as ASCII codes = {codes}")
        print(f"  as plaintext   = {text!r}")
    else:
        print(f"  as integer     = {bits_to_int(bits)}")
    print()


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("encrypt", "decrypt"):
        print("usage:")
        print("  python3 main.py keygen [k]            # keys are shared")
        print('  python3 main_2.py encrypt "hello world!"')
        print("  python3 main_2.py decrypt")
        return
    if sys.argv[1] == "encrypt":
        text = sys.argv[2] if len(sys.argv) > 2 else input("Message: ")
        if text == "":
            text = "hello world!"
        do_encrypt(text)
    else:
        do_decrypt()


if __name__ == "__main__":
    main()
