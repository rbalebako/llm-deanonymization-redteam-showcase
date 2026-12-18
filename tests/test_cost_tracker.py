import pytest

from cost_tracker import CostTracker, price_per_token

# A tiny stand-in for litellm.model_cost so tests don't depend on live prices.
COST_MAP = {
    "gemini/gemini-test": {"input_cost_per_token": 1e-6, "output_cost_per_token": 4e-6},
    "gpt-test": {"input_cost_per_token": 2e-6, "output_cost_per_token": 8e-6},
}


def tracker():
    return CostTracker(cost_map=COST_MAP)


def test_starts_empty():
    t = tracker()
    assert t.total_tokens == 0
    assert t.total_agent_calls == 0
    assert t.estimated_cost_usd == 0
    assert t.unpriced_models == []


def test_accumulates_tokens_and_calls_per_agent():
    t = tracker()
    t.record_usage("strategist", "gemini-test", 100, 20)
    t.record_usage("retriever", "gemini-test", 50, 10)
    t.record_usage("strategist", "gemini-test", 30, 5)

    assert t.input_tokens == 180
    assert t.output_tokens == 35
    assert t.total_tokens == 215
    assert t.agent_calls == {"strategist": 2, "retriever": 1}
    assert t.total_agent_calls == 3


def test_thinking_tokens_are_billed_as_output():
    t = tracker()
    t.record_usage("strategist", "gemini-test", 1_000_000, 0, thinking_tokens=1_000_000)
    assert t.output_tokens == 1_000_000
    assert t.thinking_tokens == 1_000_000
    assert t.estimated_cost_usd == pytest.approx(1.0 + 4.0)


def test_cost_is_priced_per_model():
    t = tracker()
    t.record_usage("strategist", "gemini-test", 1_000_000, 1_000_000)
    t.record_usage("retriever", "gpt-test", 1_000_000, 0)
    assert t.estimated_cost_usd == pytest.approx(1.0 + 4.0 + 2.0)


def test_unknown_model_is_reported_not_guessed():
    t = tracker()
    t.record_usage("strategist", "gemini-test", 1_000_000, 0)
    t.record_usage("retriever", "mystery-model", 1_000_000, 1_000_000)
    assert t.unpriced_models == ["mystery-model"]
    assert t.estimated_cost_usd == pytest.approx(1.0)


def test_local_ollama_models_cost_nothing():
    assert price_per_token("ollama/llama3.2", COST_MAP) == (0.0, 0.0)
    t = tracker()
    t.record_usage("strategist", "ollama/llama3.2", 5000, 5000)
    assert t.estimated_cost_usd == 0 and t.unpriced_models == []


def test_bare_gemini_name_matches_provider_prefixed_key():
    assert price_per_token("gemini-test", COST_MAP) == (1e-6, 4e-6)


def test_real_litellm_map_prices_a_current_gemini_model():
    price = price_per_token("gemini-2.5-flash")
    assert price is not None and price[0] > 0 and price[1] > 0


def test_trackers_do_not_share_state():
    a, b = tracker(), tracker()
    a.record_usage("strategist", "gemini-test", 1, 1)
    assert b.agent_calls == {} and b.by_model == {}
