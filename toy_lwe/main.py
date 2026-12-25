"""
main.py -- three modes, one per step of the scheme:

    python3 main.py keygen
        Alice generates her keys with the chat's fixed k = 2 numbers,
        so the hand calculation reproduces exactly.

    python3 main.py keygen 5
        Same, but a random instance of dimension k = 5:
        A uniform mod Q; s and e sparse +/-1 noise.

    python3 main.py encrypt "hello world!"
        Bob encrypts with ONLY the public key. In random instances y, e1
        are fresh for every message (same text -> different ciphertext).
        Writes ciphertext.txt: one ASCII character per residue (0-9, A-G).

    python3 main.py decrypt
        Alice decrypts ciphertext.txt with her private key.

Run the three steps in order.
"""

import json
import random
import sys
from pathlib import Path

from lwe_utils import Q, ciphertext_to_text, text_to_ciphertext
from alice_keygen import keygen
from bob_encrypt import encrypt
from alice_decrypt import decrypt

HERE = Path(__file__).parent
PUBLIC_FILE = HERE / "alice_public.json"
PRIVATE_FILE = HERE / "alice_private.json"
CIPHER_FILE = HERE / "ciphertext.txt"

# The chat's fixed k = 2 key material (used when keygen gets no k).
ALICE_A = [[2, 3], [4, 5]]
ALICE_S = [2, 1]
ALICE_E = [1, -1]
BOB_Y = [1, 1]
BOB_E1 = [0, 1]


def random_matrix(k):
    """k x k matrix with entries uniform in 0..Q-1 (public randomness)."""
    return [[random.randrange(Q) for _ in range(k)] for _ in range(k)]


def small_noise(k):
    """Toy noise vector: exactly one +/-1, the rest 0.

    The toy must stay decodable: w = DELTA*m + (e^T*y - s^T*e1) and the
    decision boundary is DELTA/2 = 4, so the combined noise scalar must
    stay small. One nonzero per vector keeps it within +/-2 for ANY k.
    Real ML-KEM puts noise in every coefficient because q = 3329 leaves
    a huge margin (DELTA/2 = 1664) -- that's a parameter-size lesson.
    """
    v = [0] * k
    v[random.randrange(k)] = random.choice([-1, 1])
    return v


def do_keygen(k):
    if k is None:
        A, s, e = ALICE_A, ALICE_S, ALICE_E
        chat = True
    else:
        A, s, e = random_matrix(k), small_noise(k), small_noise(k)
        chat = False
        print(f"random instance: k = {k}"
              f"   (A uniform mod {Q}; s, e sparse +/-1)")
        print()

    t = keygen(A, s, e)
    PUBLIC_FILE.write_text(json.dumps(
        {"A": A, "t": t.tolist(), "k": len(t), "chat": chat}, indent=2))
    PRIVATE_FILE.write_text(json.dumps({"s": s}, indent=2))
    print(f"  wrote {PUBLIC_FILE.name}   (public: A, t)")
    print(f"  wrote {PRIVATE_FILE.name}  (private: s)")
    print()


def do_encrypt(text):
    if not PUBLIC_FILE.exists():
        print("no public key yet -- run 'python3 main.py keygen' first")
        return
    pub = json.loads(PUBLIC_FILE.read_text())
    if pub.get("chat"):
        y, e1 = BOB_Y, BOB_E1          # fixed chat values: exact hand calc
    else:
        k = len(pub["t"])
        y, e1 = small_noise(k), small_noise(k)   # fresh for every message

    u, v = encrypt(pub["A"], pub["t"], text, y, e1)

    ciphertext = ciphertext_to_text(u, v)
    CIPHER_FILE.write_text(ciphertext + "\n")
    print(f"  ciphertext as ASCII = {ciphertext}")
    print(f"  wrote {CIPHER_FILE.name}   (base-17 text: one char per residue)")
    print()


def do_decrypt():
    if not PRIVATE_FILE.exists() or not CIPHER_FILE.exists():
        print("missing alice_private.json or ciphertext.txt -- "
              "run keygen and encrypt first")
        return
    priv = json.loads(PRIVATE_FILE.read_text())
    u, v = text_to_ciphertext(CIPHER_FILE.read_text().strip())
    decrypt(u, v, priv["s"])


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("keygen", "encrypt", "decrypt"):
        print("usage:")
        print("  python3 main.py keygen           # chat's fixed k=2 example")
        print("  python3 main.py keygen 5         # random instance, k = 5")
        print('  python3 main.py encrypt "hello world!"')
        print("  python3 main.py decrypt")
        return

    mode = sys.argv[1]
    if mode == "keygen":
        k = None
        if len(sys.argv) > 2:
            try:
                k = int(sys.argv[2])
            except ValueError:
                k = 0
            if k < 1:
                print("k must be a positive integer, e.g. keygen 5")
                return
        do_keygen(k)
    elif mode == "encrypt":
        text = sys.argv[2] if len(sys.argv) > 2 else input("Message: ")
        if text == "":
            text = "hello world!"
        do_encrypt(text)
    else:
        do_decrypt()


if __name__ == "__main__":
    main()
