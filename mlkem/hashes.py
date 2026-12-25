"""
hashes.py -- the cryptographic function wrappers of FIPS 203 §4.1 (pp. 18-20).

FIPS 203 §4.1 "Cryptographic Functions":
    "The algorithms specified in this publication require the use of several
     cryptographic functions.  Each function shall be instantiated by means of
     an approved hash function or an approved eXtendable-Output Function (XOF),
     as prescribed below.  The relevant hash functions and XOFs are described
     in detail in FIPS 202 [6]."

    "SHA3-256 and SHA3-512 are hash functions with one variable-length input
     and one fixed-length output. ... The inputs and outputs for both SHA3-256
     and SHA3-512 are always byte arrays."

    "SHAKE128 and SHAKE256 are XOFs with one variable-length input and one
     variable-length output. ... desired output length is always specified
     in bits."

Implemented here (all on top of Python's stdlib hashlib SHA3/SHAKE):

    PRF(eta, s, b)  := SHAKE256(s || b, 8 * 64 * eta)       FIPS 203 (4.3), p. 18
    H(s)            := SHA3-256(s)                          FIPS 203 (4.4), p. 18
    J(s)            := SHAKE256(s, 8 * 32)                  FIPS 203 (4.4), p. 18
    G(c)            := SHA3-512(c)  ->  (a, b)              FIPS 203 (4.5), p. 19
    XOF             --  incremental SHAKE128 wrapper        FIPS 203 §4.1, Alg 2
"""

import hashlib


def H(s):
    """H(s) := SHA3-256(s)   --   FIPS 203 (4.4), p. 18.

    FIPS 203 §4.1:
        "The functions H and J each take one variable-length input and produce
         one 32-byte output."
    """
    return hashlib.sha3_256(s).digest()


def J(s):
    """J(s) := SHAKE256(s, 8 * 32)   --   FIPS 203 (4.4), p. 18.

    FIPS 203 §4.1:
        "The functions H and J each take one variable-length input and produce
         one 32-byte output."
    """
    return hashlib.shake_256(s).digest(32)


def G(c):
    """G(c) := SHA3-512(c) -> (a, b)   --   FIPS 203 (4.5), p. 19.

    FIPS 203 §4.1:
        "The function G takes one variable-length input and produces two 32-byte
         outputs.  It will be denoted by G : B* -> B^32 x B^32.  The two outputs
         of G will be denoted by (a, b) <- G(c), where a, b in B^32, c in B*,
         and G(c) = a || b.  The function G shall be instantiated as
             G(c) := SHA3-512(c)."
    """
    out = hashlib.sha3_512(c).digest()
    return out[:32], out[32:]


def PRF(eta, s, b):
    """PRF_eta(s, b) := SHAKE256(s || b, 8 * 64 * eta)   --   FIPS 203 (4.2)-(4.3), p. 18.

    FIPS 203 §4.1:
        "The function PRF takes a parameter eta in {2, 3}, one 32-byte input,
         and one 1-byte input.  It produces one (64 * eta)-byte output."
        "PRF_eta(s, b) := SHAKE256(s || b, 8 * 64 * eta)"
        "Note that eta is only used to specify the desired output length and
         not to perform domain separation."
    """
    if isinstance(b, int):
        b = bytes([b])
    return hashlib.shake_256(s + b).digest(64 * eta)


class XOF:
    """Incremental SHAKE128 wrapper -- FIPS 203 §4.1 (pp. 19-20), Algorithm 2.

    FIPS 203 §4.1:
        "This standard uses a XOF wrapper defined in terms of the incremental
         API for SHAKE128 in SP 800-185 [21].  This SHAKE128 API consists of
         three functions:
             ctx <- SHAKE128.Init()
             ctx <- SHAKE128.Absorb(ctx, str)
             (ctx, B) <- SHAKE128.Squeeze(ctx, 8 * z)

    The wrapper XOF is defined as follows:
        1.  XOF.Init()            = SHAKE128.Init().
        2.  XOF.Absorb(ctx, str)  = SHAKE128.Absorb(ctx, str).
        3.  XOF.Squeeze(ctx, ell) = SHAKE128.Squeeze(ctx, 8 * ell).
        Note that XOF.Squeeze requires the input length to be specified in bytes."

    A single SHAKE128 call with the concatenated absorb input and the total
    output length is equivalent to the sequence of Absorb/Squeeze operations
    (Algorithm 2, p. 19).  hashlib only returns prefixes of the stream, so
    this class remembers how many bytes have already been squeezed and slices
    the longer prefix on each call.
    """

    def __init__(self):
        self._absorbed = b""
        self._squeezed = 0

    def absorb(self, data):
        """XOF.Absorb(ctx, str) -- add bytes to the absorb buffer."""
        assert self._squeezed == 0, "absorb before squeezing (Algorithm 2 order)"
        self._absorbed += data

    def squeeze(self, nbytes):
        """XOF.Squeeze(ctx, ell) -- return the next `nbytes` of output."""
        out = hashlib.shake_128(self._absorbed).digest(self._squeezed + nbytes)
        chunk = out[self._squeezed:]
        self._squeezed += nbytes
        return chunk
