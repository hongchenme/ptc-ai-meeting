"""Generate a synthetic week of Salty Pawz orders (Mon Nov 2 to Sun Nov 8, 2026).

The data is made up, but shaped to match the case:
- 151 orders, ids SP-40312 to SP-40462, in the Evidence C column layout.
- The first 5 rows are the rows printed in the case.
- Sales mix by revenue: Party Pooch 45%, Lamb Lovies 32%, Chicken Cuties 18%,
  Bison Bites 5%.
- Nearly half ship to North Carolina, the rest mostly up and down the East
  Coast. About half are repeat customers. About 1 in 7 has a gift note.
- 19 orders arrive between Monday evening and Tuesday 6am.
- Status is what the order would show at export time (end of Sunday Nov 8),
  worked out from the kitchen schedule in salty_pawz_agent/schedule.py.
- Some inbox senders (Evidence B) have orders, so the demo can look them up,
  for example Hannah L.'s SP-40325.

    python scripts/generate_synthetic_orders.py
"""

from __future__ import annotations

import csv
import random
import sys
from collections import Counter
from datetime import date, datetime, time, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from salty_pawz_agent.schedule import status_at  # noqa: E402

OUT = ROOT / "data" / "orders_synthetic_week_of_2026-11-02.csv"
EXPORT_AT = datetime(2026, 11, 8, 23, 59)
WEEK_START = date(2026, 11, 2)
FIRST_ID = 40312
TOTAL = 151
SEED = 10

COLUMNS = [
    "order_id", "order_date", "order_time", "channel", "customer",
    "repeat_customer", "product", "quantity", "unit_price_usd",
    "order_total_usd", "ship_city", "ship_state", "shipping", "gift_note",
    "status",
]

PRICES = {"Party Pooch": 20, "Lamb Lovies": 24, "Chicken Cuties": 15,
          "Bison Bites": 21}
# Revenue share / price gives the share of pouches.
REVENUE_SHARE = {"Party Pooch": 0.45, "Lamb Lovies": 0.32,
                 "Chicken Cuties": 0.18, "Bison Bites": 0.05}

NC_CITIES = ["Raleigh", "Charlotte", "Durham", "Greensboro", "Wilmington",
             "Asheville", "Chapel Hill", "Cary", "Nags Head", "Kill Devil Hills",
             "Outer Banks", "Winston-Salem", "Greenville", "Fayetteville"]
NC_CITIES.remove("Outer Banks")
OTHER_CITIES = [
    ("Brooklyn", "NY"), ("New York", "NY"), ("Richmond", "VA"),
    ("Norfolk", "VA"), ("Virginia Beach", "VA"), ("Arlington", "VA"),
    ("Charleston", "SC"), ("Columbia", "SC"), ("Atlanta", "GA"),
    ("Savannah", "GA"), ("Philadelphia", "PA"), ("Pittsburgh", "PA"),
    ("Baltimore", "MD"), ("Washington", "DC"), ("Boston", "MA"),
    ("Hoboken", "NJ"), ("Jacksonville", "FL"), ("Orlando", "FL"),
    ("Nashville", "TN"), ("Hartford", "CT"),
]
GIFT_NOTES = [
    "Happy birthday, Biscuit!", "Congrats on the new pup!",
    "Merry Christmas, Duke!", "Happy Gotcha Day, Luna!",
    "Get well soon, Max!", "Happy birthday, Bella!",
    "Thinking of you and Charlie.", "Welcome home, Pepper!",
    "Happy holidays from the Smiths!", "Good boy, Murphy!",
]
FIRST_INITIALS = "ABCDEFGHJKLMNPRSTW"
LAST_NAMES = [
    "Smith", "Johnson", "Brown", "Davis", "Miller", "Wilson", "Moore",
    "Taylor", "Anderson", "Thomas", "Jackson", "White", "Harris", "Martin",
    "Thompson", "Garcia", "Martinez", "Robinson", "Clark", "Lewis", "Walker",
    "Hall", "Allen", "Young", "King", "Wright", "Scott", "Green", "Baker",
    "Adams", "Nelson", "Carter", "Mitchell", "Perez", "Roberts", "Turner",
    "Phillips", "Campbell", "Parker", "Evans", "Edwards", "Collins",
    "Stewart", "Morris", "Murphy", "Cook", "Rogers", "Morgan", "Cooper",
    "Reed", "Bailey", "Bell", "Kelly", "Howard", "Ward", "Cox", "Diaz",
    "Richardson", "Wood", "Watson", "Brooks", "Bennett", "Gray", "Hughes",
    "Price", "Sanders", "Patel", "Nguyen", "Kim", "Chen", "Lopez", "Rivera",
]

# Rows printed in the case (Evidence C).
CASE_ROWS = [
    ["SP-40312", "2026-11-02", "06:11", "Etsy", "Q. Harris", "yes",
     "Party Pooch", 1, 20, 20, "Raleigh", "NC", "USPS Ground Advantage", ""],
    ["SP-40313", "2026-11-02", "07:04", "Website via Etsy", "B. Nguyen", "yes",
     "Party Pooch", 1, 20, 20, "Brooklyn", "NY", "USPS Priority",
     "Congrats on the new pup!"],
    ["SP-40314", "2026-11-02", "07:21", "Etsy", "I. Garcia", "yes",
     "Party Pooch", 1, 20, 20, "Wilmington", "NC", "USPS Ground Advantage", ""],
    ["SP-40315", "2026-11-02", "07:57", "Etsy", "W. Hall", "no",
     "Lamb Lovies", 1, 24, 24, "Greensboro", "NC", "USPS Ground Advantage",
     "Congrats on the new pup!"],
    ["SP-40316", "2026-11-02", "09:03", "Etsy", "K. Wilson", "no",
     "Party Pooch", 2, 20, 40, "Brooklyn", "NY", "USPS Ground Advantage",
     "Happy birthday, Biscuit!"],
]

# Inbox senders who have an order this week: (order_id, customer, city,
# state, product, overrides). Times are set so the story holds.
PLANTED = {
    "SP-40325": dict(customer="H. Lee", ship_city="Pittsburgh",
                     ship_state="PA", product="Party Pooch", quantity=1,
                     repeat_customer="no", gift_note=""),
    "SP-40327": dict(customer="T. Holt", ship_city="Charlotte",
                     ship_state="NC", product="Lamb Lovies", quantity=1,
                     repeat_customer="no", gift_note=""),
    "SP-40329": dict(customer="K. Moore", ship_city="Raleigh",
                     ship_state="NC", product="Lamb Lovies", quantity=1,
                     repeat_customer="yes", gift_note=""),
    "SP-40335": dict(customer="E. Russo", ship_city="Richmond",
                     ship_state="VA", product="Lamb Lovies", quantity=2,
                     repeat_customer="yes", gift_note=""),
    "SP-40360": dict(customer="M. Flores", ship_city="Savannah",
                     ship_state="GA", product="Lamb Lovies", quantity=1,
                     repeat_customer="yes", gift_note=""),
}

# Orders per day, Mon..Sun (sums to 151).
PER_DAY = [24, 23, 21, 22, 20, 21, 20]


def order_times(rng: random.Random) -> list[datetime]:
    """Order timestamps for the week, with 19 overnight before Tue 6am."""
    stamps = [datetime.strptime(f"{r[1]} {r[2]}", "%Y-%m-%d %H:%M")
              for r in CASE_ROWS]
    for i, n in enumerate(PER_DAY):
        day = WEEK_START + timedelta(days=i)
        have = sum(1 for s in stamps if s.date() == day)
        for _ in range(n - have):
            if i == 0:
                # Monday: daytime only after the case rows; the evening
                # rush counts toward Tuesday's "19 overnight".
                minute = rng.randint(9 * 60 + 10, 17 * 60 + 59)
            elif i == 1 and sum(1 for s in stamps
                                if day == s.date() and s.hour < 6) < 13:
                minute = rng.randint(0, 5 * 60 + 59)
            else:
                minute = int(rng.triangular(6 * 60, 23 * 60 + 59, 20 * 60))
            stamps.append(datetime.combine(day, time()) + timedelta(minutes=minute))
    # Six Monday-evening orders (18:00-23:59) complete the overnight 19.
    monday_day = [s for s in stamps if s.date() == WEEK_START and s.hour < 18
                  and s.strftime("%H:%M") not in {r[2] for r in CASE_ROWS}]
    for s in rng.sample(monday_day, 6):
        stamps.remove(s)
        stamps.append(datetime.combine(WEEK_START, time())
                      + timedelta(minutes=rng.randint(18 * 60, 23 * 60 + 59)))
    return sorted(stamps)


def main() -> None:
    rng = random.Random(SEED)
    stamps = order_times(rng)
    assert len(stamps) == TOTAL

    pouch_weights = {p: REVENUE_SHARE[p] / PRICES[p] for p in PRICES}
    products, weights = zip(*pouch_weights.items())
    used_names = {r[4] for r in CASE_ROWS} | {v["customer"] for v in PLANTED.values()}
    rows = []

    for i, ts in enumerate(stamps):
        oid = f"SP-{FIRST_ID + i}"
        if i < len(CASE_ROWS):
            r = dict(zip(COLUMNS[:-1], CASE_ROWS[i]))
        else:
            while True:
                name = f"{rng.choice(FIRST_INITIALS)}. {rng.choice(LAST_NAMES)}"
                if name not in used_names:
                    used_names.add(name)
                    break
            if rng.random() < 0.47:
                city, state = rng.choice(NC_CITIES), "NC"
            else:
                city, state = rng.choice(OTHER_CITIES)
            product = rng.choices(products, weights)[0]
            r = {
                "order_id": oid,
                "channel": "Website via Etsy" if rng.random() < 0.35 else "Etsy",
                "customer": name,
                "repeat_customer": "yes" if rng.random() < 0.5 else "no",
                "product": product,
                "quantity": rng.choices([1, 2, 3], [0.78, 0.17, 0.05])[0],
                "ship_city": city,
                "ship_state": state,
                "shipping": ("USPS Priority" if rng.random() < 0.3
                             else "USPS Ground Advantage"),
                "gift_note": (rng.choice(GIFT_NOTES) if rng.random() < 0.12
                              else ""),
            }
            r.update(PLANTED.get(oid, {}))
        r["order_id"] = oid
        r["order_date"] = ts.date().isoformat()
        r["order_time"] = ts.strftime("%H:%M")
        r["unit_price_usd"] = PRICES[r["product"]]
        r["order_total_usd"] = r["unit_price_usd"] * int(r["quantity"])
        r["status"] = status_at(ts, EXPORT_AT)
        rows.append(r)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)

    # A quick check that the shape matches the case.
    revenue = Counter()
    for r in rows:
        revenue[r["product"]] += r["order_total_usd"]
    total = sum(revenue.values())
    overnight = sum(1 for s in stamps
                    if datetime(2026, 11, 2, 18) <= s < datetime(2026, 11, 3, 6))
    print(f"Wrote {len(rows)} orders to {OUT.relative_to(ROOT)}")
    print(f"  sales ${total:,}: " + ", ".join(
        f"{p} {revenue[p] / total:.0%}" for p in PRICES))
    print(f"  NC {sum(r['ship_state'] == 'NC' for r in rows) / len(rows):.0%}, "
          f"repeat {sum(r['repeat_customer'] == 'yes' for r in rows) / len(rows):.0%}, "
          f"gift notes {sum(bool(r['gift_note']) for r in rows) / len(rows):.0%}, "
          f"overnight Mon-Tue {overnight}")
    print("  status at export: " + ", ".join(
        f"{k} {v}" for k, v in Counter(r["status"] for r in rows).items()))


if __name__ == "__main__":
    main()
