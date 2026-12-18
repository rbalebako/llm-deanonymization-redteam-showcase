"""ADK plugin that records token usage from every model call.

Reading usage from the runner's event stream misses sub-agents: AgentTool
runs each one in its own Runner, whose events never reach the parent stream.
Plugins, by contrast, are passed down to those child runners
(AgentTool(include_plugins=True), the default), so after_model_callback fires
for the strategist and every sub-agent alike.
"""

from __future__ import annotations

from typing import Any, Optional

from google.adk.plugins.base_plugin import BasePlugin

from cost_tracker import CostTracker


def _model_name(callback_context: Any, llm_response: Any) -> str:
    """The configured model of the calling agent, e.g. 'gemini-2.5-flash' or 'ollama/llama3.2'."""
    try:
        agent = callback_context.get_invocation_context().agent
        model = agent.canonical_model.model
        if model:
            return str(model)
    except Exception:
        pass
    return getattr(llm_response, "model_version", None) or "unknown"


class UsagePlugin(BasePlugin):
    def __init__(self, tracker: CostTracker):
        super().__init__(name="usage_tracker")
        self.tracker = tracker

    async def after_model_callback(self, *, callback_context: Any, llm_response: Any) -> Optional[Any]:
        usage = getattr(llm_response, "usage_metadata", None)
        if usage is None or getattr(llm_response, "partial", False):
            return None  # streaming chunks carry no final usage; count only complete responses
        self.tracker.record_usage(
            agent_name=getattr(callback_context, "agent_name", None) or "unknown",
            model=_model_name(callback_context, llm_response),
            input_tokens=usage.prompt_token_count or 0,
            output_tokens=usage.candidates_token_count or 0,
            thinking_tokens=getattr(usage, "thoughts_token_count", None) or 0,
        )
        return None  # never alter the response
