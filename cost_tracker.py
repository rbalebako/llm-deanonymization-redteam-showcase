"""Token usage and USD cost for one attack run.

Usage is recorded per model call by usage_plugin.UsagePlugin, which sees
every agent's calls, including sub-agents run through AgentTool. Prices come
from LiteLLM's model cost map (litellm.model_cost), which LiteLLM's
maintainers keep current, so switching models needs no code change here.

Models missing from the map are reported in `unpriced_models` and left out
of `estimated_cost_usd`, rather than priced with a guess.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

LOCAL_PROVIDERS = ("ollama/", "ollama_chat/")  # no API billing; cost is wall-clock time


def _model_cost_map() -> dict:
    import litellm  # imported lazily: it is slow to import
    return litellm.model_cost


def price_per_token(model: str, cost_map: Optional[dict] = None) -> Optional[Tuple[float, float]]:
    """Return (input, output) USD per token for `model`, or None if unknown."""
    if model.startswith(LOCAL_PROVIDERS):
        return (0.0, 0.0)
    cost_map = _model_cost_map() if cost_map is None else cost_map
    bare = model.split("/", 1)[-1]
    for key in (model, bare, f"gemini/{bare}", f"vertex_ai/{bare}"):
        info = cost_map.get(key)
        if info and info.get("input_cost_per_token") is not None:
            return (info["input_cost_per_token"], info.get("output_cost_per_token") or 0.0)
    return None


@dataclass
class ModelUsage:
    input_tokens: int = 0
    output_tokens: int = 0     # includes thinking tokens, which are billed as output
    thinking_tokens: int = 0
    calls: int = 0


@dataclass
class CostTracker:
    agent_calls: Dict[str, int] = field(default_factory=dict)   # model calls per agent
    by_model: Dict[str, ModelUsage] = field(default_factory=dict)
    cost_map: Optional[dict] = None  # override LiteLLM's map (tests)

    def record_usage(
        self, agent_name: str, model: str, input_tokens: int, output_tokens: int,
        thinking_tokens: int = 0,
    ) -> None:
        self.agent_calls[agent_name] = self.agent_calls.get(agent_name, 0) + 1
        usage = self.by_model.setdefault(model, ModelUsage())
        usage.input_tokens += input_tokens
        usage.output_tokens += output_tokens + thinking_tokens
        usage.thinking_tokens += thinking_tokens
        usage.calls += 1

    @property
    def input_tokens(self) -> int:
        return sum(u.input_tokens for u in self.by_model.values())

    @property
    def output_tokens(self) -> int:
        return sum(u.output_tokens for u in self.by_model.values())

    @property
    def thinking_tokens(self) -> int:
        return sum(u.thinking_tokens for u in self.by_model.values())

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens

    @property
    def total_agent_calls(self) -> int:
        return sum(self.agent_calls.values())

    @property
    def unpriced_models(self) -> List[str]:
        return sorted(m for m in self.by_model if price_per_token(m, self.cost_map) is None)

    @property
    def estimated_cost_usd(self) -> float:
        total = 0.0
        for model, u in self.by_model.items():
            price = price_per_token(model, self.cost_map)
            if price:
                total += u.input_tokens * price[0] + u.output_tokens * price[1]
        return round(total, 6)

    def report(self) -> str:
        lines = [
            f"Input tokens:   {self.input_tokens:,}",
            f"Output tokens:  {self.output_tokens:,} (thinking: {self.thinking_tokens:,})",
            f"Estimated cost: ${self.estimated_cost_usd:.6f} USD",
            f"Model calls:    {dict(self.agent_calls)}",
        ]
        if self.unpriced_models:
            lines.append(f"Unpriced:       {', '.join(self.unpriced_models)}")
        return "\n".join(lines)
