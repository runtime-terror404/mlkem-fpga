# python/mlkem — FIPS 203 (ML-KEM) reference model

A readable, spec-faithful golden model of ML-KEM (FIPS 203, August 2024):
(1) check the math against the standard, (2) generate golden vectors for the
Verilog implementation.

Rules of this package:

- one FIPS 203 algorithm = one function with the same name; the standard's own
  wording (with section / algorithm / page reference) is quoted in the docstring
- plain Python lists of ints, explicit loops — no numpy; `hashlib` only
- reference texts: `../../notes.md` (study notes), `../../tmp/fips203.txt`
  (full pdftotext extraction of `NIST.FIPS.203.pdf`)

Status:

- [x] slice 1: `params.py`, `hashes.py`, `conv.py`, `ntt.py`, `selftest.py`
- [x] slice 2: `sample.py` (SampleNTT, SamplePolyCBD)
- [x] slice 3: `kpke.py` (Algorithms 13–15)
- [x] slice 4: `kem.py` (Algorithms 16–21), `vectors.py`, NIST KAT compare

## FIPS 203 → code map

| FIPS 203 | section / algorithm | function |
|---|---|---|
| n, q, ζ; Table 2 parameters | §2.3, §8 | `params.N`, `params.Q`, `params.ZETA`, `params.PARAMETER_SETS` |
| PRF_η | §4.1 (4.2)–(4.3) | `hashes.PRF(eta, s, b)` |
| H | §4.1 (4.4) | `hashes.H(s)` |
| J | §4.1 (4.4) | `hashes.J(s)` |
| G | §4.1 (4.5) | `hashes.G(c)` |
| XOF (SHAKE128 wrapper) | §4.1, Alg 2 | `hashes.XOF` |
| BitsToBytes | Alg 3 | `conv.bits_to_bytes(b)` |
| BytesToBits | Alg 4 | `conv.bytes_to_bits(B)` |
| ByteEncode_d | Alg 5 | `conv.byte_encode(d, F)` |
| ByteDecode_d | Alg 6 | `conv.byte_decode(d, B)` |
| Compress_d / Decompress_d | §4.2.1 (4.7)/(4.8) | `conv.compress(d, x)` / `conv.decompress(d, y)` |
| NTT | Alg 9 | `ntt.ntt(f)` |
| NTT⁻¹ | Alg 10 | `ntt.ntt_inv(f_hat)` |
| MultiplyNTTs | Alg 11 | `ntt.multiply_ntts(f_hat, g_hat)` |
| BaseCaseMultiply | Alg 12 | `ntt.base_case_multiply(a0, a1, b0, b1, gamma)` |
| SampleNTT | Alg 7 | `sample.sample_ntt(B)` |
| SamplePolyCBD_η | Alg 8 | `sample.sample_poly_cbd(eta, B)` |
| K-PKE.KeyGen | Alg 13 | `kpke.kpke_keygen(params, d)` |
| K-PKE.Encrypt | Alg 14 | `kpke.kpke_encrypt(params, ek, m, r)` |
| K-PKE.Decrypt | Alg 15 | `kpke.kpke_decrypt(params, dk, c)` |
| NTT-domain matrix/vector ops | §2.4.7 (2.12)–(2.14) | `kpke._mat_vec_mul`, `_mat_transpose_vec_mul`, `_vec_dot` |
| ML-KEM.KeyGen_internal | Alg 16 | `kem.keygen_internal(params, d, z)` |
| ML-KEM.Encaps_internal | Alg 17 | `kem.encaps_internal(params, ek, m)` |
| ML-KEM.Decaps_internal | Alg 18 | `kem.decaps_internal(params, dk, c)` |
| ML-KEM.KeyGen | Alg 19 | `kem.keygen(params)` |
| ML-KEM.Encaps | Alg 20 | `kem.encaps(params, ek)` |
| ML-KEM.Decaps | Alg 21 | `kem.decaps(params, dk, c)` |
| Input checks | §7.2 / §7.3 | `kem.check_encaps_key`, `kem.check_decaps_key`, `kem.check_decaps_input` |
| Golden vectors | — | `vectors.py`, `vectors/README.md` |
| ζ / γ tables | Appendix A | `ntt.ZETAS` / `ntt.GAMMAS` |

## Run

```bash
cd python
python3 -m mlkem.selftest        # 20 checks incl. NIST ACVP KAT (512, 768)
python3 -m mlkem.vectors         # golden vectors -> mlkem/vectors/golden/ML-KEM-512/
python3 -m mlkem.export mlkem/vectors/golden/ML-KEM-512/case_00.json  # -> .hex for $readmemh

# flag-based demo: one subcommand per step, state in mlkem/demo_state/
python3 -m mlkem.demo keygen
python3 -m mlkem.demo encaps
python3 -m mlkem.demo encrypt "hello world"
python3 -m mlkem.demo decaps
python3 -m mlkem.demo decrypt
python3 -m mlkem.demo tamper       # implicit reject on a corrupted ciphertext
python3 -m mlkem.demo security     # why brute force is hopeless
python3 -m mlkem.demo status       # what has been done so far
python3 -m mlkem.demo reset        # clear demo_state/
python3 -m mlkem.demo all          # run the whole chain
# flags: --verbose, --state-dir DIR, --params ML-KEM-768 (at keygen/all)
```
