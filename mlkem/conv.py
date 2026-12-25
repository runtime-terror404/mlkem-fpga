"""
conv.py -- conversions, encoding, and compression (FIPS 203 §4.2.1, pp. 20-22).

FIPS 203 §4.2.1 "Conversion and Compression Algorithms":
    "This section specifies several algorithms for converting between bit
     arrays, byte arrays, and arrays of integers modulo m.  It also specifies
     a certain operation for compressing integers modulo q, and the
     corresponding decompression operation."

"Converting between bits and bytes" (p. 21):
    "The algorithms BitsToBytes (Algorithm 3) and BytesToBits (Algorithm 4)
     convert between bit arrays and byte arrays.  The inputs to BitsToBytes
     and the outputs of BytesToBits are bit arrays, with each segment of eight
     bits representing a byte in little-endian order.  As an example, the
     8-bit string 11010001 corresponds to the byte 2^0 + 2^1 + 2^3 + 2^7 = 139."

"Compression and decompression" (p. 21):
    "Recall that q = 3329, and that the bit length of q is 12.  For d < 12,
     define
         Compress_d   : Z_q     --> Z_{2^d},   x |--> [ (2^d / q) * x ] mod 2^d   (4.7)
         Decompress_d : Z_{2^d} --> Z_q,       y |--> [ (q / 2^d) * y ]           (4.8)
     ... Division and rounding in the computation of these functions are
     performed in the set of rational numbers.  Floating-point computations
     shall not be used."
    "The Compress and Decompress algorithms satisfy two important properties.
     First, decompression followed by compression preserves the input.  That is,
     Compress_d(Decompress_d(y)) = y for all y in Z_{2^d} and all d < 12."

"Encoding and decoding" (p. 21):
    "The algorithms ByteEncode (Algorithm 5) and ByteDecode (Algorithm 6) will
     be used for conversion between integers modulo m and bytes.  The algorithm
     ByteEncode converts an array of n = 256 integers modulo m into a
     corresponding array of bytes.  ByteDecode performs the inverse operation,
     converting an array of bytes into an array of integers modulo m. ...
     The valid range of values for the parameter d is 1 <= d <= 12."

Algorithms implemented here:
    Algorithm 3  BitsToBytes(b)
    Algorithm 4  BytesToBits(B)
    Algorithm 5  ByteEncode_d(F)
    Algorithm 6  ByteDecode_d(B)
    Compress_d / Decompress_d                 -- equations (4.7) and (4.8)
"""

from .params import Q


def bits_to_bytes(b):
    """Algorithm 3 -- BitsToBytes(b)   (FIPS 203 §4.2.1, p. 20).

    "Converts a bit array (of a length that is a multiple of eight) into an
     array of bytes."

    Input:  bit array b in {0, 1}^(8*ell)
    Output: byte array B in B^ell

    Steps (Algorithm 3):
      1-4  for i = 0 .. 8*ell - 1:
               B[i // 8] += b[i] * 2^(i mod 8)
      5    return B
    """
    assert len(b) % 8 == 0, "bit array length must be a multiple of eight"
    B = [0] * (len(b) // 8)
    for i in range(len(b)):
        B[i // 8] += b[i] * (1 << (i % 8))
    return bytes(B)


def bytes_to_bits(B):
    """Algorithm 4 -- BytesToBits(B)   (FIPS 203 §4.2.1, p. 20).

    "Performs the inverse of BitsToBytes, converting a byte array into a bit
     array."

    Input:  byte array B in B^ell
    Output: bit array b in {0, 1}^(8*ell)

    Steps (Algorithm 4): for each byte, peel off its 8 bits from the LSB up
    (little-endian within the byte).
    """
    b = [0] * (8 * len(B))
    for i in range(len(B)):
        C = B[i]
        for j in range(8):
            b[8 * i + j] = C % 2
            C //= 2
    return b


def byte_encode(d, F):
    """Algorithm 5 -- ByteEncode_d(F)   (FIPS 203 §4.2.1, p. 22).

    "Encodes an array of d-bit integers into a byte array for 1 <= d <= 12."

    Input:  integer array F in Z_m^256, where m = 2^d if d < 12, and m = q if
            d = 12
    Output: byte array B in B^(32*d)

    Steps (Algorithm 5): for each i, write the d bits of F[i], LSB first:
        a = F[i]
        for j = 0 .. d-1:
            b[i*d + j] = a mod 2
            a = (a - b[i*d + j]) / 2
      then B = BitsToBytes(b).
    """
    assert 1 <= d <= 12
    b = [0] * (256 * d)
    for i in range(256):
        a = F[i]
        for j in range(d):
            b[i * d + j] = a % 2
            a = (a - b[i * d + j]) // 2
    return bits_to_bytes(b)


def byte_decode(d, B):
    """Algorithm 6 -- ByteDecode_d(B)   (FIPS 203 §4.2.1, p. 22).

    "Decodes a byte array into an array of d-bit integers for 1 <= d <= 12."

    Input:  byte array B in B^(32*d)
    Output: integer array F in Z_m^256, where m = 2^d if d < 12 and m = q if
            d = 12

    For d = 12 the 12-bit segment is reduced modulo q (p. 21):
        "ByteDecode12 converts each 12-bit segment of its input into an
         integer modulo 2^12 = 4096 and then reduces the result modulo q.
         This is no longer a one-to-one operation."

    Steps (Algorithm 6):
        b = BytesToBits(B)
        for i = 0 .. 255:
            F[i] = sum_{j=0..d-1} b[i*d + j] * 2^j   mod m
    """
    assert 1 <= d <= 12
    m = (1 << d) if d < 12 else Q
    b = bytes_to_bits(B)
    F = [0] * 256
    for i in range(256):
        val = 0
        for j in range(d):
            val += b[i * d + j] * (1 << j)
        F[i] = val % m
    return F


def _nearest_int(num, den):
    """Round num/den (non-negative integers) to the nearest integer, halves up.

    FIPS 203 §2.3 (p. 6):
        "The rounding of x to the nearest integer.  If x = y + 1/2 for some
         y in Z, then [x] = y + 1."

    floor(x + 1/2) = floor((2*num + den) / (2*den)) -- integer arithmetic only.
    """
    return (2 * num + den) // (2 * den)


def compress(d, x):
    """Compress_d: Z_q -> Z_{2^d},  x |-> [ (2^d / q) * x ] mod 2^d  -- (4.7), p. 21.

    FIPS 203 §4.2.1:
        "Division and rounding in the computation of these functions are
         performed in the set of rational numbers.  Floating-point
         computations shall not be used."

    (Apply element-wise to arrays, per §2.4.8.)
    """
    return _nearest_int((1 << d) * x, Q) % (1 << d)


def decompress(d, y):
    """Decompress_d: Z_{2^d} -> Z_q,  y |-> [ (q / 2^d) * y ]  -- (4.8), p. 21.

    Note Decompress_1(1) = [q/2] = 1665 -- the value a 1-bit becomes in
    K-PKE.Encrypt's message polynomial mu = Decompress_1(ByteDecode_1(m)).
    """
    return _nearest_int(Q * y, 1 << d)
