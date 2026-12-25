"""
alice_decrypt.py -- Alice decrypts with her private key and decodes the text.

Math (the chat's decryption section):

    w = v - s @ u   (mod Q)

The large matrix terms cancel and only small noise is left:

    w = DELTA*m + e^T @ y + e2 - s^T @ e1   (mod Q)

Decoding: each w is compared with 0 and DELTA on the mod-Q circle,
so distances wrap around (16 is one step from 0). Nearest one wins.
Then bits -> ASCII codes -> text.
"""

import numpy as np

from lwe_utils import Q, DELTA, bits_to_int


def decrypt(u, v, s):
    """Recover the plain text from ciphertext (u, v) using private key s."""
    u = np.array(u)
    v = np.array(v)
    s = np.array(s)

    print("=" * 62)
    print(f"STEP 3 -- Alice decrypts:  w = v - s^T*u  (mod {Q})")
    print("=" * 62)
    print(f"  private key s = {s.tolist()}")
    print()

    su_raw = int(s @ u)
    su = su_raw % Q
    w = (v - su) % Q
    print(f"  s @ u = {su_raw}  mod {Q} = {su}       (one scalar for all of v)")
    print(f"  w = v - {su}  (mod {Q}) = {w.tolist()}")
    print()

    # circular distance of every w to the two encodings, 0 and DELTA
    d0 = np.minimum(w, Q - w)
    a = np.abs(w - DELTA)
    d1 = np.minimum(a, Q - a)

    ties = int(np.sum(d0 == d1))
    if ties:
        print(f"  !! {ties} tie(s) at w == 4 -- choosing bit 0 there")
        print("     (real ML-KEM avoids this via compression/rounding)")

    bits = (d1 < d0).astype(int).tolist()     # 1 only if DELTA is strictly closer
    print(f"  recovered bits = {bits}")

    # ---- bits -> ASCII codes -> text -------------------------------------
    if len(bits) % 8 == 0:
        codes = [bits_to_int(bits[i:i + 8]) for i in range(0, len(bits), 8)]
        text = "".join(chr(c) for c in codes)
        print(f"  as ASCII codes = {codes}")
        print(f"  as plaintext   = {text!r}")
    else:
        print(f"  as integer     = {bits_to_int(bits)}")
    print()
    return bits
