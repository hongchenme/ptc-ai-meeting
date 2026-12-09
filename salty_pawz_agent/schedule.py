"""Salty Pawz's kitchen schedule, used to work out where an order is.

From the case:
- Jamie bakes Tue, Wed, Thu 6pm to 10pm. Rosa bakes Sat and Sun 9am to 3pm.
- An order is baked in the next shift, cools overnight, and is bagged,
  labeled and boxed the next morning.
- Wanda drives boxes to the Pack & Ship. We model that as packing at
  7:45am and the 11:45am trip, Monday to Saturday.

Status flow:  paid -> baking -> baked (cooling, waiting to pack) -> packed -> shipped
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

# weekday -> (shift start, shift end). Monday is 0.
BAKE_SHIFTS = {
    1: (time(18, 0), time(22, 0)),  # Tue, Jamie
    2: (time(18, 0), time(22, 0)),  # Wed, Jamie
    3: (time(18, 0), time(22, 0)),  # Thu, Jamie
    5: (time(9, 0), time(15, 0)),   # Sat, Rosa
    6: (time(9, 0), time(15, 0)),   # Sun, Rosa
}
PACK_TIME = time(7, 45)
SHIP_TIME = time(11, 45)
SHIP_DAYS = {0, 1, 2, 3, 4, 5}  # Mon to Sat


def next_bake_shift(ordered: datetime) -> tuple[datetime, datetime]:
    """The first shift starting after the order arrives."""
    d = ordered.date()
    for _ in range(8):
        shift = BAKE_SHIFTS.get(d.weekday())
        if shift:
            start = datetime.combine(d, shift[0])
            if start >= ordered:
                return start, datetime.combine(d, shift[1])
        d += timedelta(days=1)
    raise RuntimeError("no bake shift found")  # pragma: no cover


def _next_ship_day(after: date) -> date:
    d = after + timedelta(days=1)
    while d.weekday() not in SHIP_DAYS:
        d += timedelta(days=1)
    return d


def timeline(ordered: datetime) -> dict[str, datetime]:
    """When an order is baked, packed and shipped."""
    bake_start, bake_end = next_bake_shift(ordered)
    ship_day = _next_ship_day(bake_end.date())  # cools overnight first
    return {
        "ordered": ordered,
        "baking": bake_start,
        "baked": bake_end,
        "packed": datetime.combine(ship_day, PACK_TIME),
        "shipped": datetime.combine(ship_day, SHIP_TIME),
    }


def status_at(ordered: datetime, now: datetime) -> str:
    """The order's status at a moment in time."""
    if now < ordered:
        return "not_yet_placed"
    t = timeline(ordered)
    for status in ("shipped", "packed", "baked", "baking"):
        if now >= t[status]:
            return status
    return "paid"
