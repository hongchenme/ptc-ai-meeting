"""Order tools. Deterministic: they read the Etsy order export (Evidence C).

The bot never edits an order. Changes go to Wanda's queue for her to apply.
"""

from __future__ import annotations

import csv
import os
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

from ..knowledge import DISPATCH_BUSINESS_DAYS, SHIPPING_TRANSIT_DAYS
from ..schedule import status_at, timeline
from .escalation import escalate_to_wanda

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
REAL_CSV = DATA_DIR / "salty_pawz_orders_week_of_2026-11-02.csv"
SYNTHETIC_CSV = DATA_DIR / "orders_synthetic_week_of_2026-11-02.csv"

# The prototype replays the case's week. By default the clock is Tuesday
# Nov 3, 2026, 2pm: the day of Wanda's logged inbox (Evidence A and B).
DEMO_NOW = datetime(2026, 11, 3, 14, 0)


def orders_csv_path() -> Path:
    """The real Etsy export if it is in data/, else the synthetic week."""
    override = os.environ.get("SALTY_PAWZ_ORDERS_CSV")
    if override:
        return Path(override)
    return REAL_CSV if REAL_CSV.exists() else SYNTHETIC_CSV


@lru_cache(maxsize=4)
def _load(path: str) -> dict[str, list[dict]]:
    """order_id -> rows (an order can have one row per product)."""
    orders: dict[str, list[dict]] = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            row = {k.strip(): (v or "").strip() for k, v in row.items() if k}
            orders.setdefault(row["order_id"].upper(), []).append(row)
    return orders


def load_orders() -> dict[str, list[dict]]:
    return _load(str(orders_csv_path()))


def now() -> datetime:
    """The bot's clock.

    SALTY_PAWZ_NOW=2026-11-06T12:00 sets it; SALTY_PAWZ_NOW=live uses the
    real time. Unset, it is DEMO_NOW.
    """
    value = os.environ.get("SALTY_PAWZ_NOW", "").strip()
    if value.lower() == "live":
        return datetime.now().replace(second=0, microsecond=0)
    if value:
        return datetime.fromisoformat(value)
    return DEMO_NOW


def today() -> date:
    return now().date()


def _ordered_at(row: dict) -> datetime:
    return datetime.fromisoformat(
        f"{row['order_date']}T{row.get('order_time') or '00:00'}")


def _export_time(orders: dict[str, list[dict]]) -> datetime:
    return max(_ordered_at(rows[0]) for rows in orders.values())


def _status_now(row: dict, orders: dict[str, list[dict]]) -> str:
    """The export's status, or, when the clock is set inside the export's
    week, the status the kitchen schedule gives at that moment."""
    clock = now()
    if clock < _export_time(orders):
        return status_at(_ordered_at(row), clock)
    return row.get("status", "").lower()


def _add_days(start: date, n: int, workdays: set[int]) -> date:
    d = start
    while n > 0:
        d += timedelta(days=1)
        if d.weekday() in workdays:
            n -= 1
    return d


MON_FRI = {0, 1, 2, 3, 4}
MON_SAT = {0, 1, 2, 3, 4, 5}  # USPS delivers on Saturdays.


def _window(order_date: date, shipping: str) -> dict:
    ship_by = _add_days(order_date, DISPATCH_BUSINESS_DAYS, MON_FRI)
    lo, hi = SHIPPING_TRANSIT_DAYS.get(shipping, (2, 5))
    return {
        "ships_by": ship_by,
        "earliest": _add_days(order_date, lo, MON_SAT),
        "latest": _add_days(ship_by, hi, MON_SAT),
    }


def _normalise(text: str) -> str:
    return "".join(ch for ch in text.lower() if ch.isalnum())


def _verified(rows: list[dict], verification: str) -> bool:
    """The customer's last name or ship-to city must match the order."""
    v = _normalise(verification)
    if not v:
        return False
    row = rows[0]
    name_parts = row.get("customer", "").split()
    last_name = _normalise(name_parts[-1]) if name_parts else ""
    city = _normalise(row.get("ship_city", ""))
    return v in {last_name, city} - {""}


STATUS_MEANING = {
    "shipped": "Baked, packed and handed to USPS.",
    "packed": "Baked and packed; it goes to the post office on the next trip.",
    "baking": "In the oven right now.",
    "baked": "Baked and cooling overnight; it will be packed and shipped next.",
    "in production": "Being baked for the next shift.",
    "paid": "Received and paid; it will be baked in the next shift.",
    "open": "Received; it will be baked in the next shift.",
    "processing": "Received; it will be baked in the next shift.",
    "cancelled": "This order was cancelled.",
    "canceled": "This order was cancelled.",
    "refunded": "This order was refunded.",
    "delivered": "USPS shows it delivered.",
}


def get_order_status(order_id: str, verification: str) -> dict:
    """Look up a customer's order and say where it is.

    Always ask the customer for both their order number and their last name
    (or the city it ships to) before calling this. Never show order details
    to someone who cannot verify.

    Args:
        order_id: The Salty Pawz order number, like "SP-40312".
        verification: The customer's last name, or the ship-to city.

    Returns:
        Status, items, shipping method, gift note and the expected
        ship-by and delivery dates, or an error.
    """
    oid = order_id.strip().upper().replace(" ", "").lstrip("#")
    if oid.isdigit():
        oid = "SP-" + oid
    elif oid.startswith("SP") and not oid.startswith("SP-"):
        oid = "SP-" + oid[2:]
    orders = load_orders()
    rows = orders.get(oid)
    if rows and _ordered_at(rows[0]) > now():
        rows = None  # not placed yet at the bot's clock time
    if not rows:
        return {
            "status": "not_found",
            "message": (
                f"No order {oid} in this week's orders. Ask the customer to "
                "check the number on their Etsy receipt; if it is older, "
                "escalate to Wanda."
            ),
        }
    if not _verified(rows, verification):
        return {
            "status": "verification_failed",
            "message": (
                "The name or city does not match this order. Do not share "
                "any order details. Ask the customer to try again."
            ),
        }

    row = rows[0]
    order_date = date.fromisoformat(row["order_date"])
    status = _status_now(row, orders)
    w = _window(order_date, row.get("shipping", ""))
    current = today()

    result = {
        "status": "ok",
        "order_id": oid,
        "order_date": row["order_date"],
        "channel": row.get("channel"),
        "items": [
            {"product": r["product"], "quantity": int(r["quantity"] or 0),
             "unit_price_usd": float(r["unit_price_usd"] or 0)}
            for r in rows
        ],
        "order_total_usd": float(row.get("order_total_usd") or 0),
        "ship_to": f"{row.get('ship_city')}, {row.get('ship_state')}",
        "shipping_method": row.get("shipping"),
        "gift_note": row.get("gift_note") or None,
        "order_status": status,
        "status_meaning": STATUS_MEANING.get(
            status, "Ask Wanda what this status means."),
        "ships_by": w["ships_by"].isoformat(),
        "expected_delivery_window": (
            f"{w['earliest'].isoformat()} to {w['latest'].isoformat()}"),
        # Address labels and gift notes are printed when the box is packed.
        "can_still_change": status not in {
            "packed", "shipped", "delivered", "cancelled", "canceled",
            "refunded"},
    }
    if status in {"paid", "baking", "baked"}:
        plan = timeline(_ordered_at(row))
        result["baking_shift"] = plan["baking"].strftime("%A %B %-d, %-I:%M %p")
        result["planned_ship_date"] = plan["shipped"].date().isoformat()
    if status != "delivered" and current > w["latest"]:
        result["looks_late"] = True
        result["advice"] = (
            "Past the latest expected delivery date. Apologise, and escalate "
            "to Wanda as a late order so she can check USPS tracking."
        )
    elif status not in {"shipped", "delivered"} and current > w["ships_by"]:
        result["looks_late"] = True
        result["advice"] = "Past the ship-by date. Escalate to Wanda."
    return result


def request_order_change(
    order_id: str,
    verification: str,
    change_type: str,
    details: str,
) -> dict:
    """Ask Wanda to change an order: shipping address, gift note, or cancel.

    The bot never edits orders itself. This checks the order can still
    change and puts the request in Wanda's queue.

    Args:
        order_id: The order number, like "SP-40325".
        verification: The customer's last name, or the ship-to city.
        change_type: "address", "gift_note", "cancel" or "other".
        details: The new address, the gift note text, or what to change.

    Returns:
        Whether the request was queued, and what to tell the customer.
    """
    order = get_order_status(order_id, verification)
    if order["status"] != "ok":
        return order
    if not order["can_still_change"]:
        ticket = escalate_to_wanda(
            category="order_change_after_ship",
            summary=(f"Customer asked to change {change_type} on "
                     f"{order['order_id']} but it is already "
                     f"{order['order_status']}. Details: {details}"),
            order_id=order["order_id"],
            urgency="high",
        )
        return {
            "status": "too_late",
            "order_status": order["order_status"],
            "message": (
                "This order has already left the kitchen, so it can't be "
                "changed. Wanda has been told and will follow up."
            ),
            "ticket_id": ticket["ticket_id"],
        }
    ticket = escalate_to_wanda(
        category=f"order_change_{change_type}",
        summary=f"Change {change_type} on {order['order_id']}: {details}",
        order_id=order["order_id"],
        urgency="high",
    )
    return {
        "status": "queued",
        "message": (
            "Request sent to Wanda. She applies changes before the order "
            "is packed and will confirm."
        ),
        "ticket_id": ticket["ticket_id"],
    }


def estimate_delivery(
    shipping_method: str,
    need_by_date: str = "",
    order_date: str = "",
) -> dict:
    """Estimate when a new order would arrive, and if it beats a deadline.

    Use for "will it arrive by ...?" questions before someone orders.

    Args:
        shipping_method: "USPS Priority" or "USPS Ground Advantage".
        need_by_date: Optional deadline, YYYY-MM-DD.
        order_date: Optional order date, YYYY-MM-DD. Defaults to today.

    Returns:
        The ship-by date, the delivery window, and whether it makes the
        deadline ("yes", "maybe" or "no").
    """
    method = ("USPS Priority" if "prior" in shipping_method.lower()
              else "USPS Ground Advantage")
    start = date.fromisoformat(order_date) if order_date else today()
    w = _window(start, method)
    result = {
        "status": "ok",
        "shipping_method": method,
        "order_date": start.isoformat(),
        "ships_by": w["ships_by"].isoformat(),
        "delivery_window": (
            f"{w['earliest'].isoformat()} to {w['latest'].isoformat()}"),
        "note": "Baked to order; ships within 3 business days, US only.",
    }
    if need_by_date:
        deadline = date.fromisoformat(need_by_date)
        if w["latest"] <= deadline:
            verdict = "yes"
        elif w["earliest"] > deadline:
            verdict = "no"
        else:
            verdict = "maybe"
        result["need_by_date"] = need_by_date
        result["makes_deadline"] = verdict
        if verdict != "yes" and method != "USPS Priority":
            result["tip"] = "Try USPS Priority for a faster window."
    return result
