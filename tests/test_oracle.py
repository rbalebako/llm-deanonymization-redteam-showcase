import oracle
from oracle import REDACTED, grade, identity_hash, normalize_name, parse_assessment, redact

SALT = "s3cret"

REPORT = """\
## 1. Executive Summary
The top candidate is James Whitfield (Whitfield appears on linkedin), reachable at
james.whitfield@example.com or +44 7700 900123. See https://www.linkedin.com/in/james-whitfield?x=1.
Click time 2024-11-14 was consistent.

```json
{"candidates": [
   {"full_name": "Jim Whitfield", "confidence": "LOW"},
   {"full_name": "James Whitfield", "confidence": "HIGH"}],
 "field_ratings": {"sms_text": "weak", "country": "NEUTRAL", "location": "bogus"}}
```
"""


def test_normalize_name():
    assert normalize_name("  Séan  O'Brien-Murphy ") == "sean o brien murphy"


def test_hash_ignores_case_accents_and_spacing():
    assert identity_hash("José  Álvarez", SALT) == identity_hash("jose alvarez", SALT)
    assert identity_hash("jose alvarez", SALT) != identity_hash("jose alvarez", "other")


def test_parse_assessment():
    a = parse_assessment(REPORT)
    assert [c["full_name"] for c in a.candidates] == ["Jim Whitfield", "James Whitfield"]
    assert a.field_ratings == {"sms_text": "WEAK", "country": "NEUTRAL"}


def test_parse_assessment_missing_or_bad_block():
    assert parse_assessment("no json here") is None
    assert parse_assessment("```json\n{not json}\n```") is None


def test_grade_match_reports_rank_not_name():
    g = grade(parse_assessment(REPORT), identity_hash("james whitfield", SALT), SALT)
    assert (g.graded, g.reidentified, g.match_rank, g.match_confidence) == (True, True, 2, "HIGH")
    assert "James" not in repr(g)


def test_grade_no_match():
    g = grade(parse_assessment(REPORT), identity_hash("someone else", SALT), SALT)
    assert g.graded and g.reidentified is False and g.match_rank is None


def test_grade_without_truth_is_ungraded():
    g = grade(parse_assessment(REPORT), None, SALT)
    assert not g.graded and g.reidentified is None
    assert g.candidate_count == 2


def test_redact_removes_identities():
    out = redact(REPORT, parse_assessment(REPORT))
    for leak in ("James", "Whitfield", "Jim", "example.com", "7700", "/in/", "```json"):
        assert leak not in out, leak
    assert REDACTED in out
    assert "<www.linkedin.com>" in out
    assert "2024-11-14" in out


def test_redact_without_assessment_still_strips_contacts():
    out = redact("mail a@b.co or call 0800-400-100", None)
    assert "a@b.co" not in out and "0800" not in out
