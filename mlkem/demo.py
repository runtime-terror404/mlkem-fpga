"""
demo.py -- flag-based ML-KEM demo: one subcommand per step (FIPS 203 + AES-GCM).

Run from the python/ directory (venv with `cryptography` installed):

    python3 -m mlkem.demo keygen                  # Alice: ek, dk      (Alg 19->16->13)
    python3 -m mlkem.demo encaps                  # Bob:   K, c        (Alg 20->17->14)
    python3 -m mlkem.demo encrypt "hello world"   # Bob:   AES-256-GCM with K
    python3 -m mlkem.demo decaps                  # Alice: K' from c   (Alg 21->18->15)
    python3 -m mlkem.demo decrypt                 # Alice: AES-256-GCM with K'
    python3 -m mlkem.demo tamper                  # implicit-reject check
    python3 -m mlkem.demo security                # why brute force is hopeless
    python3 -m mlkem.demo status                  # what has been done so far
    python3 -m mlkem.demo reset                   # clear demo_state/
    python3 -m mlkem.demo all                     # run the whole chain

Each step saves its outputs in mlkem/demo_state/ as hex text files, so the
steps can be shown one at a time; commands check that their inputs exist.

Flags (before or after the command):
    --verbose        also print internal values (H(ek), m, r, m', c', ...)
    --state-dir DIR  use another state folder
    --params NAME    at `keygen`/`all`: ML-KEM-512 (default) or ML-KEM-768;
                     later commands read the parameter set from params.txt

The ML-KEM part is the FIPS 203 model in this package (KAT-verified against
NIST); the data-encryption step is AES-256-GCM from the `cryptography`
library (key = the 32-byte shared secret K, fresh 12-byte nonce).
"""

import argparse
import math
import secrets
from pathlib import Path

from .params import PARAMETER_SETS
from .hashes import H, G
from . import kem

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.exceptions import InvalidTag
except ImportError:          # only the AES-GCM steps need it
    AESGCM = None
    InvalidTag = Exception

HERE = Path(__file__).parent
DEFAULT_STATE = HERE / "demo_state"


# ---------------------------------------------------------------------------
# state helpers: hex text files in demo_state/

def _save_hex(state, name, data):
    (state / f"{name}.hex").write_text(data.hex() + "\n")


def _load_hex(state, name):
    return bytes.fromhex((state / f"{name}.hex").read_text().strip())


def _load_params(state):
    name = "ML-KEM-512"
    if (state / "params.txt").exists():
        name = (state / "params.txt").read_text().strip()
    return PARAMETER_SETS[name]


def _need(state, names, hint):
    missing = [n for n in names if not (state / n).exists()]
    if missing:
        print(f"missing state file(s): {', '.join(missing)}")
        print(f"  -> {hint}")
        raise SystemExit(1)


def _need_aes():
    if AESGCM is None:
        print("the `cryptography` package is required for the AES-GCM steps")
        print("  install it in the venv:  uv pip install cryptography")
        raise SystemExit(1)


def _banner(step, title, ref):
    print("=" * 70)
    print(f"STEP {step} -- {title}")
    print(f"           [{ref}]")
    print("=" * 70)


def _sci(x):
    e = int(math.floor(math.log10(x)))
    return f"{x / 10 ** e:.1f} x 10^{e}"


# ---------------------------------------------------------------------------
# the five steps (story order) + extras

def _do_keygen(state, params, verbose):
    state.mkdir(parents=True, exist_ok=True)
    ek, dk = kem.keygen(params)
    _save_hex(state, "ek", ek)
    _save_hex(state, "dk", dk)
    (state / "params.txt").write_text(params.name + "\n")

    k = params.k
    _banner("1/5", "ALICE -- ML-KEM.KeyGen()", "FIPS 203 Alg 19 -> 16 -> 13")
    print(f"  parameter set : {params.name}  (k={k}, eta1={params.eta1}, "
          f"eta2={params.eta2}, du={params.du}, dv={params.dv})")
    print(f"  ek  encapsulation key (public)  : {len(ek)} B  ->  ek.hex")
    print(f"  dk  decapsulation key (private) : {len(dk)} B  ->  dk.hex")
    print(f"  dk layout: dk_PKE ({384 * k} B) || ek ({384 * k + 32} B) "
          f"|| H(ek) (32 B) || z (32 B)")
    if verbose:
        print(f"  ek[:16] = {ek[:16].hex()}...")
        print(f"  H(ek)   = {H(ek).hex()}")
        print(f"  z       = {dk[-32:].hex()}")
    print()
    print("  next: python3 -m mlkem.demo encaps")


def _do_encaps(state, verbose):
    _need(state, ["ek.hex", "params.txt"],
          "run `python3 -m mlkem.demo keygen` first")
    params = _load_params(state)
    ek = _load_hex(state, "ek")
    kem.check_encaps_key(params, ek)        # = the check inside ML-KEM.Encaps
    m = secrets.token_bytes(32)
    tr = {}
    K, c = kem.encaps_internal(params, ek, m, trace=tr)
    _save_hex(state, "K_bob", K)
    _save_hex(state, "c", c)

    _banner("2/5", "BOB -- ML-KEM.Encaps(ek)", "FIPS 203 Alg 20 -> 17 -> 14")
    print(f"  K  shared secret (32 B)  ->  K_bob.hex")
    print(f"     K = {K.hex()}")
    print(f"  c  ciphertext ({len(c)} B)  ->  c.hex")
    print(f"     c[:16] = {c[:16].hex()}...")
    if verbose:
        print(f"  random m (32 B) = {m.hex()}")
        print(f"  H(ek)           = {H(ek).hex()}")
        print("  (K, r) = G(m || H(ek))")
        print(f"  r = {tr['r'].hex()}")
    print()
    print('  next: python3 -m mlkem.demo encrypt "hello world"')


def _do_encrypt(state, message, verbose):
    _need(state, ["K_bob.hex"], "run `python3 -m mlkem.demo encaps` first")
    _need_aes()
    K = _load_hex(state, "K_bob")
    msg = message.encode()
    nonce = secrets.token_bytes(12)
    aes_ct = AESGCM(K).encrypt(nonce, msg, None)
    _save_hex(state, "nonce", nonce)
    _save_hex(state, "aes_ct", aes_ct)
    (state / "message.txt").write_text(message)

    _banner("3/5", "BOB -- AES-256-GCM with the shared secret K",
            "cryptography: AESGCM")
    print(f"  plaintext        = {msg!r}  ({len(msg)} B)")
    print("  key              = K (32 B -> AES-256)")
    print(f"  nonce (12 B)     = {nonce.hex()}")
    print(f"  ciphertext+tag ({len(aes_ct)} B) = {aes_ct.hex()}")
    print("  -> saved nonce.hex, aes_ct.hex, message.txt")
    if verbose:
        print(f"  key hex          = {K.hex()}")
    print()
    print("  next: python3 -m mlkem.demo decaps")


def _do_decaps(state, verbose):
    _need(state, ["dk.hex", "c.hex", "params.txt"],
          "run keygen and encaps first")
    params = _load_params(state)
    dk = _load_hex(state, "dk")
    c = _load_hex(state, "c")
    kem.check_decaps_input(params, dk, c)   # = the check inside ML-KEM.Decaps
    tr = {}
    K2 = kem.decaps_internal(params, dk, c, trace=tr)
    _save_hex(state, "K_alice", K2)

    _banner("4/5", "ALICE -- ML-KEM.Decaps(dk, c)", "FIPS 203 Alg 21 -> 18 -> 15")
    print(f"  re-encrypt check: c' == c  ->  "
          f"{'REJECT' if tr['rejected'] else 'accept'}")
    print(f"     rejected flag: {tr['rejected']}")
    print(f"  K' shared secret (32 B)  ->  K_alice.hex")
    print(f"     K' = {K2.hex()}")
    if (state / "K_bob.hex").exists():
        K_bob = _load_hex(state, "K_bob")
        print(f"  K' == Bob's K : {K2 == K_bob}")
    if verbose:
        print(f"  m'     = {tr['m_prime'].hex()}")
        print(f"  r'     = {tr['r_prime'].hex()}")
        print(f"  K_bar  = J(z || c) = {tr['K_bar'].hex()}")
        print(f"  c'[:16] = {tr['c_prime'][:16].hex()}...")
    print()
    print("  next: python3 -m mlkem.demo decrypt")


def _do_decrypt(state, verbose):
    _need(state, ["K_alice.hex", "nonce.hex", "aes_ct.hex", "message.txt"],
          "run encrypt and decaps first")
    _need_aes()
    K = _load_hex(state, "K_alice")
    nonce = _load_hex(state, "nonce")
    aes_ct = _load_hex(state, "aes_ct")
    original = (state / "message.txt").read_text().encode()

    _banner("5/5", "ALICE -- AES-256-GCM decrypt", "cryptography: AESGCM")
    try:
        pt = AESGCM(K).decrypt(nonce, aes_ct, None)
    except InvalidTag:
        print("  AES-GCM decrypt FAILED: InvalidTag (wrong key or tampered data)")
        raise SystemExit(1)
    print(f"  plaintext = {pt!r}")
    print(f"  matches original message: {pt == original}")
    (state / "plaintext.txt").write_bytes(pt)
    if verbose:
        print(f"  key hex   = {K.hex()}")
        print(f"  nonce     = {nonce.hex()}")
    print()
    print("  done.  try: python3 -m mlkem.demo tamper | security | status")


def _do_tamper(state, verbose):
    _need(state, ["dk.hex", "c.hex", "params.txt"],
          "run keygen and encaps first")
    params = _load_params(state)
    dk = _load_hex(state, "dk")
    c = _load_hex(state, "c")
    c_bad = bytes([c[0] ^ 1]) + c[1:]          # flip 1 bit of the ciphertext
    kem.check_decaps_input(params, dk, c_bad)
    tr = {}
    K_bad = kem.decaps_internal(params, dk, c_bad, trace=tr)

    _banner("TAMPER", "Implicit rejection -- Decaps on a corrupted ciphertext",
            "FIPS 203 Alg 18, lines 9-11")
    print(f"  true  c  first byte : {c[0]:02x}")
    print(f"  bad   c  first byte : {c_bad[0]:02x}   (1 bit flipped)")
    print(f"  rejected flag       : {tr['rejected']}")
    print(f"  K_bad = J(z || c_bad) = {K_bad.hex()}")
    print(f"  K_bad == K_bar (traced): {K_bad == tr['K_bar']}")
    if (state / "K_bob.hex").exists():
        K_bob = _load_hex(state, "K_bob")
        print(f"  K_bad == K_bob      : {K_bad == K_bob}   (expected False)")
    if (state / "nonce.hex").exists() and (state / "aes_ct.hex").exists():
        _need_aes()
        nonce = _load_hex(state, "nonce")
        aes_ct = _load_hex(state, "aes_ct")
        try:
            AESGCM(K_bad).decrypt(nonce, aes_ct, None)
            print("  AES-GCM decrypt with K_bad: unexpectedly succeeded")
        except InvalidTag:
            print("  AES-GCM decrypt with K_bad -> InvalidTag (cannot decrypt)")
    print()
    print("  next: python3 -m mlkem.demo security")


def _do_security(state, verbose):
    params = _load_params(state)
    k, eta = params.k, params.eta1
    coeffs = 256 * k
    base = 2 * eta + 1
    log10_c = coeffs * math.log10(base)
    exp = int(log10_c)
    mant = 10 ** (log10_c - exp)

    atoms = 1e80
    age_s = 13.8e9 * 3.15576e7            # 13.8 Gyr in seconds
    total = atoms * 1e9 * age_s           # 1e9 checks/s per atom, since Big Bang
    ratio = log10_c - math.log10(total)

    print("=" * 70)
    print("SECURITY PANEL -- why brute force is hopeless")
    print("=" * 70)
    print(f"  parameter set : {params.name}   (k={k}, eta1={eta})")
    print("  naive attack  : try every possible secret s")
    print(f"  s has 256*k = {coeffs} coefficients, each in [-{eta}, {eta}]")
    print(f"  candidates    = (2*{eta}+1)^{coeffs} = {base}^{coeffs}"
          f"  ~  {mant:.1f} x 10^{exp}")
    print()
    print("  reference points:")
    print("    atoms in the observable universe   ~ 10^80")
    print("    age of the universe                ~ 13.8 Gyr ~ 4.4 x 10^17 s")
    print("    if EVERY ATOM did 10^9 checks/s since the Big Bang:")
    print(f"        10^80 x 10^9 x 4.4x10^17 = {_sci(total)} checks total")
    print(f"        -> still ~10^{ratio:.0f} x too few")
    print()
    category = {
        "ML-KEM-512": "1 (comparable to AES-128 key search)",
        "ML-KEM-768": "3 (comparable to AES-192 key search)",
        "ML-KEM-1024": "5 (comparable to AES-256 key search)",
    }[params.name]
    print("  brute force is not even the best attack: lattice reduction /")
    print(f"  sieving (BKZ) does far better.  NIST puts {params.name} at")
    print(f"  security category {category}; security rests")
    print("  on Module-LWE being hard.  Ciphertext tampering is handled by")
    print("  implicit reject -- see: python3 -m mlkem.demo tamper")
    print()


def _do_status(state, verbose):
    print(f"demo state: {state}")
    if not state.exists():
        print("  (no state yet -- run: python3 -m mlkem.demo keygen)")
        return
    steps = [
        ("keygen", ["ek.hex", "dk.hex"]),
        ("encaps", ["c.hex", "K_bob.hex"]),
        ("encrypt", ["nonce.hex", "aes_ct.hex", "message.txt"]),
        ("decaps", ["K_alice.hex"]),
        ("decrypt", ["plaintext.txt"]),
    ]
    next_cmd = None
    for name, files in steps:
        done = all((state / f).exists() for f in files)
        print(f"  [{'x' if done else ' '}] {name}")
        if not done and next_cmd is None:
            next_cmd = name
    if (state / "params.txt").exists():
        print(f"  params: {(state / 'params.txt').read_text().strip()}")
    if next_cmd:
        hint = {"keygen": "keygen", "encaps": "encaps",
                "encrypt": 'encrypt "hello world"', "decaps": "decaps",
                "decrypt": "decrypt"}[next_cmd]
        print(f"  next: python3 -m mlkem.demo {hint}")
    else:
        print("  all core steps done.  try: tamper | security | reset")


def _do_reset(state):
    names = ["ek.hex", "dk.hex", "params.txt", "K_bob.hex", "c.hex",
             "nonce.hex", "aes_ct.hex", "message.txt", "K_alice.hex",
             "plaintext.txt"]
    removed = 0
    for n in names:
        p = state / n
        if p.exists():
            p.unlink()
            print(f"  removed {n}")
            removed += 1
    if removed == 0:
        print("  nothing to remove")


# ---------------------------------------------------------------------------
# CLI

def _build_parser():
    parser = argparse.ArgumentParser(
        prog="python3 -m mlkem.demo",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--verbose", action="store_true",
                        help="also print internal values")
    parser.add_argument("--state-dir", type=Path, default=None,
                        help="state folder (default: mlkem/demo_state/)")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--verbose", action="store_true",
                        default=argparse.SUPPRESS)
    common.add_argument("--state-dir", type=Path,
                        default=argparse.SUPPRESS)

    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("keygen", parents=[common],
                       help="Alice's key pair (Alg 19 -> 16 -> 13)")
    p.add_argument("--params", choices=sorted(PARAMETER_SETS),
                   default="ML-KEM-512")
    sub.add_parser("encaps", parents=[common],
                   help="Bob: shared secret K + ciphertext c (Alg 20 -> 17 -> 14)")
    p = sub.add_parser("encrypt", parents=[common],
                       help="Bob: AES-256-GCM encrypt a message with K")
    p.add_argument("message", nargs="?", default="hello world")
    sub.add_parser("decaps", parents=[common],
                   help="Alice: recover K' from c (Alg 21 -> 18 -> 15)")
    sub.add_parser("decrypt", parents=[common],
                   help="Alice: AES-256-GCM decrypt with K'")
    sub.add_parser("tamper", parents=[common],
                   help="flip a bit of c -> implicit reject")
    sub.add_parser("security", parents=[common],
                   help="why brute force is hopeless")
    sub.add_parser("status", parents=[common],
                   help="what has been done so far")
    sub.add_parser("reset", parents=[common], help="clear demo_state/")
    p = sub.add_parser("all", parents=[common],
                       help="run the whole chain (keygen -> security)")
    p.add_argument("--params", choices=sorted(PARAMETER_SETS),
                   default="ML-KEM-512")
    p.add_argument("message", nargs="?", default="hello world")
    return parser


def main(argv=None):
    args = _build_parser().parse_args(argv)
    state = Path(args.state_dir) if getattr(args, "state_dir", None) else DEFAULT_STATE
    verbose = getattr(args, "verbose", False)
    cmd = args.cmd

    if cmd == "keygen":
        _do_keygen(state, PARAMETER_SETS[args.params], verbose)
    elif cmd == "encaps":
        _do_encaps(state, verbose)
    elif cmd == "encrypt":
        _do_encrypt(state, args.message, verbose)
    elif cmd == "decaps":
        _do_decaps(state, verbose)
    elif cmd == "decrypt":
        _do_decrypt(state, verbose)
    elif cmd == "tamper":
        _do_tamper(state, verbose)
    elif cmd == "security":
        _do_security(state, verbose)
    elif cmd == "status":
        _do_status(state, verbose)
    elif cmd == "reset":
        _do_reset(state)
    elif cmd == "all":
        params = PARAMETER_SETS[args.params]
        _do_keygen(state, params, verbose)
        print()
        _do_encaps(state, verbose)
        print()
        _do_encrypt(state, args.message, verbose)
        print()
        _do_decaps(state, verbose)
        print()
        _do_decrypt(state, verbose)
        print()
        _do_tamper(state, verbose)
        print()
        _do_security(state, verbose)


if __name__ == "__main__":
    main()
