"""
params.py -- ML-KEM constants and parameter sets (FIPS 203 §2.3, §8; Table 2).

FIPS 203 §2.3 "Mathematical Symbols" (p. 5):
    "n      Denotes the integer 256 throughout this document."
    "q      Denotes the prime integer 3329 = 2^8 * 13 + 1 throughout this document."
    "zeta   Denotes the integer 17, which is a primitive n-th root of unity
            modulo q."

FIPS 203 §8 "Parameter Sets" (p. 39):
    "ML-KEM is equipped with three parameter sets, each of which comprises five
     individual parameters: k, eta_1, eta_2, d_u, and d_v.  There are also two
     constants: n = 256 and q = 3329."

What the five parameters control (FIPS 203 §8, p. 39):
    k        -- dimensions of the matrix A_hat (and of vectors s, e, y, e1)
    eta_1    -- CBD distribution for s, e (K-PKE.KeyGen) and y (K-PKE.Encrypt)
    eta_2    -- CBD distribution for e1 and e2 (K-PKE.Encrypt)
    d_u, d_v -- bit widths for Compress/Decompress/ByteEncode/ByteDecode
                in K-PKE.Encrypt and K-PKE.Decrypt

Table 2 "Approved parameter sets for ML-KEM" (p. 39):

    parameter set   n    q     k   eta_1  eta_2  d_u  d_v   RBG strength (bits)
    ML-KEM-512      256  3329  2   3      2      10   4     128
    ML-KEM-768      256  3329  3   2      2      10   4     192
    ML-KEM-1024     256  3329  4   2      2      11   5     256
"""

from dataclasses import dataclass

N = 256
Q = 3329
ZETA = 17


@dataclass(frozen=True)
class ParameterSet:
    """One row of Table 2 (FIPS 203 §8, p. 39)."""
    name: str
    k: int
    eta1: int
    eta2: int
    du: int
    dv: int
    rbg_bits: int


ML_KEM_512 = ParameterSet("ML-KEM-512", k=2, eta1=3, eta2=2, du=10, dv=4, rbg_bits=128)
ML_KEM_768 = ParameterSet("ML-KEM-768", k=3, eta1=2, eta2=2, du=10, dv=4, rbg_bits=192)
ML_KEM_1024 = ParameterSet("ML-KEM-1024", k=4, eta1=2, eta2=2, du=11, dv=5, rbg_bits=256)

PARAMETER_SETS = {
    "ML-KEM-512": ML_KEM_512,
    "ML-KEM-768": ML_KEM_768,
    "ML-KEM-1024": ML_KEM_1024,
}
