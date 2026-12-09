"""Replay Wanda's Tuesday inbox (Evidence B) through the bot.

Each customer message runs in its own session, the way it would arrive.
Messages from Jim, Jamie and the rancher are skipped: they are Wanda's
business, not customer service.

    python scripts/run_inbox_demo.py            # all customer messages
    python scripts/run_inbox_demo.py 1 5 13     # just these message numbers
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Replay the case's Tuesday (the bot's default clock is Tue Nov 3, 2pm).
os.environ.setdefault("SALTY_PAWZ_NOW", "2026-11-03T14:00")
os.environ.setdefault("SALTY_PAWZ_QUEUE", str(ROOT / "data" / "wanda_queue_demo.jsonl"))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / "salty_pawz_agent" / ".env")

from google.adk.runners import InMemoryRunner  # noqa: E402
from google.genai import types  # noqa: E402

from salty_pawz_agent.agent import root_agent  # noqa: E402
from salty_pawz_agent.tools.escalation import queue_path, read_queue  # noqa: E402

APP = "salty_pawz"


async def ask(runner: InMemoryRunner, user: str, text: str) -> tuple[str, list[str]]:
    session = await runner.session_service.create_session(app_name=APP, user_id=user)
    reply, tools = "", []
    async for event in runner.run_async(
        user_id=user,
        session_id=session.id,
        new_message=types.Content(role="user", parts=[types.Part(text=text)]),
    ):
        for call in event.get_function_calls() or []:
            tools.append(call.name)
        if event.is_final_response() and event.content and event.content.parts:
            reply = "".join(p.text or "" for p in event.content.parts)
    return reply.strip(), tools


async def main(selected: set[int]) -> None:
    inbox = json.loads((ROOT / "data" / "inbox_2026-11-03.json").read_text())
    queue_path().unlink(missing_ok=True)
    runner = InMemoryRunner(agent=root_agent, app_name=APP)

    handled, escalated = 0, 0
    for msg in inbox["messages"]:
        if selected and msg["id"] not in selected:
            continue
        if not msg["customer_facing"]:
            print(f"\n#{msg['id']} {msg['sender']}: skipped (for Wanda, not the bot)")
            continue
        handled += 1
        text = f"[{msg['sender']}, via {msg['via']}] {msg['text']}"
        before = len(read_queue())
        reply, tools = await ask(runner, f"customer-{msg['id']}", text)
        escalated += len(read_queue()) > before
        print(f"\n#{msg['id']} {msg['sender']} ({msg['via']}, {msg['time']})")
        print(f"  CUSTOMER: {msg['text']}")
        print(f"  TOOLS:    {', '.join(tools) or '(none)'}")
        print(f"  BOT:      {reply}")

    tickets = read_queue()
    print("\n" + "=" * 70)
    print(f"Bot handled {handled} customer messages; "
          f"{handled - escalated} fully on its own, {escalated} passed to Wanda.")
    print(f"Wanda's queue: {len(tickets)} ticket(s)  ->  {queue_path()}")
    for cat, n in Counter(t["category"] for t in tickets).most_common():
        print(f"  {n} x {cat}")
    for t in tickets:
        flag = "!" if t["urgency"] == "high" else " "
        print(f"  {flag} {t['ticket_id']} [{t['category']}] {t['summary']}")


if __name__ == "__main__":
    asyncio.run(main({int(a) for a in sys.argv[1:]}))
