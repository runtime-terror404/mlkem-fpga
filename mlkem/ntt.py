"""
ntt.py -- The Number-Theoretic Transform (FIPS 203 §4.3, Algorithms 9-12).

FIPS 203 §4.3 "The Number-Theoretic Transform" (p. 24):
    "The Number-Theoretic Transform (NTT) can be viewed as a specialized, exact
     version of the discrete Fourier transform.  In the case of ML-KEM, the
     NTT is used to improve the efficiency of multiplication in the ring Rq.
     Recall that Rq is the ring Zq[X]/(X^n + 1) of polynomials of the form
     f = f0 + f1 X + ... + f255 X^255 (where fj in Zq for all j), with the
     ring operations defined by arithmetic modulo X^n + 1."

    "The ring Rq is isomorphic to another ring Tq, which is a direct sum of
     128 quadratic extensions of Zq.  The NTT is a computationally efficient
     isomorphism between these two rings. ... The isomorphism property implies
     that
          f x_Rq g = NTT^-1( f_hat x_Tq g_hat )                            (4.9)"

    "The mathematical structure of the NTT.  In ML-KEM, q is the prime
     3329 = 2^8 * 13 + 1, and n = 256.  There are 128 primitive 256-th roots
     of unity and no primitive 512-th roots of unity in Zq.  Note that
     zeta = 17 in Zq is a primitive 256-th root of unity modulo q.  Thus,
     zeta^128 = -1."

          X^256 + 1 = prod_{i=0..127} (X^2 - zeta^(2*BitRev7(i)+1))       (4.10)

          Tq := direct_sum_{i=0..127} Zq[X] / (X^2 - zeta^(2*BitRev7(i)+1))  (4.11)

Algorithms implemented here:
    Algorithm 9   NTT(f)
    Algorithm 10  NTT^-1(f_hat)
    Algorithm 11  MultiplyNTTs(f_hat, g_hat)
    Algorithm 12  BaseCaseMultiply(a0, a1, b0, b1, gamma)

Constant tables (FIPS 203 p. 25; Appendix A, pp. 44-45):
    ZETAS[i]  = zeta^BitRev7(i) mod q          for i = 0..127
    GAMMAS[i] = zeta^(2*BitRev7(i)+1) mod q    for i = 0..127
"""

from .params import Q, ZETA


def bitrev7(i):
    """BitRev7(i) -- bit reversal of a 7-bit integer (FIPS 203 §2.3, p. 6).

    "BitRev7(r)   Bit reversal of a seven-bit integer r.  Specifically, if
     r = r0 + 2*r1 + 4*r2 + ... + 64*r6 with ri in {0, 1}, then
     BitRev7(r) = r6 + 2*r5 + 4*r4 + ... + 64*r0."
    """
    out = 0
    for _ in range(7):
        out = (out << 1) | (i & 1)
        i >>= 1
    return out


# zeta^BitRev7(i) mod q -- used in Algorithms 9 and 10 (line 5 of each).
# The same table is printed in FIPS 203 Appendix A (p. 44).
ZETAS = [pow(ZETA, bitrev7(i), Q) for i in range(128)]

# zeta^(2*BitRev7(i)+1) mod q -- used in Algorithm 11.
# Appendix A (p. 45) prints this table as signed values (+-x).
GAMMAS = [pow(ZETA, 2 * bitrev7(i) + 1, Q) for i in range(128)]


def ntt(f):
    """Algorithm 9 -- NTT(f)   (FIPS 203 §4.3, p. 26).

    "Computes the NTT representation f_hat of the given polynomial f in Rq."

    Input:  array f in Zq^256      -- the coefficients of the input polynomial
    Output: array f_hat in Zq^256  -- the coefficients of the NTT of the input

    Steps (Algorithm 9):
        f_hat <- f;  i <- 1
        for len = 128, 64, ..., 2:
            for start = 0, 2*len, ..., 256 - 2*len:
                zeta <- ZETAS[i];  i <- i + 1
                for j = start .. start + len - 1:
                    t = zeta * f_hat[j + len]
                    f_hat[j + len] = f_hat[j] - t
                    f_hat[j]       = f_hat[j] + t          (all mod q)
        return f_hat
    """
    f_hat = list(f)
    i = 1
    length = 128
    while length >= 2:
        for start in range(0, 256, 2 * length):
            zeta = ZETAS[i]
            i += 1
            for j in range(start, start + length):
                t = zeta * f_hat[j + length] % Q
                f_hat[j + length] = (f_hat[j] - t) % Q
                f_hat[j] = (f_hat[j] + t) % Q
        length //= 2
    return f_hat


def ntt_inv(f_hat):
    """Algorithm 10 -- NTT^-1(f_hat)   (FIPS 203 §4.3, p. 26).

    "Computes the polynomial f in Rq that corresponds to the given NTT
     representation f_hat in Tq."

    Input:  array f_hat in Zq^256  -- the coefficients of the input NTT
    Output: array f in Zq^256      -- the coefficients of the inverse NTT

    Steps (Algorithm 10):
        f <- f_hat;  i <- 127
        for len = 2, 4, ..., 128:
            for start = 0, 2*len, ..., 256 - 2*len:
                zeta <- ZETAS[i];  i <- i - 1
                for j = start .. start + len - 1:
                    t = f[j]
                    f[j]       = t + f[j + len]
                    f[j + len] = zeta * (f[j + len] - t)   (all mod q)
        f <- f * 3303 mod q            -- 3303 = 128^-1 mod q (line 14)
        return f
    """
    f = list(f_hat)
    i = 127
    length = 2
    while length <= 128:
        for start in range(0, 256, 2 * length):
            zeta = ZETAS[i]
            i -= 1
            for j in range(start, start + length):
                t = f[j]
                f[j] = (t + f[j + length]) % Q
                f[j + length] = zeta * (f[j + length] - t) % Q
        length *= 2
    return [x * 3303 % Q for x in f]


def multiply_ntts(f_hat, g_hat):
    """Algorithm 11 -- MultiplyNTTs(f_hat, g_hat)   (FIPS 203 §4.3.1, p. 27).

    "Computes the product (in the ring Tq) of two NTT representations."

    Input:  two arrays f_hat, g_hat in Zq^256  -- the coefficients of two NTT
            representations
    Output: h_hat in Zq^256                   -- the product of the inputs

    FIPS 203 §4.3.1:
        "Algebraically, multiplication in the ring Tq consists of independent
         multiplication in each of the 128 coordinates with respect to the
         quadratic modulus of that coordinate."
         (equation 4.14)

    Steps (Algorithm 11):
        for i = 0 .. 127:
            (h_hat[2i], h_hat[2i+1]) = BaseCaseMultiply(f_hat[2i], f_hat[2i+1],
                                                        g_hat[2i], g_hat[2i+1],
                                                        GAMMAS[i])
    """
    h = [0] * 256
    for i in range(128):
        h[2 * i], h[2 * i + 1] = base_case_multiply(
            f_hat[2 * i], f_hat[2 * i + 1],
            g_hat[2 * i], g_hat[2 * i + 1],
            GAMMAS[i])
    return h


def base_case_multiply(a0, a1, b0, b1, gamma):
    """Algorithm 12 -- BaseCaseMultiply(a0, a1, b0, b1, gamma)  (p. 27).

    "Computes the product of two degree-one polynomials with respect to a
     quadratic modulus."

    Input:  a0, a1, b0, b1 in Zq  -- the coefficients of a0 + a1 X and b0 + b1 X
    Input:  gamma in Zq           -- the modulus is X^2 - gamma
    Output: c0, c1 in Zq          -- the coefficients of the product

    Steps (Algorithm 12):
        c0 <- a0*b0 + a1*b1*gamma
        c1 <- a0*b1 + a1*b0                    (mod q)
    """
    c0 = (a0 * b0 + a1 * b1 * gamma) % Q
    c1 = (a0 * b1 + a1 * b0) % Q
    return c0, c1
