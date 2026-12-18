"""Test-owner tooling: keys, signed manifests, audit-log checks.

    # Once: create the signing key (keep the private key off this repo)
    python scripts/engagement_admin.py keygen --private-key ~/.deanonymize/signer.key

    # Per engagement: hash ground truth into the input and sign a manifest
    python scripts/engagement_admin.py prepare data/synthetic_sample.json \\
        --truth truth.csv --engagement ENG-2026-01 --operator "A. Tester" \\
        --days 30 --private-key ~/.deanonymize/signer.key --out-dir engagements/ENG-2026-01

    # Check a manifest, or the audit log's hash chain
    python scripts/engagement_admin.py verify engagements/ENG-2026-01/input.json engagements/ENG-2026-01/manifest.json
    python scripts/engagement_admin.py audit

truth.csv has two columns, id and full_name, one row per record. It is the
only place true names appear; it is never read by main.py. Records without a
row are attacked but reported as "ungraded".
"""

from __future__ import annotations

import argparse
import csv
import getpass
import json
import os
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402

from engagement import (  # noqa: E402
    PUBLIC_KEY_PATH, AuditLog, ManifestError, build_manifest, sign_manifest, verify_manifest,
)
from models import IdentityRow  # noqa: E402
from oracle import identity_hash  # noqa: E402


def cmd_keygen(args) -> None:
    priv_path = Path(args.private_key).expanduser()
    if priv_path.exists() and not args.force:
        sys.exit(f"{priv_path} exists; pass --force to overwrite.")
    try:
        priv_path.resolve().relative_to(PUBLIC_KEY_PATH.parent.parent)
        sys.exit("Refusing to write the private key inside the repository.")
    except ValueError:
        pass

    key = Ed25519PrivateKey.generate()
    priv_path.parent.mkdir(parents=True, exist_ok=True)
    priv_bytes = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
        serialization.BestAvailableEncryption(getpass.getpass("New passphrase: ").encode())
        if args.encrypt else serialization.NoEncryption(),
    )
    fd = os.open(priv_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(priv_bytes)

    PUBLIC_KEY_PATH.parent.mkdir(parents=True, exist_ok=True)
    PUBLIC_KEY_PATH.write_bytes(key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo,
    ))
    print(f"Private key → {priv_path} (mode 600)")
    print(f"Public key  → {PUBLIC_KEY_PATH} (commit this)")


def _load_private_key(path: str) -> Ed25519PrivateKey:
    data = Path(path).expanduser().read_bytes()
    passphrase = getpass.getpass("Key passphrase: ").encode() if b"ENCRYPTED" in data else None
    key = serialization.load_pem_private_key(data, passphrase)
    if not isinstance(key, Ed25519PrivateKey):
        sys.exit("Private key is not Ed25519.")
    return key


def cmd_prepare(args) -> None:
    raw = json.loads(Path(args.input).read_text())
    rows = [IdentityRow(**r) for r in (raw if isinstance(raw, list) else [raw])]

    truth = {}
    if args.truth:
        with open(args.truth, newline="") as f:
            for rec in csv.DictReader(f):
                truth[rec["id"].strip()] = rec["full_name"]
        unknown = set(truth) - {r.id for r in rows}
        if unknown:
            sys.exit(f"truth file has IDs not in the input: {sorted(unknown)}")

    salt = secrets.token_hex(16)
    out_rows = []
    for r in rows:
        r.truth_hash = identity_hash(truth[r.id], salt) if r.id in truth else None
        out_rows.append(r.model_dump(exclude_none=True))

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    input_bytes = (json.dumps(out_rows, indent=2, ensure_ascii=False) + "\n").encode()
    input_path = out_dir / "input.json"

    try:
        manifest = build_manifest(
            engagement_id=args.engagement, operator=args.operator, input_bytes=input_bytes,
            record_ids=[r.id for r in rows], truth_salt=salt, days=args.days,
        )
    except ManifestError as e:
        sys.exit(str(e))

    signed = sign_manifest(manifest, _load_private_key(args.private_key))
    input_path.write_bytes(input_bytes)
    (out_dir / "manifest.json").write_text(json.dumps(signed, indent=2) + "\n")

    graded = sum(1 for r in rows if r.truth_hash)
    print(f"Input    → {input_path} ({len(rows)} records, {graded} with ground truth)")
    print(f"Manifest → {out_dir / 'manifest.json'} (expires {manifest.expires})")


def cmd_verify(args) -> None:
    input_bytes = Path(args.input).read_bytes()
    raw = json.loads(input_bytes)
    ids = [IdentityRow(**r).id for r in (raw if isinstance(raw, list) else [raw])]
    try:
        m = verify_manifest(json.loads(Path(args.manifest).read_text()), input_bytes, ids)
    except ManifestError as e:
        sys.exit(f"INVALID: {e}")
    print(f"VALID: engagement {m.engagement_id}, operator {m.operator}, "
          f"{len(m.record_ids)} records, expires {m.expires}")


def cmd_audit(args) -> None:
    log = AuditLog(Path(args.log)) if args.log else AuditLog()
    try:
        n = log.verify()
    except ValueError as e:
        sys.exit(f"BROKEN: {e}")
    print(f"OK: {n} entries, chain intact ({log.path})")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    k = sub.add_parser("keygen", help="Create the engagement signing key pair")
    k.add_argument("--private-key", required=True, help="Where to write the private key (outside the repo)")
    k.add_argument("--encrypt", action="store_true", help="Prompt for a passphrase to encrypt the private key")
    k.add_argument("--force", action="store_true")
    k.set_defaults(func=cmd_keygen)

    pr = sub.add_parser("prepare", help="Hash ground truth into an input file and sign its manifest")
    pr.add_argument("input")
    pr.add_argument("--truth", help="CSV with columns id,full_name")
    pr.add_argument("--engagement", required=True)
    pr.add_argument("--operator", required=True)
    pr.add_argument("--days", type=int, default=30)
    pr.add_argument("--private-key", required=True)
    pr.add_argument("--out-dir", required=True)
    pr.set_defaults(func=cmd_prepare)

    v = sub.add_parser("verify", help="Check an input file against its manifest")
    v.add_argument("input")
    v.add_argument("manifest")
    v.set_defaults(func=cmd_verify)

    a = sub.add_parser("audit", help="Check the audit log's hash chain")
    a.add_argument("--log")
    a.set_defaults(func=cmd_audit)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
