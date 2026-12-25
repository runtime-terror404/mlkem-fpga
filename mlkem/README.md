# mlkem/

Golden model of ML-KEM as specified in
[FIPS 203](https://doi.org/10.6028/NIST.FIPS.203) (August 2024). It is used to
check the arithmetic against the standard and to generate golden vectors for
the Verilog implementation. The model matches the NIST ACVP known-answer tests
for ML-KEM-512 and ML-KEM-768.

## How ML-KEM works

![ML-KEM key establishment](assets/kem-flow.svg)

ML-KEM is a key-encapsulation mechanism. Alice runs `KeyGen` and publishes the
encapsulation key `ek`; Bob runs `Encaps(ek)` to get a shared secret `K` and a
ciphertext `c`; Alice runs `Decaps(dk, c)` to recover the same secret `K'`.
Encrypting a message with `K` is a separate step; `demo.py` uses AES-256-GCM
for it.

## Package layout

![Layers of the mlkem package](assets/module-map.svg)

- Each FIPS 203 algorithm is one function with the same name. Its docstring
  quotes the standard's section, algorithm, and page.
- Polynomials are plain Python lists of integers and the loops are explicit.
  The model imports only `hashlib` from the standard library; `demo.py` also
  imports `cryptography`.
- The diagrams in `assets/` are SVG files used in this README.

## FIPS 203 to code map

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

## From model to RTL testbench

![From reference model to RTL testbench](assets/pipeline.svg)

`vectors.py` runs the deterministic internal algorithms with fixed seeds `d`,
`z`, and `m`, and writes every intermediate value to a JSON case. `export.py`
turns one case into `.hex` files for `$readmemh`. The JSON fields and `.hex`
layouts are documented in [`vectors/README.md`](vectors/README.md).

## Demo

![ML-KEM and AES-256-GCM demo flow](assets/demo-flow.svg)

`demo.py` runs the hybrid flow: ML-KEM gives both sides the same 32-byte key
(`K` and `K'`), then AES-256-GCM encrypts a text message with a 12-byte nonce
and a 16-byte tag. State is kept in `mlkem/demo_state/` between subcommands;
`--state-dir DIR` changes the location.

```bash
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

## Run

From the repository root:

```bash
python3 -m mlkem.selftest        # 20 checks, including NIST ACVP KATs (512, 768)
python3 -m mlkem.vectors         # ML-KEM-512 golden vectors
python3 -m mlkem.export mlkem/vectors/golden/ML-KEM-512/case_00.json   # .hex files
```

Status:

- [x] parameters, hashes, encoding, compression, NTT (`params.py`, `hashes.py`, `conv.py`, `ntt.py`)
- [x] sampling (`sample.py`: SampleNTT, SamplePolyCBD)
- [x] K-PKE (Algorithms 13-15, `kpke.py`)
- [x] ML-KEM (Algorithms 16-21, `kem.py`), golden vectors, NIST KAT comparison

## References

- [FIPS 203: Module-Lattice-Based Key-Encapsulation Mechanism Standard](https://doi.org/10.6028/NIST.FIPS.203) (NIST, August 2024). The KEM flow diagram follows section 3.1, Figure 1.
