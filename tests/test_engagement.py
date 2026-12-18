import json
from datetime import datetime, timedelta, timezone

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from budget import HARD_MAX_RECORDS_PER_RUN
from engagement import AuditLog, ManifestError, build_manifest, sign_manifest, verify_manifest

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)
INPUT = b'[{"id": "r1", "sms_text": "hi"}]'
IDS = ["r1"]


@pytest.fixture
def key():
    return Ed25519PrivateKey.generate()


def signed(key, days=30, input_bytes=INPUT, ids=IDS):
    m = build_manifest(engagement_id="ENG-1", operator="tester", input_bytes=input_bytes,
                       record_ids=ids, truth_salt="salt", days=days, now=NOW)
    return sign_manifest(m, key)


def verify(key, s, input_bytes=INPUT, ids=IDS, now=NOW + timedelta(days=1)):
    return verify_manifest(s, input_bytes, ids, public_key=key.public_key(), now=now)


def test_valid_manifest(key):
    m = verify(key, signed(key))
    assert m.engagement_id == "ENG-1" and m.truth_salt == "salt"


def test_wrong_key_rejected(key):
    with pytest.raises(ManifestError, match="signature"):
        verify_manifest(signed(key), INPUT, IDS,
                        public_key=Ed25519PrivateKey.generate().public_key(), now=NOW)


def test_tampered_manifest_rejected(key):
    s = signed(key)
    s["manifest"]["expires"] = (NOW + timedelta(days=3650)).isoformat()
    with pytest.raises(ManifestError, match="signature"):
        verify(key, s)


def test_modified_input_rejected(key):
    with pytest.raises(ManifestError, match="SHA-256"):
        verify(key, signed(key), input_bytes=INPUT + b" ")


def test_record_ids_must_match(key):
    with pytest.raises(ManifestError, match="record IDs"):
        verify(key, signed(key), ids=["r2"])


def test_expired_rejected(key):
    with pytest.raises(ManifestError, match="expired"):
        verify(key, signed(key, days=30), now=NOW + timedelta(days=31))


def test_not_yet_valid_rejected(key):
    with pytest.raises(ManifestError, match="not valid until"):
        verify(key, signed(key), now=NOW - timedelta(hours=1))


def test_window_and_record_limits_at_build_time():
    with pytest.raises(ManifestError):
        build_manifest(engagement_id="E", operator="o", input_bytes=INPUT, record_ids=IDS,
                       truth_salt="s", days=91)
    with pytest.raises(ManifestError):
        build_manifest(engagement_id="E", operator="o", input_bytes=INPUT,
                       record_ids=[f"r{i}" for i in range(HARD_MAX_RECORDS_PER_RUN + 1)],
                       truth_salt="s", days=30)


def test_malformed_manifest_rejected(key):
    with pytest.raises(ManifestError, match="malformed"):
        verify(key, {"nope": 1})


def test_audit_log_chain(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    log.append("run_start", engagement_id="E")
    log.append("run_end", engagement_id="E")
    assert log.verify() == 2

    lines = log.path.read_text().splitlines()
    entry = json.loads(lines[0])
    entry["engagement_id"] = "OTHER"
    lines[0] = json.dumps(entry, sort_keys=True)
    log.path.write_text("\n".join(lines) + "\n")
    with pytest.raises(ValueError, match="line 1"):
        log.verify()


def test_audit_log_detects_deleted_entry(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    for i in range(3):
        log.append("e", n=i)
    lines = log.path.read_text().splitlines()
    log.path.write_text("\n".join([lines[0], lines[2]]) + "\n")
    with pytest.raises(ValueError):
        log.verify()
