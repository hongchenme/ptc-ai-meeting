"""Salty Pawz customer service agent, built with Google ADK.

Run it with:  adk web   (from the repo root)   or   adk run salty_pawz_agent
"""

from __future__ import annotations

import os

from google.adk.agents import Agent

from .prompts import INSTRUCTION
from .tools import ALL_TOOLS
from .tools.orders import now

MODEL = os.environ.get("SALTY_PAWZ_MODEL", "gemini-3.5-flash")


def build_instruction(_context) -> str:
    # A callable instruction: ADK skips {state} templating, and the time
    # follows the bot's clock (see SALTY_PAWZ_NOW in tools/orders.py).
    return INSTRUCTION.replace("{now}", now().strftime("%A, %B %-d, %Y, %-I:%M %p"))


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
