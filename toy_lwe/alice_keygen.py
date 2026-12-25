"""
alice_keygen.py -- Alice creates her long-term keys.

Math (the chat's "Why does ML-KEM use matrices and vectors?"):

    t = A*s + e   (mod Q)

    A : public matrix   (k x k) -- in real ML-KEM this is public randomness
    s : secret vector   (k)     -- Alice's private key
    e : small noise     (k)     -- sampled from a distribution, not chosen

Public key = (A, t),  private key = s.
"""

import numpy as np

from lwe_utils import Q


def keygen(A, s, e):
    """Compute t = A*s + e (mod Q). Returns t as a numpy vector."""
    A = np.array(A)
    s = np.array(s)
    e = np.array(e)

    print("=" * 62)
    print(f"STEP 1 -- Alice's key generation:  t = A*s + e  (mod {Q})")
    print("=" * 62)
    print(f"  A (public)  = {A.tolist()}")
    print(f"  s (private) = {s.tolist()}")
    print(f"  e (noise)   = {e.tolist()}")
    print()

    As = A @ s
    raw = As + e
    t = raw % Q
    print("  t = A @ s + e")
    print(f"    A @ s + e = {As.tolist()} + {e.tolist()} = {raw.tolist()}")
    print(f"    t         = {t.tolist()}   (mod {Q})")
    print()
    print(f"  public key  (A, t) = ({A.tolist()}, {t.tolist()})")
    print(f"  private key s      = {s.tolist()}   <-- never leaves Alice")
    print()
    return t
