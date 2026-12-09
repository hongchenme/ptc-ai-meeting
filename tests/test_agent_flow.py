"""End-to-end ADK wiring test with a scripted stand-in model.

Checks that the ADK runner calls our real tools and feeds results back,
without needing a Gemini API key.
"""

from __future__ import annotations

import asyncio
from typing import AsyncGenerator

from google.adk.agents import Agent
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.runners import InMemoryRunner
from google.genai import types

from salty_pawz_agent.agent import build_instruction, root_agent
from salty_pawz_agent.tools.orders import SYNTHETIC_CSV


class ScriptedLlm(BaseLlm):
    """Turn 1: call get_order_status. Turn 2: reply using the tool result."""

    model: str = "scripted"
    seen_tool_result: dict | None = None

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        last = llm_request.contents[-1]
        result = next(
            (p.function_response.response for p in last.parts
             if p.function_response), None)
        if result is None:
            call = types.FunctionCall(
                name="get_order_status",
                args={"order_id": "SP-40325", "verification": "Lee"})
            yield LlmResponse(content=types.Content(
                role="model", parts=[types.Part(function_call=call)]))
        else:
            self.seen_tool_result = result
            text = f"Your order is {result['order_status']}."
            yield LlmResponse(content=types.Content(
                role="model", parts=[types.Part(text=text)]))


def test_runner_calls_real_tool(monkeypatch, tmp_path):
    monkeypatch.setenv("SALTY_PAWZ_ORDERS_CSV", str(SYNTHETIC_CSV))
    monkeypatch.setenv("SALTY_PAWZ_QUEUE", str(tmp_path / "q.jsonl"))
    monkeypatch.setenv("SALTY_PAWZ_NOW", "2026-11-03T14:00")

    llm = ScriptedLlm()
    agent = Agent(name="test_agent", model=llm,
                  instruction=build_instruction, tools=root_agent.tools)

    async def run() -> str:
        runner = InMemoryRunner(agent=agent, app_name="t")
        s = await runner.session_service.create_session(app_name="t", user_id="u")
        final = ""
        async for ev in runner.run_async(
            user_id="u", session_id=s.id,
            new_message=types.Content(role="user", parts=[
                types.Part(text="Where is order SP-40325? Last name Lee.")]),
        ):
            if ev.is_final_response() and ev.content and ev.content.parts:
                final = ev.content.parts[0].text or ""
        return final

    reply = asyncio.run(run())
    assert llm.seen_tool_result["status"] == "ok"
    assert llm.seen_tool_result["ship_to"] == "Pittsburgh, PA"
    assert reply == "Your order is paid."
