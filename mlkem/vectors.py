"""
vectors.py -- golden test-vector generator for the FIPS 203 model.

Run from the python/ directory:

    python3 -m mlkem.vectors                      # ML-KEM-512: 10 cases + 2 edge cases
    python3 -m mlkem.vectors --params ML-KEM-768
    python3 -m mlkem.vectors --count 3 --out /tmp/vec

Each normal case runs the deterministic internal algorithms
ML-KEM.KeyGen_internal (Algorithm 16), ML-KEM.Encaps_internal (Algorithm 17)
and ML-KEM.Decaps_internal (Algorithm 18) with every intermediate captured,
and writes one JSON file.  Two edge cases are added:

    edge_zero_message.json      m = 32 zero bytes (otherwise a normal case)
    edge_implicit_reject.json   decapsulation of a corrupted ciphertext:
                                the expected output is the implicit-reject
                                key K_bar = J(z || c_bad), not K

Encoding used inside the JSON (see vectors/README.md):
    * byte strings -> lowercase hex
    * polynomials  -> hex of ByteEncode12(poly)   (12-bit packing, Alg 5)
    * seeds for case n: SHA-256 of "ml-kem-golden:<set>:<n>:d|z|m"
"""

import argparse
import hashlib
import json
from pathlib import Path

from .params import PARAMETER_SETS
from .conv import byte_encode, byte_decode
from .kem import keygen_internal, encaps_internal, decaps_internal

HERE = Path(__file__).parent
DEFAULT_OUT_ROOT = HERE / "vectors" / "golden"


def poly_to_hex(poly):
    """256 coefficients (0..q-1) -> hex string of ByteEncode12(poly)."""
    return byte_encode(12, poly).hex()


def poly_from_hex(s):
    """Inverse of poly_to_hex: hex string -> 256 coefficients."""
    return byte_decode(12, bytes.fromhex(s))


def _seed(label):
    return hashlib.sha256(label.encode()).digest()


def _poly_vec(polys):
    return [poly_to_hex(p) for p in polys]


def _poly_mat(mat):
    return [[poly_to_hex(p) for p in row] for row in mat]


def build_case(params, case, kind="normal"):
    """Run one deterministic KEM trace and return the JSON-ready dict."""
    d = _seed(f"ml-kem-golden:{params.name}:{case}:d")
    z = _seed(f"ml-kem-golden:{params.name}:{case}:z")
    m = _seed(f"ml-kem-golden:{params.name}:{case}:m")
    if kind == "zero_message":
        m = bytes(32)

    tr_gen = {}
    ek, dk = keygen_internal(params, d, z, trace=tr_gen)

    tr_enc = {}
    K, c = encaps_internal(params, ek, m, trace=tr_enc)

    c_input = c
    if kind == "implicit_reject":
        c_input = bytes([c[0] ^ 1]) + c[1:]       # flip the first bit

    tr_dec = {}
    K_out = decaps_internal(params, dk, c_input, trace=tr_dec)

    return {
        "parameter_set": params.name,
        "case": case,
        "kind": kind,
        "d": d.hex(), "z": z.hex(), "m": m.hex(),
        "keygen": {
            "ek": ek.hex(), "dk": dk.hex(),
            "rho": tr_gen["rho"].hex(), "sigma": tr_gen["sigma"].hex(),
            "A_hat": _poly_mat(tr_gen["A_hat"]),
            "s": _poly_vec(tr_gen["s"]), "e": _poly_vec(tr_gen["e"]),
            "s_hat": _poly_vec(tr_gen["s_hat"]),
            "e_hat": _poly_vec(tr_gen["e_hat"]),
            "t_hat": _poly_vec(tr_gen["t_hat"]),
        },
        "encaps": {
            "K": K.hex(), "c": c.hex(), "r": tr_enc["r"].hex(),
            "y": _poly_vec(tr_enc["y"]), "e1": _poly_vec(tr_enc["e1"]),
            "e2": poly_to_hex(tr_enc["e2"]),
            "y_hat": _poly_vec(tr_enc["y_hat"]),
            "u": _poly_vec(tr_enc["u"]),
            "mu": poly_to_hex(tr_enc["mu"]),
            "v": poly_to_hex(tr_enc["v"]),
            "c1": tr_enc["c1"].hex(), "c2": tr_enc["c2"].hex(),
        },
        "decaps": {
            "c_input": c_input.hex(),
            "K_out": K_out.hex(),
            "rejected": tr_dec["rejected"],
            "m_prime": tr_dec["m_prime"].hex(),
            "w": poly_to_hex(tr_dec["w"]),
            "c_prime": tr_dec["c_prime"].hex(),
            "K_bar": tr_dec["K_bar"].hex(),
            "K_g": tr_dec["K_g"].hex(),
        },
    }


def write_case(out_dir, filename, case_obj):
    path = out_dir / filename
    path.write_text(json.dumps(case_obj, indent=1) + "\n")
    return path


def generate(params, count=10, out_dir=None):
    out_dir = Path(out_dir) if out_dir else DEFAULT_OUT_ROOT / params.name
    out_dir.mkdir(parents=True, exist_ok=True)
    files = []
    for case in range(count):
        obj = build_case(params, case, "normal")
        files.append(write_case(out_dir, f"case_{case:02d}.json", obj))
    obj = build_case(params, 0, "zero_message")
    files.append(write_case(out_dir, "edge_zero_message.json", obj))
    obj = build_case(params, 0, "implicit_reject")
    files.append(write_case(out_dir, "edge_implicit_reject.json", obj))
    manifest = {
        "parameter_set": params.name,
        "count": count,
        "kind": "golden checkpoints from ML-KEM internal algorithms 16-18",
        "files": [f.name for f in files],
    }
    write_case(out_dir, "manifest.json", manifest)
    return out_dir, files


def main():
    parser = argparse.ArgumentParser(
        description="Generate golden ML-KEM test vectors (Algorithms 16-18).")
    parser.add_argument("--params", default="ML-KEM-512",
                        choices=sorted(PARAMETER_SETS))
    parser.add_argument("--count", type=int, default=10)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    params = PARAMETER_SETS[args.params]
    out_dir, files = generate(params, count=args.count, out_dir=args.out)
    print(f"wrote {len(files) + 1} files to {out_dir}")
    for f in files:
        print(" ", f.name)
    print("  manifest.json")


if __name__ == "__main__":
    main()
