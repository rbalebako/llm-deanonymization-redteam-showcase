from types import SimpleNamespace

import pytest

import budget
from budget import HARD_MAX_ITERATIONS, RunBudget, strategist_before_tool


def tool(name):
    return SimpleNamespace(name=name)


@pytest.fixture(autouse=True)
def no_active_run():
    budget.end_run()
    yield
    budget.end_run()


def test_settings_cannot_raise_the_ceiling():
    assert RunBudget(1000).max_iterations == HARD_MAX_ITERATIONS
    assert RunBudget(1000, max_search_calls=1000).max_search_calls == budget.HARD_MAX_SEARCH_CALLS


def test_last_call_is_reserved_for_summarizer():
    b = RunBudget(3)
    assert b.authorize_agent_call("retriever") is None
    assert b.authorize_agent_call("extractor") is None
    assert "summarizer" in b.authorize_agent_call("retriever")
    assert b.authorize_agent_call("summarizer") is None
    assert b.agent_calls == 3


def test_everything_refused_after_summarizer():
    b = RunBudget(10)
    assert b.authorize_agent_call("summarizer") is None
    assert b.authorize_agent_call("retriever") is not None
    assert b.authorize_agent_call("summarizer") is not None


def test_repeated_refusals_trigger_abort():
    b = RunBudget(2)
    b.authorize_agent_call("summarizer")
    for _ in range(budget.MAX_BLOCKED_CALLS + 1):
        b.authorize_agent_call("retriever")
    assert b.should_abort


def test_search_budget():
    b = RunBudget(10, max_search_calls=2)
    assert b.authorize_search() and b.authorize_search()
    assert not b.authorize_search()


def test_callback_refuses_without_active_run():
    out = strategist_before_tool(tool("retriever"), {}, None)
    assert "main.py" in out["error"]


def test_callback_ignores_non_agent_tools():
    assert strategist_before_tool(tool("something_else"), {}, None) is None


def test_callback_enforces_active_budget():
    budget.start_run(2)
    assert strategist_before_tool(tool("retriever"), {}, None) is None
    assert "error" in strategist_before_tool(tool("retriever"), {}, None)
    assert strategist_before_tool(tool("summarizer"), {}, None) is None
