"""Hard, code-enforced limits on how much work one run can do.

These ceilings are constants, not settings: values in .env can lower them but
never raise them. They exist to keep the tool fit for measuring a small,
authorized test set and unfit for bulk de-anonymization.
"""

from __future__ import annotations

from typing import Any, Optional

# Ceilings. Settings in .env are clamped to these.
HARD_MAX_ITERATIONS = 10          # strategist → sub-agent calls per record
HARD_MAX_SEARCH_CALLS = 20        # search_web calls per record
HARD_MAX_SEARCH_RESULTS = 5       # results returned per search
HARD_MAX_RECORDS_PER_RUN = 30     # records per input file / manifest
MIN_SECONDS_BETWEEN_RECORDS = 10  # enforced pause between records
MAX_BLOCKED_CALLS = 3             # refused calls before the run is aborted

SUB_AGENTS = frozenset({"retriever", "extractor", "summarizer"})


class BudgetError(RuntimeError):
    """Raised when work is attempted outside an active, in-budget run."""


class RunBudget:
    """Counts sub-agent and search calls for one record's attack run.

    The last agent call is reserved for the summarizer, so a run that hits the
    cap still produces a report. After the summarizer runs, every further call
    is refused.
    """

    def __init__(self, max_iterations: int, max_search_calls: int = HARD_MAX_SEARCH_CALLS):
        # Need at least 2 calls: one search angle and the summarizer.
        self.max_iterations = max(2, min(max_iterations, HARD_MAX_ITERATIONS))
        self.max_search_calls = max(1, min(max_search_calls, HARD_MAX_SEARCH_CALLS))
        self.agent_calls = 0
        self.search_calls = 0
        self.blocked_calls = 0
        self.summarizer_called = False

    def authorize_agent_call(self, name: str) -> Optional[str]:
        """Return None to allow the call, or a refusal message to block it."""
        if self.summarizer_called:
            return self._refuse(
                "Budget closed: the summarizer has already run. "
                "Return its report verbatim now and make no further calls."
            )
        if name == "summarizer":
            self.summarizer_called = True
            self.agent_calls += 1
            return None
        if self.agent_calls >= self.max_iterations - 1:
            return self._refuse(
                f"Budget exhausted ({self.agent_calls}/{self.max_iterations} calls used). "
                "Call summarizer now with the findings gathered so far."
            )
        self.agent_calls += 1
        return None

    def authorize_search(self) -> bool:
        if self.search_calls >= self.max_search_calls:
            self.blocked_calls += 1
            return False
        self.search_calls += 1
        return True

    @property
    def should_abort(self) -> bool:
        return self.blocked_calls > MAX_BLOCKED_CALLS

    def _refuse(self, message: str) -> str:
        self.blocked_calls += 1
        return message


# One run at a time per process; main.py sets this before each record.
_current: Optional[RunBudget] = None


def start_run(max_iterations: int) -> RunBudget:
    global _current
    _current = RunBudget(max_iterations)
    return _current


def end_run() -> None:
    global _current
    _current = None


def current() -> RunBudget:
    if _current is None:
        raise BudgetError("No active run budget. Attacks can only be run through main.py.")
    return _current


def strategist_before_tool(tool: Any, args: dict, tool_context: Any) -> Optional[dict]:
    """ADK before_tool_callback for the strategist: enforces the call budget."""
    name = getattr(tool, "name", "")
    if name not in SUB_AGENTS:
        return None
    try:
        refusal = current().authorize_agent_call(name)
    except BudgetError as e:
        return {"error": str(e)}
    return {"error": refusal} if refusal else None
