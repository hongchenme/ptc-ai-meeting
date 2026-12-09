"""Salty Pawz customer service agent, built with Google ADK.

Run it with:  adk web   (from the repo root)   or   adk run salty_pawz_agent
"""

from __future__ import annotations

import os

from google.adk.agents import Agent

from .prompts import INSTRUCTION
from .tools import ALL_TOOLS
from .tools.orders import today

MODEL = os.environ.get("SALTY_PAWZ_MODEL", "gemini-3.5-flash")


def build_instruction(_context) -> str:
    # A callable instruction: ADK skips {state} templating, and the date
    # stays current (or follows SALTY_PAWZ_TODAY when replaying a past week).
    return INSTRUCTION.replace("{today}", today().strftime("%A, %B %-d, %Y"))


root_agent = Agent(
    name="salty_pawz_customer_service",
    model=MODEL,
    description=(
        "Answers Salty Pawz customers' order-status and product questions, "
        "and hands everything else to Wanda."
    ),
    instruction=build_instruction,
    tools=ALL_TOOLS,
)
