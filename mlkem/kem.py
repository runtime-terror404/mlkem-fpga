"""
kem.py -- the ML-KEM key-encapsulation mechanism (FIPS 203 §6-§7,
Algorithms 16-21).

FIPS 203 §6 "Main Internal Algorithms" (p. 32):
    "This section specifies three algorithms: ML-KEM.KeyGen_internal,
     ML-KEM.Encaps_internal, and ML-KEM.Decaps_internal.  These three
     algorithms are all deterministic, meaning that their output is completely
     determined by their input.  No randomness is sampled inside of these
     algorithms."

FIPS 203 §7 "The ML-KEM Key-Encapsulation Mechanism" (p. 35):
    "This section describes the three main algorithms of the ML-KEM scheme:
         1. Key generation (ML-KEM.KeyGen)
         2. Encapsulation (ML-KEM.Encaps)
         3. Decapsulation (ML-KEM.Decaps)"

Algorithms implemented here:
    Algorithm 16  ML-KEM.KeyGen_internal(d, z)
    Algorithm 17  ML-KEM.Encaps_internal(ek, m)
    Algorithm 18  ML-KEM.Decaps_internal(dk, c)
    Algorithm 19  ML-KEM.KeyGen()
    Algorithm 20  ML-KEM.Encaps(ek)        -- wrapper adds the §7.2 key check
    Algorithm 21  ML-KEM.Decaps(dk, c)     -- wrapper adds the §7.3 input check

The public wrappers `keygen`, `encaps`, `decaps` are the only functions that
draw randomness (secrets.token_bytes, the RBG) and perform input checking;
they may also be called with explicit seeds for deterministic testing and
golden-vector generation.
"""

import secrets

from .hashes import H, J, G
from .conv import byte_encode, byte_decode
from .kpke import kpke_keygen, kpke_encrypt, kpke_decrypt


# ---------------------------------------------------------------------------
# Input checks -- FIPS 203 §7.2 (p. 36) and §7.3 (p. 37)

def check_encaps_key(params, ek):
    """Encapsulation key check -- FIPS 203 §7.2 (p. 36).

    "To check a candidate encapsulation key ek, perform the following:
       1. (Type check) If ek is not an array of bytes of length 384k + 32 for
          the value of k specified by the relevant parameter set, then input
          checking failed.
       2. (Modulus check) Perform the computation
              test <- ByteEncode12(ByteDecode12(ek[0 : 384k]))
          If test != ek[0 : 384k], then input checking failed.  This check
          ensures that the integers encoded in the public key are in the
          valid range [0, q - 1]."

    Raises ValueError if either check fails.
    """
    k = params.k
    if len(ek) != 384 * k + 32:
        raise ValueError("encapsulation key check: bad length")
    enc = ek[:384 * k]
    test = b"".join(
        byte_encode(12, byte_decode(12, enc[384 * i:384 * (i + 1)]))
        for i in range(k))
    if test != enc:
        raise ValueError("encapsulation key check: modulus check failed")


def check_decaps_key(params, dk):
    """Decapsulation key part of the §7.3 check -- FIPS 203 §7.3 (p. 37).

    "2. (Decapsulation key type check) If dk is not a byte array of length
        768k + 96 for the value of k specified by the relevant parameter set,
        then input checking has failed.
     3. (Hash check) Perform the computation
            test <- H(dk[384k : 768k + 32]).
        If test != dk[768k + 32 : 768k + 64], then input checking has failed."

    Raises ValueError if either check fails.
    """
    k = params.k
    if len(dk) != 768 * k + 96:
        raise ValueError("decapsulation key check: bad length")
    h = H(dk[384 * k:768 * k + 32])
    if h != dk[768 * k + 32:768 * k + 64]:
        raise ValueError("decapsulation key check: hash check failed")


def check_decaps_input(params, dk, c):
    """Decapsulation input check -- FIPS 203 §7.3 (p. 37).

    "To check a candidate decapsulation key dk and ciphertext c, perform the
     following checks:
       1. (Ciphertext type check) If c is not a byte array of length
          32(du*k + dv) for the values of du, dv, and k specified by the
          relevant parameter set, then input checking has failed.
       2. (Decapsulation key type check) ...
       3. (Hash check) ..."

    Raises ValueError if any check fails.
    """
    k = params.k
    if len(c) != 32 * (params.du * k + params.dv):
        raise ValueError("decapsulation input check: bad ciphertext length")
    check_decaps_key(params, dk)


# ---------------------------------------------------------------------------
# Algorithm 16

def keygen_internal(params, d, z, trace=None):
    """Algorithm 16 -- ML-KEM.KeyGen_internal(d, z)   (FIPS 203 §6.1, p. 32).

    "Uses randomness to generate an encapsulation key and a corresponding
     decapsulation key."

    Input:  randomness d in B^32.
    Input:  randomness z in B^32.
    Output: encapsulation key ek in B^(384k+32).
    Output: decapsulation key dk in B^(768k+96).

    Informal description (p. 32):
        "The core subroutine of ML-KEM.KeyGen_internal is the key generation
         algorithm of K-PKE (Algorithm 13).  The encapsulation key is simply
         the encryption key of K-PKE.  The decapsulation key consists of the
         decryption key of K-PKE, the encapsulation key, a hash of the
         encapsulation key, and a random 32-byte value.  This random value
         will be used in the 'implicit rejection' mechanism of the internal
         decapsulation algorithm (Algorithm 18)."

    Steps (Algorithm 16):
        1  (ekPKE, dkPKE) <- K-PKE.KeyGen(d)
        2  ek <- ekPKE
        3  dk <- dkPKE || ek || H(ek) || z
        4  return (ek, dk)

    If `trace` is a dict, the K-PKE.KeyGen intermediates (rho, sigma, A_hat,
    s, e, s_hat, e_hat, t_hat) are stored in it -- see kpke.kpke_keygen.
    """
    ek, dk_pke = kpke_keygen(params, d, trace=trace)
    dk = dk_pke + ek + H(ek) + z
    return ek, dk


# ---------------------------------------------------------------------------
# Algorithm 17

def encaps_internal(params, ek, m, trace=None):
    """Algorithm 17 -- ML-KEM.Encaps_internal(ek, m)   (FIPS 203 §6.2, p. 33).

    "Uses the encapsulation key and randomness to generate a key and an
     associated ciphertext."

    Input:  encapsulation key ek in B^(384k+32).
    Input:  randomness m in B^32.
    Output: shared secret key K in B^32.
    Output: ciphertext c in B^(32(du*k + dv)).

    Informal description (p. 33):
        "The core subroutine of ML-KEM.Encaps_internal is the encryption
         algorithm of K-PKE, which is used to encrypt a random value m into a
         ciphertext c.  A copy of the shared secret key K and the randomness
         used during encryption are derived from m and the encapsulation key
         ek via hashing.  Specifically, H is applied to ek, and the result is
         concatenated with m and then hashed using G.  Finally, the algorithm
         outputs the shared secret key K and the ciphertext c."

    Steps (Algorithm 17):
        1  (K, r) <- G(m || H(ek))
        2  c <- K-PKE.Encrypt(ek, m, r)
        3  return (K, c)

    If `trace` is a dict, the K-PKE.Encrypt intermediates plus K and r are
    stored in it -- see kpke.kpke_encrypt.
    """
    K, r = G(m + H(ek))
    c = kpke_encrypt(params, ek, m, r, trace=trace)
    if trace is not None:
        trace.update(K=K, r=r)
    return K, c


# ---------------------------------------------------------------------------
# Algorithm 18

def decaps_internal(params, dk, c, trace=None):
    """Algorithm 18 -- ML-KEM.Decaps_internal(dk, c)   (FIPS 203 §6.3, p. 34).

    "Uses the decapsulation key to produce a shared secret key from a
     ciphertext."

    Input:  decapsulation key dk in B^(768k+96).
    Input:  ciphertext c in B^(32(du*k + dv)).
    Output: shared secret key K in B^32.

    Informal description (pp. 33-34):
        "The decapsulation algorithm begins by parsing out the components of
         the decapsulation key dk of ML-KEM.  These components are an
         (encryption key, decryption key) pair for K-PKE, a hash value h, and
         a random value z.  The decryption key of K-PKE is then used to
         decrypt the input ciphertext c to get a plaintext m'.  The
         decapsulation algorithm then re-encrypts m' and computes a candidate
         shared secret key K' in the same manner as should have been done in
         encapsulation.  Specifically, K' and the encryption randomness r'
         are computed by hashing m' and the encryption key of K-PKE, and a
         ciphertext c' is generated by encrypting m' using randomness r'.
         Finally, decapsulation checks whether the resulting ciphertext c'
         matches the provided ciphertext c.  If it does not, the algorithm
         performs an 'implicit rejection': the value of K' is changed to a
         hash of c together with the random value z stored in the ML-KEM
         secret key."

    Steps (Algorithm 18):
         1  dkPKE <- dk[0 : 384k]
         2  ekPKE <- dk[384k : 768k + 32]
         3  h     <- dk[768k + 32 : 768k + 64]
         4  z     <- dk[768k + 64 : 768k + 96]
         5  m' <- K-PKE.Decrypt(dkPKE, c)
         6  (K', r') <- G(m' || h)
         7  K_bar <- J(z || c)
         8  c' <- K-PKE.Encrypt(ekPKE, m', r')
         9  if c != c' then
        10      K' <- K_bar                    # implicit reject
        11  end if
        12  return K'

    If `trace` is a dict, the K-PKE.Decrypt intermediates plus m_prime,
    K_g (G's output before the reject test), r_prime, K_bar, c_prime,
    rejected and K_out are stored in it.
    """
    k = params.k
    dk_pke = dk[:384 * k]
    ek_pke = dk[384 * k:768 * k + 32]
    h = dk[768 * k + 32:768 * k + 64]
    z = dk[768 * k + 64:768 * k + 96]

    m_prime = kpke_decrypt(params, dk_pke, c, trace=trace)
    K_g, r_prime = G(m_prime + h)
    K_bar = J(z + c)
    c_prime = kpke_encrypt(params, ek_pke, m_prime, r_prime)
    rejected = (c != c_prime)
    K_out = K_bar if rejected else K_g

    if trace is not None:
        trace.update(m_prime=m_prime, K_g=K_g, r_prime=r_prime, K_bar=K_bar,
                     c_prime=c_prime, rejected=rejected, K_out=K_out)
    return K_out


# ---------------------------------------------------------------------------
# Algorithms 19-21: the public API (randomness + input checking)

def keygen(params, d=None, z=None):
    """Algorithm 19 -- ML-KEM.KeyGen()   (FIPS 203 §7.1, p. 35).

    "Generates an encapsulation key and a corresponding decapsulation key."

    Output: encapsulation key ek in B^(384k+32).
    Output: decapsulation key dk in B^(768k+96).

    Steps (Algorithm 19):
        1  d <- random B^32        (from an approved RBG, §3.3)
        2  z <- random B^32
        3  if d == NULL or z == NULL then return fail
        6  (ek, dk) <- ML-KEM.KeyGen_internal(d, z)
        7  return (ek, dk)

    Here `secrets.token_bytes(32)` is the RBG.  d and z may be passed
    explicitly for deterministic testing; real key generation must use
    fresh randomness.
    """
    if d is None:
        d = secrets.token_bytes(32)
    if z is None:
        z = secrets.token_bytes(32)
    return keygen_internal(params, d, z)


def encaps(params, ek, m=None):
    """Algorithm 20 -- ML-KEM.Encaps(ek)   (FIPS 203 §7.2, p. 37).

    "Uses the encapsulation key to generate a shared secret key and an
     associated ciphertext."

    Checked input: encapsulation key ek in B^(384k+32).
    Output: shared secret key K in B^32.
    Output: ciphertext c in B^(32(du*k + dv)).

    Steps (Algorithm 20):
        1  m <- random B^32
        2  if m == NULL then return fail
        5  (K, c) <- ML-KEM.Encaps_internal(ek, m)
        6  return (K, c)

    The encapsulation key check of §7.2 runs first (`check_encaps_key`);
    m may be passed for deterministic testing.
    """
    check_encaps_key(params, ek)
    if m is None:
        m = secrets.token_bytes(32)
    return encaps_internal(params, ek, m)


def decaps(params, dk, c):
    """Algorithm 21 -- ML-KEM.Decaps(dk, c)   (FIPS 203 §7.3, p. 38).

    "Uses the decapsulation key to produce a shared secret key from a
     ciphertext."

    Checked input: decapsulation key dk in B^(768k+96).
    Checked input: ciphertext c in B^(32(du*k + dv)).
    Output: shared secret key K in B^32.

    Steps (Algorithm 21):
        1  K' <- ML-KEM.Decaps_internal(dk, c)
        2  return K'

    The decapsulation input check of §7.3 runs first (`check_decaps_input`).
    """
    check_decaps_input(params, dk, c)
    return decaps_internal(params, dk, c)
