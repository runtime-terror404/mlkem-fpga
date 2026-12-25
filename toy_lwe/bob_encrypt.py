"""
bob_encrypt.py -- Bob encrypts a plain-text message using ONLY the public key.

Math (the chat's u, v equations):

    text -> ASCII -> bits   (m)
    u = A^T @ y + e1                (mod Q)  -- vector
    c = t @ y                       (mod Q)  -- one shared scalar
    v = c + e2 + DELTA * m          (mod Q)  -- one entry per message bit

    y  : Bob's fresh random vector  -- new for EVERY message
    e1 : fresh small noise for u
    e2 : fresh small noise for v    -- one entry per message bit

Bob sends (u, v). He does not send y, e1 or e2.
"""

import numpy as np

from lwe_utils import Q, DELTA, bits_of


def encrypt(A, t, text, y, e1):
    """Encrypt plain text with the public key. Returns (u, v) numpy vectors."""
    A = np.array(A)
    t = np.array(t)
    y = np.array(y)
    e1 = np.array(e1)

    print("=" * 62)
    print(f"STEP 2 -- Bob encrypts the message: {text!r}")
    print("=" * 62)

    # ---- text -> ASCII -> bits ------------------------------------------
    bits = []
    for ch in text:
        code = ord(ch)
        ch_bits = bits_of(code)              # every character -> 8 bits
        print(f"  {ch!r} -> ASCII {code} -> {''.join(str(b) for b in ch_bits)}")
        bits.extend(ch_bits)
    m = np.array(bits)
    L = len(m)
    print(f"  {len(text)} character(s) -> {L} bits")
    print()

    print("  Bob only knows the PUBLIC key (A, t).")
    print(f"  Fresh randomness for this message: y = {y.tolist()}, e1 = {e1.tolist()}")
    e2 = np.zeros(L, dtype=int)              # zeros keeps the demo clean
    print(f"  e2 = zeros({L})   (noise for v, one per message bit)")
    print()

    # ---- u = A^T @ y + e1 ------------------------------------------------
    Ay = A.T @ y
    u_raw = Ay + e1
    u = u_raw % Q
    print("  u = A^T @ y + e1")
    print(f"    A^T @ y + e1 = {Ay.tolist()} + {e1.tolist()} = {u_raw.tolist()}")
    print(f"    u            = {u.tolist()}   (mod {Q})")
    print()

    # ---- c = t @ y -------------------------------------------------------
    c_raw = int(t @ y)
    c = c_raw % Q
    print(f"  c = t @ y = {c_raw}  mod {Q} = {c}")
    print()

    # ---- v = c + e2 + DELTA * m -----------------------------------------
    v = (c + e2 + DELTA * m) % Q
    print(f"  v = c + e2 + {DELTA}*m   (mod {Q})")
    print(f"    {DELTA}*m = {(DELTA * m).tolist()}")
    print(f"    v    = {v.tolist()}")
    print()
    return u, v
