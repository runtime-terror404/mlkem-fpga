"""
export.py -- turn a golden vector JSON into $readmemh-friendly .hex files.

Usage (from the repository root):

    python3 -m mlkem.export mlkem/vectors/golden/ML-KEM-512/case_00.json
    python3 -m mlkem.export case.json --out DIR
    python3 -m mlkem.export case.json --only ek c s_hat t_hat

For one case JSON it writes, into <json dir>/<case>_hex/ by default:

    byte fields  ->  <name>.hex   one byte per line        (2 hex digits)
    poly fields  ->  <name>.hex   one coefficient per line (3 hex digits)

  Example testbench use:
      $readmemh("ek.hex",    ek_mem);   // reg [7:0]  ek_mem    [0:799]
      $readmemh("s_hat.hex", s_mem);    // reg [11:0] s_mem     [0:511]

Polynomial layout (the JSON stores polynomials as hex of ByteEncode12(poly)):

    single polynomial field (e2, mu, v, w) : 256 lines
    vector field (s, e, s_hat, ...)        : poly 0, then poly 1, ... (k*256 lines)
    matrix field A_hat                     : row-major, k*k*256 lines
      A_hat[0][0], A_hat[0][1], ..., A_hat[k-1][k-1]

Values are the canonical coefficients 0..q-1 (q = 3329 fits in 12 bits).
"""

import argparse
import json
from pathlib import Path

from .vectors import poly_from_hex

BYTE_FIELDS = [
    (None, ["d", "z", "m"]),
    ("keygen", ["ek", "dk", "rho", "sigma"]),
    ("encaps", ["K", "c", "r", "c1", "c2"]),
    ("decaps", ["c_input", "m_prime", "c_prime", "K_bar", "K_g", "K_out"]),
]
POLY_VECTOR_FIELDS = [
    ("keygen", ["s", "e", "s_hat", "e_hat", "t_hat"]),
    ("encaps", ["y", "e1", "y_hat", "u"]),
]
POLY_SINGLE_FIELDS = [
    ("encaps", ["e2", "mu", "v"]),
    ("decaps", ["w"]),
]
POLY_MATRIX_FIELDS = [
    ("keygen", ["A_hat"]),
]


def _write_bytes(path, hex_str):
    data = bytes.fromhex(hex_str)
    path.write_text("\n".join(f"{b:02x}" for b in data) + "\n")
    return len(data)


def _write_polys(path, poly_hex_list):
    lines = []
    for ph in poly_hex_list:
        lines.extend(f"{c:03x}" for c in poly_from_hex(ph))
    path.write_text("\n".join(lines) + "\n")
    return len(lines)


def export_case(case_path, out_dir=None, only=None):
    """Write .hex files for one golden case. Returns (out_dir, [(file, count, kind)])."""
    case_path = Path(case_path)
    data = json.loads(case_path.read_text())
    out_dir = Path(out_dir) if out_dir else \
        case_path.parent / (case_path.stem + "_hex")
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []

    def keep(name):
        return only is None or name in only

    for section, names in BYTE_FIELDS:
        src = data if section is None else data[section]
        for name in names:
            if keep(name) and name in src:
                n = _write_bytes(out_dir / f"{name}.hex", src[name])
                written.append((f"{name}.hex", n, "bytes"))

    for section, names in POLY_VECTOR_FIELDS:
        for name in names:
            if keep(name) and name in data[section]:
                n = _write_polys(out_dir / f"{name}.hex", data[section][name])
                written.append((f"{name}.hex", n, "coeffs"))

    for section, names in POLY_SINGLE_FIELDS:
        for name in names:
            if keep(name) and name in data[section]:
                n = _write_polys(out_dir / f"{name}.hex", [data[section][name]])
                written.append((f"{name}.hex", n, "coeffs"))

    for section, names in POLY_MATRIX_FIELDS:
        for name in names:
            if keep(name) and name in data[section]:
                flat = [p for row in data[section][name] for p in row]
                n = _write_polys(out_dir / f"{name}.hex", flat)
                written.append((f"{name}.hex", n, "coeffs"))

    return out_dir, written


def main():
    parser = argparse.ArgumentParser(
        description="Export a golden vector JSON as $readmemh-friendly .hex files.")
    parser.add_argument("case", type=Path, help="path to a case JSON")
    parser.add_argument("--out", type=Path, default=None,
                        help="output dir (default: <json dir>/<case>_hex/)")
    parser.add_argument("--only", nargs="+", default=None, metavar="FIELD",
                        help="export only these field names")
    args = parser.parse_args()

    out_dir, written = export_case(args.case, args.out, args.only)
    print(f"wrote {len(written)} .hex files to {out_dir}")
    for fname, n, kind in written:
        print(f"  {fname:14s} {n:6d} {kind}")


if __name__ == "__main__":
    main()
