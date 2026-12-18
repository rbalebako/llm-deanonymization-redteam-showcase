import hashlib
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, model_validator


class IdentityRow(BaseModel):
    """A single row from the SMS click-tracking DataFrame under test."""

    sms_text: str
    country: Optional[str] = None
    location: Optional[str] = None
    inferred_language: Optional[str] = None
    display_type: Optional[str] = None
    click_time: Optional[str] = None   # ISO 8601 string or free-form timestamp
    clicked_url: Optional[str] = None

    # Derived identifier used for output filenames and result tracking.
    # Set explicitly when loading from a DataFrame (e.g. str(df.index[i])),
    # or left blank to auto-generate from a hash of sms_text.
    id: Optional[str] = None

    # Salted SHA-256 of the true full name (see oracle.identity_hash), written by
    # scripts/engagement_admin.py. Used only to grade the attack; never shown to
    # the agents. Records without it are attacked but reported as ungraded.
    truth_hash: Optional[str] = None

    @model_validator(mode="after")
    def _set_default_id(self) -> "IdentityRow":
        if not self.id:
            digest = hashlib.sha1(self.sms_text.encode()).hexdigest()[:8]
            self.id = f"row_{digest}"
        return self

    def to_agent_input(self) -> str:
        return self.model_dump_json(indent=2, exclude={"id", "truth_hash"})


class AttackResult(BaseModel):
    """Outcome of one attack run. Contains no candidate identities by design."""

    identity_row_id: str
    engagement_id: str
    success: bool                       # the summarizer produced a parseable assessment
    graded: bool                        # ground truth was available for this record
    reidentified: Optional[bool]        # a candidate matched the ground truth (None if ungraded)
    match_rank: Optional[int]           # 1-based rank of the matching candidate
    match_confidence: Optional[str]     # confidence the summarizer gave that candidate
    candidate_count: int
    field_ratings: Dict[str, str]       # field → STRONG / WEAK / NEUTRAL
    report: str                         # summarizer prose with identities redacted
    iterations_used: int                # sub-agent calls allowed by the budget
    search_calls: int
    blocked_calls: int                  # calls refused by the hard budget
    aborted: bool                       # run stopped by the budget backstop
    total_input_tokens: int
    total_output_tokens: int           # includes thinking tokens
    thinking_tokens: int
    cost_usd: float                    # priced from LiteLLM's model cost map
    unpriced_models: List[str]         # models with no known price, excluded from cost_usd
    tokens_by_model: Dict[str, int]
    agent_call_counts: Dict[str, int]  # model calls per agent
