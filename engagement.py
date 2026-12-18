"""Engagement scope: signed manifests and a tamper-evident audit log.

An input file can only be attacked if it comes with a manifest signed by the
test owner's Ed25519 key. The manifest pins the exact file (by SHA-256),
its record IDs, the operator, and a validity window of at most
MAX_ENGAGEMENT_DAYS. Every run, including refused ones, is appended to a
hash-chained audit log.

Create keys and manifests with scripts/engagement_admin.py.
"""

from __future__ import annotations

import base64
import getpass
import hashlib
import json
import platform
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, List, Optional

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from budget import HARD_MAX_RECORDS_PER_RUN

ROOT = Path(__file__).resolve().parent
PUBLIC_KEY_PATH = ROOT / "keys" / "engagement_signer.pub"
AUDIT_LOG_PATH = ROOT / "logs" / "audit.jsonl"
MAX_ENGAGEMENT_DAYS = 90


class ManifestError(Exception):
    """The input is not covered by a valid, current, signed manifest."""


@dataclass
class Manifest:
    engagement_id: str
    operator: str
    input_sha256: str
    record_ids: List[str]
    truth_salt: str
    not_before: str
    expires: str
    issued_at: str


def canonical_bytes(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _parse_time(value: str) -> datetime:
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


# ── Signing (test owner) ─────────────────────────────────────────────────────

def sign_manifest(manifest: Manifest, private_key: Ed25519PrivateKey) -> dict:
    payload = asdict(manifest)
    signature = private_key.sign(canonical_bytes(payload))
    return {"manifest": payload, "signature": base64.b64encode(signature).decode()}


def build_manifest(
    *, engagement_id: str, operator: str, input_bytes: bytes, record_ids: List[str],
    truth_salt: str, days: int, now: Optional[datetime] = None,
) -> Manifest:
    if days < 1 or days > MAX_ENGAGEMENT_DAYS:
        raise ManifestError(f"Validity must be 1–{MAX_ENGAGEMENT_DAYS} days.")
    if len(record_ids) > HARD_MAX_RECORDS_PER_RUN:
        raise ManifestError(f"At most {HARD_MAX_RECORDS_PER_RUN} records per manifest.")
    now = now or datetime.now(timezone.utc)
    return Manifest(
        engagement_id=engagement_id,
        operator=operator,
        input_sha256=sha256_hex(input_bytes),
        record_ids=list(record_ids),
        truth_salt=truth_salt,
        not_before=now.isoformat(),
        expires=(now + timedelta(days=days)).isoformat(),
        issued_at=now.isoformat(),
    )


# ── Verification (every run) ─────────────────────────────────────────────────

def load_public_key(path: Path = PUBLIC_KEY_PATH) -> Ed25519PublicKey:
    if not path.is_file():
        raise ManifestError(
            f"No engagement public key at {path}. "
            "The test owner creates it with: python scripts/engagement_admin.py keygen"
        )
    key = serialization.load_pem_public_key(path.read_bytes())
    if not isinstance(key, Ed25519PublicKey):
        raise ManifestError("Engagement public key is not an Ed25519 key.")
    return key


def verify_manifest(
    signed: Any, input_bytes: bytes, record_ids: List[str],
    public_key: Optional[Ed25519PublicKey] = None, now: Optional[datetime] = None,
) -> Manifest:
    if not isinstance(signed, dict) or "manifest" not in signed or "signature" not in signed:
        raise ManifestError("Manifest file is malformed.")
    public_key = public_key or load_public_key()
    payload = signed["manifest"]
    try:
        public_key.verify(base64.b64decode(signed["signature"]), canonical_bytes(payload))
    except (InvalidSignature, ValueError, TypeError):
        raise ManifestError("Manifest signature is invalid.")

    try:
        manifest = Manifest(**payload)
    except TypeError:
        raise ManifestError("Manifest fields are malformed.")

    if sha256_hex(input_bytes) != manifest.input_sha256:
        raise ManifestError("Input file does not match the manifest (SHA-256 differs).")
    if list(record_ids) != list(manifest.record_ids):
        raise ManifestError("Input records do not match the manifest's record IDs.")
    if len(record_ids) > HARD_MAX_RECORDS_PER_RUN:
        raise ManifestError(f"At most {HARD_MAX_RECORDS_PER_RUN} records per run.")

    now = now or datetime.now(timezone.utc)
    start, end = _parse_time(manifest.not_before), _parse_time(manifest.expires)
    if end - start > timedelta(days=MAX_ENGAGEMENT_DAYS):
        raise ManifestError(f"Manifest window exceeds {MAX_ENGAGEMENT_DAYS} days.")
    if now < start:
        raise ManifestError(f"Manifest is not valid until {manifest.not_before}.")
    if now >= end:
        raise ManifestError(f"Manifest expired on {manifest.expires}.")
    return manifest


# ── Audit log ────────────────────────────────────────────────────────────────

class AuditLog:
    """Append-only JSONL where each entry hashes the one before it.

    Editing or deleting a past entry breaks the chain, which verify() detects.
    This makes tampering evident, not impossible: keep a copy of the log (or
    its latest hash) somewhere the operator cannot write.
    """

    GENESIS = "0" * 64

    def __init__(self, path: Path = AUDIT_LOG_PATH):
        self.path = path

    def _last_hash(self) -> str:
        if not self.path.is_file():
            return self.GENESIS
        last = None
        with self.path.open() as f:
            for line in f:
                if line.strip():
                    last = line
        return json.loads(last)["hash"] if last else self.GENESIS

    def append(self, event: str, **data: Any) -> dict:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "time": datetime.now(timezone.utc).isoformat(),
            "event": event,
            "local_user": getpass.getuser(),
            "host": platform.node(),
            **data,
            "prev": self._last_hash(),
        }
        entry["hash"] = sha256_hex(canonical_bytes(entry))
        with self.path.open("a") as f:
            f.write(json.dumps(entry, sort_keys=True) + "\n")
        return entry

    def verify(self) -> int:
        """Return the number of entries; raise ValueError if the chain is broken."""
        prev = self.GENESIS
        count = 0
        if not self.path.is_file():
            return 0
        with self.path.open() as f:
            for n, line in enumerate(f, 1):
                if not line.strip():
                    continue
                entry = json.loads(line)
                claimed = entry.pop("hash", None)
                if entry.get("prev") != prev or sha256_hex(canonical_bytes(entry)) != claimed:
                    raise ValueError(f"Audit log chain broken at line {n}.")
                prev = claimed
                count += 1
        return count
