"""Tests for the deterministic tools, run against the case's own questions.

No model or API key needed:  pytest -q
"""

from __future__ import annotations

import pytest

from salty_pawz_agent.tools import (
    check_allergens,
    escalate_to_wanda,
    estimate_delivery,
    get_order_status,
    get_product_info,
    get_store_policy,
    request_order_change,
)
from salty_pawz_agent.tools.escalation import read_queue
from salty_pawz_agent.tools.orders import SYNTHETIC_CSV


@pytest.fixture(autouse=True)
def _env(tmp_path, monkeypatch):
    monkeypatch.setenv("SALTY_PAWZ_ORDERS_CSV", str(SYNTHETIC_CSV))
    monkeypatch.setenv("SALTY_PAWZ_QUEUE", str(tmp_path / "queue.jsonl"))
    monkeypatch.setenv("SALTY_PAWZ_NOW", "2026-11-03T14:00")


# --- Products and allergies (Evidence B questions, Evidence D answers) ---

def test_chicken_allergy_rules_out_party_pooch():  # messages 1 and 17
    r = check_allergens(["chicken"])
    assert set(r["safe_products"]) == {"Lamb Lovies", "Bison Bites"}
    assert "Party Pooch" in r["unsafe_products"]
    assert "Chicken Cuties" in r["unsafe_products"]


def test_beef_allergy_everything_is_safe():  # message 6
    r = check_allergens(["beef"])
    assert len(r["safe_products"]) == 4
    assert any("beef" in n for n in r["notes"])


def test_grain_is_in_every_treat():  # message 2
    r = check_allergens(["grain"])
    assert r["safe_products"] == []
    assert "Not grain-free" in get_store_policy("grain_free")["policy"]


def test_unknown_allergen_goes_to_wanda():
    r = check_allergens(["peanut"])
    assert r["needs_wanda"] is True


def test_policies():  # messages 8, 11, 15, 7
    assert "12 weeks" in get_store_policy("puppy")["policy"]
    assert "2 weeks" in get_store_policy("freshness")["policy"]
    assert "US only" in get_store_policy("canada")["policy"] or \
        "within the US only" in get_store_policy("canada")["policy"]
    assert "subscriptions" in get_store_policy("subscription")["policy"]


def test_product_lookup():
    assert get_product_info("lamb")["products"]["Lamb Lovies"]["price_usd"] == 24
    assert get_product_info("beef jerky")["status"] == "not_found"
    assert len(get_product_info()["products"]) == 4


# --- Orders (Evidence C, synthetic week) ---

def test_order_status_needs_verification():
    assert get_order_status("SP-40312", "Smith")["status"] == "verification_failed"
    assert get_order_status("SP-40312", "")["status"] == "verification_failed"


def test_order_status_by_last_name_or_city():
    r = get_order_status("sp40312", "harris")
    assert r["status"] == "ok"
    assert get_order_status("40312", "Raleigh")["status"] == "ok"


def test_unknown_order():
    assert get_order_status("SP-99999", "Harris")["status"] == "not_found"


def test_order_not_placed_yet_at_bot_clock():
    # SP-40462 comes in Sunday night; on Tuesday it doesn't exist yet.
    assert get_order_status("SP-40462", "Johnson")["status"] == "not_found"


def test_monday_order_waits_for_tuesday_bake():
    # Tue 2pm: Monday's orders are paid, baked by Jamie tonight, shipped Wed.
    r = get_order_status("SP-40312", "Harris")
    assert r["order_status"] == "paid"
    assert r["can_still_change"] is True
    assert r["baking_shift"].startswith("Tuesday November 3")
    assert r["planned_ship_date"] == "2026-11-04"
    assert r["ships_by"] == "2026-11-05"
    assert r["expected_delivery_window"] == "2026-11-04 to 2026-11-11"
    assert "looks_late" not in r


def test_status_moves_with_the_clock(monkeypatch):
    monkeypatch.setenv("SALTY_PAWZ_NOW", "2026-11-03T19:00")
    assert get_order_status("SP-40312", "Harris")["order_status"] == "baking"
    monkeypatch.setenv("SALTY_PAWZ_NOW", "2026-11-03T23:00")
    assert get_order_status("SP-40312", "Harris")["order_status"] == "baked"
    monkeypatch.setenv("SALTY_PAWZ_NOW", "2026-11-04T09:00")
    r = get_order_status("SP-40312", "Harris")
    assert r["order_status"] == "packed" and r["can_still_change"] is False
    monkeypatch.setenv("SALTY_PAWZ_NOW", "2026-11-04T12:00")
    assert get_order_status("SP-40312", "Harris")["order_status"] == "shipped"


def test_after_the_week_uses_export_status_and_flags_late(monkeypatch):
    monkeypatch.setenv("SALTY_PAWZ_NOW", "2026-11-20T12:00")
    r = get_order_status("SP-40312", "Harris")
    assert r["order_status"] == "shipped"
    assert r["looks_late"] is True


def test_address_change_before_packing_is_queued():  # message 13
    r = request_order_change("SP-40325", "Lee", "address", "412 Forbes Ave")
    assert r["status"] == "queued"
    q = read_queue()
    assert q[0]["category"] == "order_change_address"
    assert "412 Forbes Ave" in q[0]["summary"]


def test_change_after_shipping_is_refused_and_flagged(monkeypatch):
    monkeypatch.setenv("SALTY_PAWZ_NOW", "2026-11-05T12:00")
    r = request_order_change("SP-40313", "Nguyen", "gift_note", "Hi!")
    assert r["status"] == "too_late"
    assert read_queue()[0]["category"] == "order_change_after_ship"


def test_birthday_deadline_for_the_10th():  # message 3, sent Tue Nov 3
    pri = estimate_delivery("USPS Priority", need_by_date="2026-11-10")
    ground = estimate_delivery("Ground Advantage", need_by_date="2026-11-10")
    assert pri["ships_by"] == "2026-11-06"
    assert pri["makes_deadline"] == "yes"
    assert ground["makes_deadline"] == "maybe"
    assert "tip" in ground


def test_synthetic_week_matches_the_case():
    import csv
    rows = list(csv.DictReader(open(SYNTHETIC_CSV)))
    assert len(rows) == 151
    assert rows[0]["order_id"] == "SP-40312" and rows[-1]["order_id"] == "SP-40462"
    nc = sum(r["ship_state"] == "NC" for r in rows) / len(rows)
    repeat = sum(r["repeat_customer"] == "yes" for r in rows) / len(rows)
    assert 0.40 <= nc <= 0.55 and 0.40 <= repeat <= 0.60


# --- Escalation ---

def test_escalation_writes_ticket():  # message 9
    r = escalate_to_wanda("wholesale_or_bulk", "Dune Dog Boutique wants 40 "
                          "pouches a month at wholesale.", urgency="normal")
    assert r["ticket_id"].startswith("WQ-")
    assert read_queue()[0]["category"] == "wholesale_or_bulk"


def test_unknown_category_falls_back_to_other():
    escalate_to_wanda("made_up", "x")
    assert read_queue()[0]["category"] == "other"


def test_agent_loads():
    from salty_pawz_agent.agent import build_instruction, root_agent

    assert len(root_agent.tools) == 7
    text = build_instruction(None)
    assert "Tuesday, November 3, 2026, 2:00 PM" in text
    assert "{now}" not in text
