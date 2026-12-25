"""
lwe_utils.py -- scheme parameters and the text/bit/ciphertext conversions.

The matrix arithmetic itself is done with numpy in the three role files,
so each equation reads exactly like the notebook:

    t = A @ s + e
    u = A.T @ y + e1
    c = t @ y
    w = v - s @ u

Everything here is plain Python: no hidden magic.

Scheme parameters (the ones used in the study conversation):
    Q     = 17   modulus: all arithmetic happens mod 17
    DELTA = 8    message encoding: bit 0 -> 0, bit 1 -> DELTA = Q // 2
"""

Q = 17
DELTA = Q // 2   # floor(17/2) = 8


def bits_of(value, width=8):
    """Integer -> bit list, most significant bit first.
    65 -> [0, 1, 0, 0, 0, 0, 0, 1].
    """
    return [int(b) for b in f"{value:0{width}b}"]


def bits_to_int(bits):
    """Bit list -> integer. [0, 1, 0, 0, 0, 0, 0, 1] -> 65."""
    return int("".join(str(b) for b in bits), 2)


# ---- toy wire format: one ASCII character per residue ---------------------
# A ciphertext residue is 0..16, so we write it as a single character:
# 0-9 stay digits, 10-16 -> A-G.  u and v are separated by '-'.
ALPHABET = "0123456789ABCDEFG"


def ciphertext_to_text(u, v):
    """Encode (u, v) as one ASCII string. [6,9], [3,11] -> '69-3B'."""
    return ("".join(ALPHABET[int(x)] for x in u)
            + "-"
            + "".join(ALPHABET[int(x)] for x in v))


def text_to_ciphertext(s):
    """Inverse of ciphertext_to_text. '69-3B' -> ([6, 9], [3, 11])."""
    us, vs = s.split("-")
    return ([ALPHABET.index(ch) for ch in us],
            [ALPHABET.index(ch) for ch in vs])
