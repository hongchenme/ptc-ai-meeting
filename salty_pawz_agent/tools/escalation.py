"""Wanda's queue: anything the bot should not decide on its own."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_QUEUE = Path(__file__).resolve().parents[2] / "data" / "wanda_queue.jsonl"

CATEGORIES = {
    "late_or_lost_order": "Order late, tracking stuck, or never arrived.",
    "complaint": "Upset customer or problem with the treats.",
    "wholesale_or_bulk": "Shops, vets, corporate gifts, bulk discounts.",
    "subscription_request": "Wants a repeat or monthly order.",
    "direct_payment_request": "Wants to pay outside Etsy.",
    "medical_or_unknown_allergy": "Health question the facts card can't answer.",
    "order_change_address": "Change the shipping address.",
    "order_change_gift_note": "Add or change a gift note.",
    "order_change_cancel": "Cancel an order.",
    "order_change_other": "Any other change to an order.",
    "order_change_after_ship": "Wanted a change after the order shipped.",
    "praise": "Kind words worth passing on.",
    "other": "Anything else that needs Wanda.",
}


def queue_path() -> Path:
    return Path(os.environ.get("SALTY_PAWZ_QUEUE", DEFAULT_QUEUE))


def escalate_to_wanda(
    category: str,
    summary: str,
    customer_name: str = "",
    order_id: str = "",
    contact: str = "",
    urgency: str = "normal",
) -> dict:
    """Hand a conversation to Wanda when it needs a human decision.

    Use for: late or lost orders, complaints, wholesale, bulk or corporate
    orders, discounts, subscriptions, paying outside Etsy, medical or
    allergy questions not on the facts card, and anything you are unsure
    about. Order changes go through request_order_change instead.

    Args:
        category: One of late_or_lost_order, complaint, wholesale_or_bulk,
            subscription_request, direct_payment_request,
            medical_or_unknown_allergy, praise, other.
        summary: One or two sentences Wanda can act on without rereading
            the chat: who, what they want, any dates or quantities.
        customer_name: The customer's name, if given.
        order_id: The order number, if any.
        contact: How to reach them, if given (email or Etsy username).
        urgency: "high" (deadline, upset customer, order about to ship)
            or "normal".

    Returns:
        The ticket id, to give to the customer.
    """
    if category not in CATEGORIES:
        category = "other"
    ticket = {
        "ticket_id": "WQ-" + uuid.uuid4().hex[:6].upper(),
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "category": category,
        "urgency": "high" if urgency == "high" else "normal",
        "summary": summary,
        "customer_name": customer_name or None,
        "order_id": order_id or None,
        "contact": contact or None,
    }
    path = queue_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(ticket) + "\n")
    return {
        "status": "queued",
        "ticket_id": ticket["ticket_id"],
        "message": (
            "Passed to Wanda. She reads her queue every morning and "
            "afternoon and will reply on Etsy or by email."
        ),
    }


def read_queue() -> list[dict]:
    path = queue_path()
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]
