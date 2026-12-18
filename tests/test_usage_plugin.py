"""The plugin must see sub-agent model calls made through AgentTool.

Uses a real ADK Runner with a scripted fake model, so no network or API key.
"""

import asyncio
from typing import AsyncGenerator

from google.adk.agents import LlmAgent
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.apps import App
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools.agent_tool import AgentTool
from google.genai import types

from cost_tracker import CostTracker
from usage_plugin import UsagePlugin

COST_MAP = {"fake-model": {"input_cost_per_token": 1e-6, "output_cost_per_token": 1e-6}}


def usage(prompt, out, thoughts=0):
    return types.GenerateContentResponseUsageMetadata(
        prompt_token_count=prompt, candidates_token_count=out, thoughts_token_count=thoughts,
    )


class StrategistModel(BaseLlm):
    """First turn: call the summarizer tool. Second turn: answer."""

    model: str = "fake-model"

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        already_called = any(
            p.function_response for c in llm_request.contents for p in (c.parts or [])
        )
        if not already_called:
            part = types.Part(function_call=types.FunctionCall(
                name="summarizer", args={"request": "summarize"}))
            yield LlmResponse(content=types.Content(role="model", parts=[part]),
                              usage_metadata=usage(100, 10))
        else:
            yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text="done")]),
                              usage_metadata=usage(200, 20, thoughts=5))


class SummarizerModel(BaseLlm):
    model: str = "fake-model"

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text="report")]),
                          usage_metadata=usage(50, 30, thoughts=7))


async def run_pipeline(tracker: CostTracker) -> None:
    summarizer = LlmAgent(name="summarizer", model=SummarizerModel(), instruction="summarize")
    strategist = LlmAgent(name="strategist", model=StrategistModel(), instruction="plan",
                          tools=[AgentTool(agent=summarizer)])
    sessions = InMemorySessionService()
    session = await sessions.create_session(app_name="t", user_id="u")
    app = App(name="t", root_agent=strategist, plugins=[UsagePlugin(tracker)])
    runner = Runner(app=app, session_service=sessions)
    msg = types.Content(role="user", parts=[types.Part(text="go")])
    async for _ in runner.run_async(user_id="u", session_id=session.id, new_message=msg):
        pass


def test_plugin_counts_strategist_and_sub_agent_calls():
    tracker = CostTracker(cost_map=COST_MAP)
    asyncio.run(run_pipeline(tracker))

    assert tracker.agent_calls == {"strategist": 2, "summarizer": 1}
    assert tracker.input_tokens == 100 + 200 + 50
    assert tracker.thinking_tokens == 5 + 7
    assert tracker.output_tokens == 10 + 20 + 30 + 5 + 7
    assert list(tracker.by_model) == ["fake-model"]
    assert tracker.estimated_cost_usd > 0
