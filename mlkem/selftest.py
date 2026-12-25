"""
selftest.py -- checks for the FIPS 203 model (slices 1-4: complete ML-KEM).

Run from the python/ directory:
    python3 -m mlkem.selftest

Checks:
  1. Appendix A zeta table:  ntt.ZETAS equals the 128 numbers printed in
     FIPS 203 Appendix A (p. 44).
  2. Appendix A gamma table: ntt.GAMMAS equals the signed table (p. 45).
  3. FIPS p. 21 little-endian example: bit string 11010001 <-> byte 139.
  4. BitsToBytes / BytesToBits round-trip.
  5. ByteEncode_d / ByteDecode_d round-trip for d = 1 .. 12.
  6. Compress_d(Decompress_d(y)) == y for all d < 12 and all y in Z_{2^d}
     (FIPS 203 p. 21 property).
  7. Decompress_1(1) == 1665  (the ML-KEM bit-1 encoding value).
  8. Hash wrappers: output lengths, and the XOF stream equals slicing one
     SHAKE128 output (Algorithm 2 equivalence).
  9. NTT round-trip: NTT^-1(NTT(f)) == f.
 10. MultiplyNTTs: NTT^-1(MultiplyNTTs(NTT(f), NTT(g))) equals the schoolbook
     product in Rq = Zq[X]/(X^256 + 1).
 11. SampleNTT: length, range, determinism, and equality with an independent
     SHAKE128-stream parsing of Algorithm 7.
 12. SamplePolyCBD: hand-checked coefficients (eta = 2, 3) and CBD range.
 13. K-PKE (Algorithms 13-15): key/ciphertext sizes, trace consistency with
     ek/dk, Encrypt->Decrypt round-trip for ML-KEM-512 and ML-KEM-768.
 14. KEM round-trip (Algorithms 16-18) and implicit reject for 512, 768.
 15. KEM input checks (S7.2/S7.3): ek length/modulus, dk length/hash, ct length.
 16. KEM public API (randomness path) round-trip.
 17. NIST ACVP KATs -- keyGen (25 tests each for ML-KEM-512 and ML-KEM-768).
 18. NIST ACVP KATs -- encapsulation, decapsulation (incl. modified ciphertext)
     and the encapsulation/decapsulation key checks.
"""

import hashlib
import json
import random
from pathlib import Path

from .params import Q, ML_KEM_512, ML_KEM_768, PARAMETER_SETS
from .conv import (bits_to_bytes, bytes_to_bits, byte_encode, byte_decode,
                   compress, decompress)
from .ntt import ZETAS, GAMMAS, ntt, ntt_inv, multiply_ntts
from .sample import sample_ntt, sample_poly_cbd
from .kpke import kpke_keygen, kpke_encrypt, kpke_decrypt
from .kem import (keygen_internal, encaps_internal, decaps_internal,
                  keygen, encaps, decaps,
                  check_encaps_key, check_decaps_key, check_decaps_input)
from . import hashes

# ---------------------------------------------------------------------------
# FIPS 203 Appendix A (pp. 44-45), copied from the PDF.

APPENDIX_A_ZETAS = [
    1, 1729, 2580, 3289, 2642, 630, 1897, 848,
    1062, 1919, 193, 797, 2786, 3260, 569, 1746,
    296, 2447, 1339, 1476, 3046, 56, 2240, 1333,
    1426, 2094, 535, 2882, 2393, 2879, 1974, 821,
    289, 331, 3253, 1756, 1197, 2304, 2277, 2055,
    650, 1977, 2513, 632, 2865, 33, 1320, 1915,
    2319, 1435, 807, 452, 1438, 2868, 1534, 2402,
    2647, 2617, 1481, 648, 2474, 3110, 1227, 910,
    17, 2761, 583, 2649, 1637, 723, 2288, 1100,
    1409, 2662, 3281, 233, 756, 2156, 3015, 3050,
    1703, 1651, 2789, 1789, 1847, 952, 1461, 2687,
    939, 2308, 2437, 2388, 733, 2337, 268, 641,
    1584, 2298, 2037, 3220, 375, 2549, 2090, 1645,
    1063, 319, 2773, 757, 2099, 561, 2466, 2594,
    2804, 1092, 403, 1026, 1143, 2150, 2775, 886,
    1722, 1212, 1874, 1029, 2110, 2935, 885, 2154,
]

APPENDIX_A_GAMMAS_SIGNED = [
    17, -17, 2761, -2761, 583, -583, 2649, -2649,
    1637, -1637, 723, -723, 2288, -2288, 1100, -1100,
    1409, -1409, 2662, -2662, 3281, -3281, 233, -233,
    756, -756, 2156, -2156, 3015, -3015, 3050, -3050,
    1703, -1703, 1651, -1651, 2789, -2789, 1789, -1789,
    1847, -1847, 952, -952, 1461, -1461, 2687, -2687,
    939, -939, 2308, -2308, 2437, -2437, 2388, -2388,
    733, -733, 2337, -2337, 268, -268, 641, -641,
    1584, -1584, 2298, -2298, 2037, -2037, 3220, -3220,
    375, -375, 2549, -2549, 2090, -2090, 1645, -1645,
    1063, -1063, 319, -319, 2773, -2773, 757, -757,
    2099, -2099, 561, -561, 2466, -2466, 2594, -2594,
    2804, -2804, 1092, -1092, 403, -403, 1026, -1026,
    1143, -1143, 2150, -2150, 2775, -2775, 886, -886,
    1722, -1722, 1212, -1212, 1874, -1874, 1029, -1029,
    2110, -2110, 2935, -2935, 885, -885, 2154, -2154,
]


def check_appendix_zetas():
    assert ZETAS == APPENDIX_A_ZETAS, "computed zeta table != Appendix A"


def check_appendix_gammas():
    assert GAMMAS == [g % Q for g in APPENDIX_A_GAMMAS_SIGNED], \
        "computed gamma table != Appendix A"


def check_byte_example():
    # FIPS 203 p. 21: "the 8-bit string 11010001 corresponds to the byte
    # 2^0 + 2^1 + 2^3 + 2^7 = 139" (bits listed in little-endian order)
    assert bytes_to_bits(bytes([139])) == [1, 1, 0, 1, 0, 0, 0, 1]
    assert bits_to_bytes([1, 1, 0, 1, 0, 0, 0, 1]) == bytes([139])


def check_bits_roundtrip():
    B = bytes(range(64))
    assert bits_to_bytes(bytes_to_bits(B)) == B


def check_byte_codec():
    for d in range(1, 13):
        m = (1 << d) if d < 12 else Q
        F = [(i * 37 + 5) % m for i in range(256)]
        B = byte_encode(d, F)
        assert len(B) == 32 * d
        assert byte_decode(d, B) == F, f"round-trip failed at d={d}"


def check_compress_property():
    for d in range(1, 12):
        for y in range(1 << d):
            assert compress(d, decompress(d, y)) == y, \
                f"Compress_{d}(Decompress_{d}({y})) != {y}"


def check_delta():
    assert decompress(1, 1) == 1665


def check_hashes():
    s = bytes(range(32))
    assert len(hashes.H(s)) == 32
    assert len(hashes.J(s)) == 32
    a, b = hashes.G(s)
    assert len(a) == 32 and len(b) == 32
    assert len(hashes.PRF(2, s, 0)) == 64 * 2
    assert len(hashes.PRF(3, s, 1)) == 64 * 3
    # XOF streaming must equal slicing one SHAKE128 output (Algorithm 2)
    x = hashes.XOF()
    x.absorb(b"abc")
    x.absorb(b"def")
    p1 = x.squeeze(3)
    p2 = x.squeeze(5)
    assert p1 + p2 == hashlib.shake_128(b"abcdef").digest(8)


def rand_poly(seed):
    rng = random.Random(seed)
    return [rng.randrange(Q) for _ in range(256)]


def check_ntt_roundtrip():
    for seed in (0, 1):
        f = rand_poly(seed)
        assert ntt_inv(ntt(f)) == f, f"NTT round-trip failed (seed {seed})"


def schoolbook_mul(f, g):
    """Reference product in Rq = Zq[X]/(X^256 + 1): X^256 = -1."""
    h = [0] * 256
    for i in range(256):
        for j in range(256):
            if i + j < 256:
                h[i + j] += f[i] * g[j]
            else:
                h[i + j - 256] -= f[i] * g[j]
    return [x % Q for x in h]


def check_multiply_ntts():
    f = rand_poly(0)
    g = rand_poly(1)
    via_ntt = ntt_inv(multiply_ntts(ntt(f), ntt(g)))
    ref = schoolbook_mul(f, g)
    assert via_ntt == ref, "MultiplyNTTs != schoolbook product in Rq"


def ref_sample_ntt(B):
    """Independent slow form of Algorithm 7: squeeze one long SHAKE128 stream
    and parse it in 3-byte chunks."""
    stream = hashlib.shake_128(B).digest(4096)
    out = []
    i = 0
    while len(out) < 256:
        c0, c1, c2 = stream[i], stream[i + 1], stream[i + 2]
        i += 3
        d1 = c0 + 256 * (c1 % 16)
        d2 = c1 // 16 + 16 * c2
        if d1 < Q:
            out.append(d1)
        if d2 < Q and len(out) < 256:
            out.append(d2)
    return out


def check_sample_ntt():
    B = bytes(range(34))
    a = sample_ntt(B)
    assert len(a) == 256
    assert all(0 <= x < Q for x in a)
    assert a == ref_sample_ntt(B), "SampleNTT != independent reference"
    assert a == sample_ntt(B), "SampleNTT not deterministic"
    assert a != sample_ntt(bytes(range(1, 35))), "index bytes ignored?"


def check_sample_cbd():
    # all-zero bytes -> x = y = 0 -> all coefficients 0
    assert sample_poly_cbd(2, bytes(128)) == [0] * 256
    assert sample_poly_cbd(3, bytes(192)) == [0] * 256
    # eta = 2, B[0] = 75 = bits (LSB first) 1,1,0,1,0,0,1,0 :
    #   i=0: x = b0+b1 = 2, y = b2+b3 = 1 -> 2-1 = 1
    #   i=1: x = b4+b5 = 0, y = b6+b7 = 1 -> -1 mod q = 3328
    B = bytes([75]) + bytes(127)
    f = sample_poly_cbd(2, B)
    assert f[0] == 1 and f[1] == Q - 1
    assert all(x == 0 for x in f[2:])
    # eta = 3, B[0] = 25 = bits (LSB first) 1,0,0,1,1,0,0,0 :
    #   i=0: x = b0+b1+b2 = 1, y = b3+b4+b5 = 2 -> -1 mod q = 3328
    f3 = sample_poly_cbd(3, bytes([25]) + bytes(191))
    assert f3[0] == Q - 1
    # every coefficient is in [0, eta] U [q-eta, q-1]
    for eta, nbytes in ((2, 128), (3, 192)):
        Bx = bytes(i % 256 for i in range(1, nbytes + 1))
        fx = sample_poly_cbd(eta, Bx)
        assert len(fx) == 256
        for x in fx:
            assert x <= eta or x >= Q - eta, f"CBD coefficient {x} out of range"


def check_kpke_roundtrip():
    for params in (ML_KEM_512, ML_KEM_768):
        k = params.k
        d = bytes(range(32))
        m = bytes(range(32, 64))
        r = bytes(range(64, 96))

        tr_gen = {}
        ek, dk = kpke_keygen(params, d, trace=tr_gen)
        assert len(ek) == 384 * k + 32
        assert len(dk) == 384 * k
        # t_hat reconstructed from ek equals the traced t_hat
        enc_t = [byte_decode(12, ek[384 * i:384 * (i + 1)]) for i in range(k)]
        assert enc_t == tr_gen["t_hat"]
        # s_hat is stored in dk exactly as traced
        dec_s = [byte_decode(12, dk[384 * i:384 * (i + 1)]) for i in range(k)]
        assert dec_s == tr_gen["s_hat"]

        c = kpke_encrypt(params, ek, m, r)
        assert len(c) == 32 * (params.du * k + params.dv)
        assert kpke_encrypt(params, ek, m, r) == c            # deterministic
        assert kpke_encrypt(params, ek, m, bytes(32)) != c    # r matters

        m2 = kpke_decrypt(params, dk, c)
        assert m2 == m, f"K-PKE round-trip failed for {params.name}"

        # message encoding: bit 0 of m sets mu[0] = Decompress_1(1) = 1665
        tr_enc = {}
        kpke_encrypt(params, ek, bytes([1]) + bytes(31), r, trace=tr_enc)
        assert tr_enc["mu"][0] == 1665 and tr_enc["mu"][1] == 0

        # a different seed d gives a different key
        ek2, _ = kpke_keygen(params, bytes(32))
        assert ek2 != ek


def expect_value_error(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def check_kem_roundtrip():
    for params in (ML_KEM_512, ML_KEM_768):
        k = params.k
        d = bytes(range(32))
        z = bytes(range(32, 64))
        m = bytes(range(64, 96))
        ek, dk = keygen_internal(params, d, z)
        assert len(ek) == 384 * k + 32
        assert len(dk) == 768 * k + 96
        # dk layout: dkPKE || ek || H(ek) || z   (Algorithm 16 line 3)
        assert dk[384 * k:768 * k + 32] == ek
        assert dk[768 * k + 32:768 * k + 64] == hashes.H(ek)
        assert dk[768 * k + 64:] == z

        K, c = encaps_internal(params, ek, m)
        assert len(K) == 32
        assert len(c) == 32 * (params.du * k + params.dv)
        K2 = decaps_internal(params, dk, c)
        assert K2 == K, f"KEM round-trip failed for {params.name}"

        # implicit reject: flip one ciphertext byte -> K_bar = J(z || c_bad)
        c_bad = bytes([c[0] ^ 1]) + c[1:]
        tr = {}
        K3 = decaps_internal(params, dk, c_bad, trace=tr)
        assert tr["rejected"] is True
        assert K3 == hashes.J(z + c_bad)
        assert K3 != K


def check_kem_input_checks():
    params = ML_KEM_512
    k = params.k
    ek, dk = keygen_internal(params, bytes(range(32)), bytes(range(32, 64)))
    c = encaps_internal(params, ek, bytes(range(64, 96)))[1]

    check_encaps_key(params, ek)                       # good key passes
    expect_value_error(lambda: check_encaps_key(params, ek[:-1]))
    # modulus check: force the first 12-bit coefficient to 4095 (>= q)
    bad_ek = bytes([0xFF, (ek[1] & 0xF0) | 0x0F]) + ek[2:]
    expect_value_error(lambda: check_encaps_key(params, bad_ek))

    check_decaps_input(params, dk, c)                  # good inputs pass
    expect_value_error(lambda: check_decaps_input(params, dk, c[:-1]))
    expect_value_error(lambda: check_decaps_input(params, dk[:-1], c))
    pos = 768 * k + 32                                 # where H(ek) lives
    dk_bad_h = dk[:pos] + bytes([dk[pos] ^ 1]) + dk[pos + 1:]
    expect_value_error(lambda: check_decaps_input(params, dk_bad_h, c))


def check_kem_public_api():
    params = ML_KEM_512
    ek, dk = keygen(params)             # fresh randomness via secrets
    K, c = encaps(params, ek)
    assert decaps(params, dk, c) == K
    # deterministic path through the public wrappers
    ek2, dk2 = keygen(params, d=bytes(range(32)), z=bytes(range(32, 64)))
    K2, c2 = encaps(params, ek2, m=bytes(range(64, 96)))
    assert decaps(params, dk2, c2) == K2


# ---------------------------------------------------------------------------
# NIST ACVP FIPS 203 KATs (downloaded from usnistgov/ACVP-Server,
# gen-val/json-files/ML-KEM-*-FIPS203/internalProjection.json).

NIST_DIR = Path(__file__).parent / "vectors" / "nist"
NIST_KEYGEN = NIST_DIR / "ML-KEM-keyGen-FIPS203.internalProjection.json"
NIST_ENCAP = NIST_DIR / "ML-KEM-encapDecap-FIPS203.internalProjection.json"
NIST_SETS = ("ML-KEM-512", "ML-KEM-768")


def _nist_tests(data, parameter_set, function):
    for g in data["testGroups"]:
        if g.get("parameterSet") != parameter_set:
            continue
        if function is not None and g.get("function") != function:
            continue
        for t in g["tests"]:
            yield t


def check_nist_keygen():
    data = json.loads(NIST_KEYGEN.read_text())
    for name in NIST_SETS:
        params = PARAMETER_SETS[name]
        for t in _nist_tests(data, name, None):
            ek, dk = keygen_internal(params, bytes.fromhex(t["d"]),
                                     bytes.fromhex(t["z"]))
            assert ek == bytes.fromhex(t["ek"]), f"keyGen ek tcId {t['tcId']}"
            assert dk == bytes.fromhex(t["dk"]), f"keyGen dk tcId {t['tcId']}"


def check_nist_encaps():
    data = json.loads(NIST_ENCAP.read_text())
    for name in NIST_SETS:
        params = PARAMETER_SETS[name]
        for t in _nist_tests(data, name, "encapsulation"):
            K, c = encaps_internal(params, bytes.fromhex(t["ek"]),
                                   bytes.fromhex(t["m"]))
            assert c == bytes.fromhex(t["c"]), f"encaps c tcId {t['tcId']}"
            assert K == bytes.fromhex(t["k"]), f"encaps K tcId {t['tcId']}"


def check_nist_decaps():
    data = json.loads(NIST_ENCAP.read_text())
    for name in NIST_SETS:
        params = PARAMETER_SETS[name]
        for t in _nist_tests(data, name, "decapsulation"):
            tr = {}
            K = decaps_internal(params, bytes.fromhex(t["dk"]),
                                bytes.fromhex(t["c"]), trace=tr)
            assert K == bytes.fromhex(t["k"]), f"decaps K tcId {t['tcId']}"
            assert tr["rejected"] == (not t["testPassed"]), \
                f"decaps reject flag tcId {t['tcId']} ({t.get('reason')})"


def check_nist_key_checks():
    data = json.loads(NIST_ENCAP.read_text())
    for name in NIST_SETS:
        params = PARAMETER_SETS[name]
        for t in _nist_tests(data, name, "encapsulationKeyCheck"):
            try:
                check_encaps_key(params, bytes.fromhex(t["ek"]))
                passed = True
            except ValueError:
                passed = False
            assert passed == t["testPassed"], \
                f"encapKeyCheck tcId {t['tcId']} ({t.get('reason')})"
        for t in _nist_tests(data, name, "decapsulationKeyCheck"):
            try:
                check_decaps_key(params, bytes.fromhex(t["dk"]))
                passed = True
            except ValueError:
                passed = False
            assert passed == t["testPassed"], \
                f"decapKeyCheck tcId {t['tcId']} ({t.get('reason')})"


CHECKS = [
    ("Appendix A zeta table (128 values)", check_appendix_zetas),
    ("Appendix A gamma table (128 values)", check_appendix_gammas),
    ("FIPS p.21 little-endian example (11010001 = 139)", check_byte_example),
    ("BitsToBytes / BytesToBits round-trip", check_bits_roundtrip),
    ("ByteEncode_d / ByteDecode_d round-trip (d = 1..12)", check_byte_codec),
    ("Compress_d(Decompress_d(y)) = y for d < 12 (all y)", check_compress_property),
    ("Decompress_1(1) = 1665 (message encoding value)", check_delta),
    ("hash wrappers: lengths + XOF stream", check_hashes),
    ("NTT round-trip: NTT^-1(NTT(f)) = f", check_ntt_roundtrip),
    ("MultiplyNTTs = schoolbook product in Rq", check_multiply_ntts),
    ("SampleNTT: length, range, reference match", check_sample_ntt),
    ("SamplePolyCBD: hand-checked values + range", check_sample_cbd),
    ("K-PKE KeyGen/Encrypt/Decrypt round-trip (512, 768)", check_kpke_roundtrip),
    ("KEM round-trip + implicit reject (512, 768)", check_kem_roundtrip),
    ("KEM input checks (ek length/modulus, dk hash, ct length)",
     check_kem_input_checks),
    ("KEM public API (randomness path) round-trip", check_kem_public_api),
    ("NIST ACVP KAT: keyGen (512, 768)", check_nist_keygen),
    ("NIST ACVP KAT: encapsulation (512, 768)", check_nist_encaps),
    ("NIST ACVP KAT: decapsulation incl. implicit reject (512, 768)",
     check_nist_decaps),
    ("NIST ACVP KAT: encapsulation/decapsulation key checks (512, 768)",
     check_nist_key_checks),
]


def main():
    print("FIPS 203 model self-test (slices 1-4: full ML-KEM + NIST KATs)")
    print("=" * 42)
    failures = 0
    for name, fn in CHECKS:
        try:
            fn()
            print(f"[PASS] {name}")
        except AssertionError as exc:
            failures += 1
            print(f"[FAIL] {name}  -- {exc}")
    print()
    print(f"{len(CHECKS) - failures}/{len(CHECKS)} checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
