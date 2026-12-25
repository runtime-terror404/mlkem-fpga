"""
sample.py -- the sampling algorithms of FIPS 203 §4.2.2 (Algorithms 7-8).

FIPS 203 §4.2.2 "Sampling Algorithms" (p. 22):
    "The algorithms of ML-KEM require two sampling subroutines that are
     specified in Algorithms 7 and 8.  Both of these algorithms can be used to
     convert a stream of uniformly random bytes into a sample from some desired
     distribution.  In this standard, these algorithms will be invoked with a
     stream of pseudorandom bytes as the input."

"Uniform sampling of NTT representations" (p. 22):
    "The algorithm SampleNTT (Algorithm 7) converts a seed together with two
     indexing bytes into a polynomial in the NTT domain.  If the seed is
     uniformly random, the resulting polynomial will be drawn from a
     distribution that is computationally indistinguishable from the uniform
     distribution on Tq.  ... See Appendix B for a note on (optionally) safely
     bounding the algorithm's while-loop iterations."

"Sampling from the centered binomial distribution" (p. 23):
    "ML-KEM makes use of a special distribution D_eta(Rq) of polynomials in Rq
     with small coefficients.  ... The distribution is parameterized by an
     integer eta in {2, 3}.  ... The algorithm SamplePolyCBD (Algorithm 8)
     samples the coefficient array of a polynomial f in Rq according to the
     distribution D_eta(Rq), provided that its input is a stream of uniformly
     random bytes."

Algorithms implemented here:
    Algorithm 7  SampleNTT(B)                 -- B = 34 bytes: seed || two indices
    Algorithm 8  SamplePolyCBD_eta(B)         -- B = 64*eta bytes
"""

from .params import Q
from .conv import bytes_to_bits
from .hashes import XOF


def sample_ntt(B):
    """Algorithm 7 -- SampleNTT(B)   (FIPS 203 §4.2.2, p. 23).

    "Takes a 32-byte seed and two indices as input and outputs a pseudorandom
     element of Tq."

    Input:  byte array B in B^34        -- a 32-byte seed along with two indices
    Output: array a_hat in Zq^256       -- the coefficients of the NTT of a
                                           polynomial

    Steps (Algorithm 7):
        ctx <- XOF.Init();  ctx <- XOF.Absorb(ctx, B);  j <- 0
        while j < 256:
            (ctx, C) <- XOF.Squeeze(ctx, 3)       # a fresh 3-byte array C
            d1 <- C[0] + 256 * (C[1] mod 16)      # 0 <= d1 < 2^12
            d2 <- floor(C[1] / 16) + 16 * C[2]    # 0 <= d2 < 2^12
            if d1 < q:
                a_hat[j] <- d1;  j <- j + 1
            if d2 < q and j < 256:
                a_hat[j] <- d2;  j <- j + 1
        return a_hat

    Appendix B (p. 46): implementations "should not bound this loop, if at all
    possible"; if a bound is used it "shall not use a limit lower than" 280
    iterations (probability of reaching the limit 2^-261).  The loop here is
    left unbounded.
    """
    assert len(B) == 34
    ctx = XOF()
    ctx.absorb(B)
    a_hat = [0] * 256
    j = 0
    while j < 256:
        C = ctx.squeeze(3)
        d1 = C[0] + 256 * (C[1] % 16)
        d2 = C[1] // 16 + 16 * C[2]
        if d1 < Q:
            a_hat[j] = d1
            j += 1
        if d2 < Q and j < 256:
            a_hat[j] = d2
            j += 1
    return a_hat


def sample_poly_cbd(eta, B):
    """Algorithm 8 -- SamplePolyCBD_eta(B)   (FIPS 203 §4.2.2, p. 23).

    "Takes a seed as input and outputs a pseudorandom sample from the
     distribution D_eta(Rq)."

    Input:  byte array B in B^(64*eta)
    Output: array f in Zq^256        -- the coefficients of the sampled
                                        polynomial

    Steps (Algorithm 8):
        b <- BytesToBits(B)
        for i = 0 .. 255:
            x <- sum_{j=0..eta-1} b[2*i*eta + j]          # 0 <= x <= eta
            y <- sum_{j=0..eta-1} b[2*i*eta + eta + j]    # 0 <= y <= eta
            f[i] <- x - y mod q     # 0 <= f[i] <= eta or q - eta <= f[i] <= q - 1
        return f
    """
    assert eta in (2, 3)
    assert len(B) == 64 * eta
    b = bytes_to_bits(B)
    f = [0] * 256
    for i in range(256):
        x = 0
        y = 0
        for j in range(eta):
            x += b[2 * i * eta + j]
            y += b[2 * i * eta + eta + j]
        f[i] = (x - y) % Q
    return f
