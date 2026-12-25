# mlkem-fpga

Python golden model, golden vectors, and a `.hex` exporter for an FPGA
implementation of ML-KEM ([FIPS 203](https://doi.org/10.6028/NIST.FIPS.203),
August 2024). The Verilog RTL will live in `verilog/` once it starts.

![From reference model to RTL testbench](mlkem/assets/pipeline.svg)

## Layout

```
mlkem/            FIPS 203 reference model (params, hashes, conv, ntt, sample, kpke, kem)
  assets/         SVG diagrams used in mlkem/README.md
  vectors/        NIST ACVP files and generated golden vectors
  selftest.py     20 checks, including the NIST ACVP KATs for ML-KEM-512 and ML-KEM-768
  export.py       golden JSON -> .hex files for $readmemh
  demo.py         flag-based ML-KEM + AES-256-GCM demo
requirements.txt  third-party packages for the demo and extras
verilog/          planned RTL and testbench
```

See [`mlkem/README.md`](mlkem/README.md) for the algorithm map, diagrams, and
commands. [`mlkem/vectors/README.md`](mlkem/vectors/README.md) covers the
vector format and `.hex` layouts.

## Setup

Python 3.10 or newer. The model uses only the standard library. `demo.py`
needs `cryptography`; the extras branch also uses `numpy` and `matplotlib`.

```bash
uv venv .venv                 # fresh clone only
source .venv/bin/activate     # deactivate to leave
uv pip install -r requirements.txt
```

With plain pip: `python3 -m venv .venv`, activate it, then
`pip install -r requirements.txt`. `.venv/` is gitignored.

## Quick start

Run from the repository root with the venv active.

```bash
python3 -m mlkem.selftest                                              # 20/20 checks
python3 -m mlkem.vectors                                               # ML-KEM-512 golden vectors
python3 -m mlkem.export mlkem/vectors/golden/ML-KEM-512/case_00.json   # .hex files
python3 -m mlkem.demo all                                              # full demo chain
```

## Branches

- `main`: ML-KEM model, vectors, export, demo, and diagrams.
- `extras`: teaching material, with a README in each folder:
  - `toy_lwe/`: a q=17 toy LWE scheme for working the equations by hand.
  - `lattice/`: matplotlib animations on lattice bases, LWE noise, dimension
    growth, and rounding vs search.

Run `git switch extras` to get these files.

## Status

- [x] FIPS 203 reference model checked against NIST ACVP KATs for ML-KEM-512 and ML-KEM-768
- [x] Golden vectors for ML-KEM-512 and `$readmemh` `.hex` export
- [x] Flag-based KEM + AES-256-GCM demo
- [ ] `verilog/` RTL
- [ ] Host-FPGA transport (UART or USB); interface not decided yet

## References

- [FIPS 203: Module-Lattice-Based Key-Encapsulation Mechanism Standard](https://doi.org/10.6028/NIST.FIPS.203) (NIST, August 2024)

## Authors

- [Dibyendu Maity](https://github.com/runtime-terror404)
- [Paridhi Bhardwaj](https://github.com/Paridhi-Bhardwaj)
