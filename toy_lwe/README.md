# toy_lwe/

A small LWE public-key scheme with q = 17, Δ = 8, and k×k matrices. Each
file matches one step of the hand calculation.

![Toy LWE scheme and attacks](assets/toy-lwe-scheme.svg)

Without arguments, `keygen` uses the fixed example from the hand calculation:
A = [[2, 3], [4, 5]], s = [2, 1], e = [1, -1], y = [1, 1], e1 = [0, 1].
Encrypting `"A"` with those numbers reproduces the worked example.

## Files

| file | role |
|---|---|
| `lwe_utils.py` | Q = 17, DELTA = 8, base-17 ASCII alphabet, bit and text helpers |
| `alice_keygen.py` | `t = A·s + e (mod 17)`; public key `(A, t)`, private key `s` |
| `bob_encrypt.py` | `u = Aᵀ·y + e1`, `c = tᵀ·y`, `v = c + 8·m` (e2 is zeros); text -> ASCII -> bits |
| `alice_decrypt.py` | `w = v - sᵀ·u`; decodes each entry by circular distance to 0 or 8 |
| `main.py` | CLI (`keygen [k]`, `encrypt "text"`, `decrypt`) for the shared-mask scheme, writes `ciphertext.txt` |
| `main_2.py` | per-bit randomness R: `U = AᵀR + E1`, `c = tᵀR` per bit, `v = c + 8·m`; writes `ciphertext_2.txt` |
| `attacker.py` | `clever [1\|2]` and `bruteforce [1\|2]` attacks that use no private key |

## Usage

Requires numpy. Run from inside `toy_lwe/`:

```bash
python3 main.py keygen             # fixed k = 2 example
python3 main.py keygen 5           # random instance: A uniform mod 17, sparse +/-1 noise
python3 main.py encrypt "hello world!"
python3 main.py decrypt

python3 main_2.py encrypt "hello world!"   # per-bit randomness, same key files
python3 main_2.py decrypt
```

State is kept in `alice_public.json`, `alice_private.json`,
`ciphertext.txt`, and `ciphertext_2.txt`; all four are gitignored.
`main_2.py` reuses the keys produced by `main.py`, so run `main.py keygen`
first.

## Attacks

```bash
python3 attacker.py clever 1        # pair attack on v (shared mask)
python3 attacker.py bruteforce 1    # search y in 17^k from u = Aᵀy + e1
python3 attacker.py clever 2        # pair trick fails with per-bit masks
python3 attacker.py bruteforce 2    # recover s in 17^k from t = A·s + e
```

- Scheme 1 (`main.py`, one shared `y`): `v` holds only `c` and `c + 8`.
  `solve_c` finds `c` from those two symbols, and each entry then maps to a
  bit. The message is readable from the ciphertext alone. Brute force instead
  searches `y` over `17^k`.
- Scheme 2 (`main_2.py`, a fresh random vector per bit): `v` has many symbols
  and the pair trick fails. Brute force searches the key `s` over `17^k` and
  keeps the candidate that explains all blocks as small noise.
- All modes print elapsed time, so the growth with `k` can be measured
  (17^5 = 1,419,857 candidates). The chart in the diagram shows `17^k`
  passing the age-of-the-Universe line (about 4.4e26 checks at 1e9 checks per
  second) at `k = 22`.
