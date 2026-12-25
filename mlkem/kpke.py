"""
kpke.py -- the K-PKE component scheme (FIPS 203 §5, Algorithms 13-15).

FIPS 203 §5 "The K-PKE Component Scheme" (p. 28):
    "This section describes the component scheme K-PKE.  As discussed in
     Section 3.3, K-PKE is not approved for use in a stand-alone fashion.  It
     serves only as a collection of subroutines for use in the algorithms of
     the approved scheme ML-KEM, as described in Section 7."

    "K-PKE consists of three algorithms:
         1. Key generation (K-PKE.KeyGen)
         2. Encryption (K-PKE.Encrypt)
         3. Decryption (K-PKE.Decrypt)"

    "The algorithms in this section do not perform any input checking because
     they are only invoked as subroutines of the main ML-KEM algorithms."

    "For simplicity, this description is written in terms of vectors and
     matrices whose entries are elements of Rq.  In the actual algorithm, most
     of the computations occur in the NTT domain in order to improve the
     efficiency of multiplication.  ... Linear-algebraic arithmetic with such
     vectors and matrices (e.g., line 18 of K-PKE.KeyGen) is performed as
     described in Sections 2.4.7 and 4.3.1.  The encryption and decryption
     keys of K-PKE are also stored in the NTT form."

Algorithms implemented here:
    Algorithm 13  K-PKE.KeyGen(d)
    Algorithm 14  K-PKE.Encrypt(ekPKE, m, r)
    Algorithm 15  K-PKE.Decrypt(dkPKE, c)

Vector/matrix arithmetic in the NTT domain follows FIPS 203 §2.4.7,
equations (2.12)-(2.14), p. 10.
"""

from .params import N, Q
from .hashes import G, PRF
from .conv import byte_encode, byte_decode, compress, decompress
from .ntt import ntt, ntt_inv, multiply_ntts
from .sample import sample_ntt, sample_poly_cbd


# ---------------------------------------------------------------------------
# Arithmetic in the NTT domain -- FIPS 203 §2.4.7, p. 10.
# Polynomials are lists of 256 ints; vectors are lists of k polynomials;
# the matrix A_hat is a k x k list of polynomials.

def _poly_add(a, b):
    """Coefficient-wise addition of two polynomials (in Rq or Tq, §2.4.5)."""
    return [(x + y) % Q for x, y in zip(a, b)]


def _poly_sub(a, b):
    """Coefficient-wise subtraction of two polynomials (in Rq or Tq, §2.4.5)."""
    return [(x - y) % Q for x, y in zip(a, b)]


def _mat_vec_mul(A_hat, u_hat, k):
    """w_hat <- A_hat o u_hat   (FIPS 203 (2.12), p. 10):

        w_hat[i] = sum_{j=0..k-1} A_hat[i,j] x_Tq u_hat[j]
    """
    w_hat = []
    for i in range(k):
        acc = [0] * N
        for j in range(k):
            prod = multiply_ntts(A_hat[i][j], u_hat[j])
            acc = _poly_add(acc, prod)
        w_hat.append(acc)
    return w_hat


def _mat_transpose_vec_mul(A_hat, u_hat, k):
    """y_hat <- A_hat^T o u_hat   (FIPS 203 (2.13), p. 10):

        y_hat[i] = sum_{j=0..k-1} A_hat[j,i] x_Tq u_hat[j]
    """
    y_hat = []
    for i in range(k):
        acc = [0] * N
        for j in range(k):
            prod = multiply_ntts(A_hat[j][i], u_hat[j])
            acc = _poly_add(acc, prod)
        y_hat.append(acc)
    return y_hat


def _vec_dot(u_hat, v_hat):
    """z_hat <- u_hat^T o v_hat   (FIPS 203 (2.14), p. 10):

        z_hat = sum_{j=0..k-1} u_hat[j] x_Tq v_hat[j]
    """
    acc = [0] * N
    for j in range(len(u_hat)):
        prod = multiply_ntts(u_hat[j], v_hat[j])
        acc = _poly_add(acc, prod)
    return acc


# ---------------------------------------------------------------------------
# Algorithm 13

def kpke_keygen(params, d, trace=None):
    """Algorithm 13 -- K-PKE.KeyGen(d)   (FIPS 203 §5.1, p. 29).

    "Uses randomness to generate an encryption key and a corresponding
     decryption key."

    Input:  randomness d in B^32.
    Output: encryption key ekPKE in B^(384k+32).
    Output: decryption key dkPKE in B^(384k).

    Informal description (p. 28):
        "The decryption key of K-PKE.KeyGen is a length-k vector s of
         elements of Rq (i.e., s in Rq^k).  Roughly speaking, s is a set of
         secret variables, while the encryption key is a collection of
         'noisy' linear equations (A, As + e) in the secret variables s.
         The rows of the matrix A form the equation coefficients.  This
         matrix is generated pseudorandomly using XOF with only a seed stored
         in the encryption key.  The secret s and the 'noise' e are sampled
         from centered binomial distributions using randomness expanded from
         another seed sigma via PRF.  Once A, s, and e are generated, the
         computation of the final part t = As + e of the encryption key takes
         place.  The results are appropriately encoded into byte arrays and
         output."

    Steps (Algorithm 13):
         1   (rho, sigma) <- G(d || k)     # byte 33 of the input is the
                                           #   module dimension k in {2,3,4}
         2   N <- 0
         3-7 for i, j in 0..k-1: A_hat[i,j] <- SampleNTT(rho || j || i)
         8-11 for i in 0..k-1: s[i] <- SamplePolyCBD_eta1(PRF_eta1(sigma, N));
                                 N <- N + 1
        12-15 for i in 0..k-1: e[i] <- SamplePolyCBD_eta1(PRF_eta1(sigma, N));
                                 N <- N + 1
        16   s_hat <- NTT(s)
        17   e_hat <- NTT(e)
        18   t_hat <- A_hat o s_hat + e_hat
        19   ekPKE <- ByteEncode12(t_hat) || rho
        20   dkPKE <- ByteEncode12(s_hat)
        21   return (ekPKE, dkPKE)

    If `trace` is a dict, intermediates are stored under their FIPS 203
    names (rho, sigma, A_hat, s, e, s_hat, e_hat, t_hat) for golden-vector
    checkpoints.
    """
    k = params.k

    # 1: G takes 32+1 bytes; byte 33 (0-based byte 32) is k itself.
    rho, sigma = G(d + bytes([k]))

    # 2-7: matrix A_hat in the NTT domain, generated from seed rho.
    A_hat = [[None] * k for _ in range(k)]
    for i in range(k):
        for j in range(k):
            A_hat[i][j] = sample_ntt(rho + bytes([j, i]))

    # 8-15: secret vector s and noise vector e (CBD, eta1).
    N_ctr = 0                       # "N" in the standard's pseudocode
    s = []
    for i in range(k):
        s.append(sample_poly_cbd(params.eta1, PRF(params.eta1, sigma, N_ctr)))
        N_ctr += 1
    e = []
    for i in range(k):
        e.append(sample_poly_cbd(params.eta1, PRF(params.eta1, sigma, N_ctr)))
        N_ctr += 1

    # 16-18: t_hat = A_hat o s_hat + e_hat   (the noisy linear system)
    s_hat = [ntt(poly) for poly in s]
    e_hat = [ntt(poly) for poly in e]
    As_hat = _mat_vec_mul(A_hat, s_hat, k)
    t_hat = [_poly_add(As_hat[i], e_hat[i]) for i in range(k)]

    # 19-20: keys, encoded in the NTT domain (ekPKE ends with seed rho)
    ek = b"".join(byte_encode(12, poly) for poly in t_hat) + rho
    dk = b"".join(byte_encode(12, poly) for poly in s_hat)

    if trace is not None:
        trace.update(rho=rho, sigma=sigma, A_hat=A_hat, s=s, e=e,
                     s_hat=s_hat, e_hat=e_hat, t_hat=t_hat)
    return ek, dk


# ---------------------------------------------------------------------------
# Algorithm 14

def kpke_encrypt(params, ek, m, r, trace=None):
    """Algorithm 14 -- K-PKE.Encrypt(ekPKE, m, r)   (FIPS 203 §5.2, p. 30).

    "Uses the encryption key to encrypt a plaintext message using the
     randomness r."

    Input:  encryption key ekPKE in B^(384k+32).
    Input:  message m in B^32.
    Input:  randomness r in B^32.
    Output: ciphertext c in B^(32(du*k + dv)).

    Informal description (pp. 30-31):
        "The algorithm K-PKE.Encrypt begins by extracting the vector t and
         the seed from the encryption key.  The seed is then expanded to
         re-generate the matrix A in the same manner as was done in
         K-PKE.KeyGen. ... To this end, K-PKE.Encrypt proceeds by generating
         a vector y in Rq^k and noise terms e1 in Rq^k and e2 in Rq, all of
         which are sampled from the centered binomial distribution using
         pseudorandomness expanded via PRF from the input randomness r.  One
         then computes the 'new noisy equation,' which is (up to some
         details) (A^T y + e1, t^T y + e2).  An appropriate encoding mu of
         the input message m is then added to the latter term in the pair.
         Finally, the resulting pair (u, v) is compressed, serialized into a
         byte array, and output as the ciphertext."

    Steps (Algorithm 14):
         1    N <- 0
         2    t_hat <- ByteDecode12(ekPKE[0 : 384k])
         3    rho <- ekPKE[384k : 384k + 32]
         4-8  for i, j: A_hat[i,j] <- SampleNTT(rho || j || i)
         9-12 for i: y[i] <- SamplePolyCBD_eta1(PRF_eta1(r, N));  N <- N + 1
        13-16 for i: e1[i] <- SamplePolyCBD_eta2(PRF_eta2(r, N)); N <- N + 1
        17    e2 <- SamplePolyCBD_eta2(PRF_eta2(r, N))
        18    y_hat <- NTT(y)
        19    u <- NTT^-1(A_hat^T o y_hat) + e1
        20    mu <- Decompress1(ByteDecode1(m))
        21    v <- NTT^-1(t_hat^T o y_hat) + e2 + mu
        22    c1 <- ByteEncode_du(Compress_du(u))
        23    c2 <- ByteEncode_dv(Compress_dv(v))
        24    return c <- (c1 || c2)

    If `trace` is a dict, intermediates are stored under their FIPS 203
    names (t_hat, rho, A_hat, y, e1, e2, y_hat, u, mu, v, c1, c2).
    """
    k = params.k

    # 1-3: decode the encryption key: t_hat (k polynomials) and seed rho
    t_hat = [byte_decode(12, ek[384 * i:384 * (i + 1)]) for i in range(k)]
    rho = ek[384 * k:384 * k + 32]

    # 4-8: re-generate A_hat exactly as in K-PKE.KeyGen
    A_hat = [[None] * k for _ in range(k)]
    for i in range(k):
        for j in range(k):
            A_hat[i][j] = sample_ntt(rho + bytes([j, i]))

    # 9-17: y, e1 (CBD, eta1/eta2) and e2 (CBD, eta2), one shared counter N
    N_ctr = 0
    y = []
    for i in range(k):
        y.append(sample_poly_cbd(params.eta1, PRF(params.eta1, r, N_ctr)))
        N_ctr += 1
    e1 = []
    for i in range(k):
        e1.append(sample_poly_cbd(params.eta2, PRF(params.eta2, r, N_ctr)))
        N_ctr += 1
    e2 = sample_poly_cbd(params.eta2, PRF(params.eta2, r, N_ctr))

    # 18-19: u = NTT^-1(A_hat^T o y_hat) + e1
    y_hat = [ntt(poly) for poly in y]
    ATy_hat = _mat_transpose_vec_mul(A_hat, y_hat, k)
    u = [_poly_add(ntt_inv(ATy_hat[i]), e1[i]) for i in range(k)]

    # 20-21: encode the 32-byte message m (one bit per coefficient) and
    #        v = NTT^-1(t_hat^T o y_hat) + e2 + mu
    mu = [decompress(1, bit) for bit in byte_decode(1, m)]
    v = _poly_add(_poly_add(ntt_inv(_vec_dot(t_hat, y_hat)), e2), mu)

    # 22-24: compress and serialize: c = c1 || c2
    c1 = b"".join(
        byte_encode(params.du, [compress(params.du, x) for x in poly])
        for poly in u)
    c2 = byte_encode(params.dv, [compress(params.dv, x) for x in v])
    c = c1 + c2

    if trace is not None:
        trace.update(t_hat=t_hat, rho=rho, A_hat=A_hat, y=y, e1=e1, e2=e2,
                     y_hat=y_hat, u=u, mu=mu, v=v, c1=c1, c2=c2)
    return c


# ---------------------------------------------------------------------------
# Algorithm 15

def kpke_decrypt(params, dk, c, trace=None):
    """Algorithm 15 -- K-PKE.Decrypt(dkPKE, c)   (FIPS 203 §5.3, p. 31).

    "Uses the decryption key to decrypt a ciphertext."

    Input:  decryption key dkPKE in B^(384k).
    Input:  ciphertext c in B^(32(du*k + dv)).
    Output: message m in B^32.

    Informal description (p. 31):
        "The algorithm K-PKE.Decrypt begins by recovering a pair (u', v')
         from the ciphertext c (see the description of K-PKE.Encrypt).  Here,
         one can think of u' as the coefficients of the equation and v' as
         the constant term.  The decryption key dkPKE contains the vector of
         secret variables s.  The decryption algorithm can thus use the
         decryption key to compute the true constant term v = s^T u' and
         calculate v' - v.  The decryption algorithm ends by decoding the
         plaintext message m from v' - v and outputting m."

    Steps (Algorithm 15):
        1-2  c1 <- c[0 : 32*du*k];  c2 <- c[32*du*k : 32*(du*k + dv)]
        3    u' <- Decompress_du(ByteDecode_du(c1))   (k polynomials)
        4    v' <- Decompress_dv(ByteDecode_dv(c2))   (one polynomial)
        5    s_hat <- ByteDecode12(dkPKE)             (k polynomials)
        6    w <- v' - NTT^-1(s_hat^T o NTT(u'))
        7    m <- ByteEncode1(Compress1(w))
        8    return m

    If `trace` is a dict, intermediates are stored under their FIPS 203
    names (c1, c2, u_prime, v_prime, s_hat, w).
    """
    k = params.k

    # 1-2: split the ciphertext
    c1_len = 32 * params.du * k
    c1 = c[:c1_len]
    c2 = c[c1_len:]

    # 3-4: decode + decompress u' (k polynomials) and v' (one polynomial)
    u_prime = []
    for i in range(k):
        chunk = c1[32 * params.du * i:32 * params.du * (i + 1)]
        u_prime.append([decompress(params.du, y)
                        for y in byte_decode(params.du, chunk)])
    v_prime = [decompress(params.dv, y) for y in byte_decode(params.dv, c2)]

    # 5: the secret in the NTT domain, straight from the decryption key
    s_hat = [byte_decode(12, dk[384 * i:384 * (i + 1)]) for i in range(k)]

    # 6: w = v' - NTT^-1(s_hat^T o NTT(u'))
    u_hat = [ntt(poly) for poly in u_prime]
    w = _poly_sub(v_prime, ntt_inv(_vec_dot(s_hat, u_hat)))

    # 7-8: one bit per coefficient -> 32-byte message
    m = byte_encode(1, [compress(1, x) for x in w])

    if trace is not None:
        trace.update(c1=c1, c2=c2, u_prime=u_prime, v_prime=v_prime,
                     s_hat=s_hat, w=w)
    return m
