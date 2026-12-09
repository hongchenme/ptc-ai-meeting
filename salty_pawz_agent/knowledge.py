"""Salty Pawz product facts and store policies.

Source: Evidence D, the product facts card Wanda keeps above her desk, plus
the price list from the case. This is the single source of truth the bot
answers from: if a fact is not here, the bot does not make it up.
"""

from __future__ import annotations

PRODUCTS: dict[str, dict] = {
    "Party Pooch": {
        "price_usd": 20.00,
        "pouch": "12 treats: 4 Chicken Cuties, 4 Bison Bites, 4 Lamb Lovies",
        "ingredients": (
            "4 Chicken Cuties, 4 Bison Bites and 4 Lamb Lovies "
            "(see each treat for its ingredients)"
        ),
        "contains": ["chicken", "bison", "lamb", "oats", "egg"],
    },
    "Lamb Lovies": {
        "price_usd": 24.00,
        "pouch": "12 lamb treats",
        "ingredients": "Lamb, oat flour, egg, sweet potato, flaxseed",
        "contains": ["lamb", "oats", "egg"],
    },
    "Chicken Cuties": {
        "price_usd": 15.00,
        "pouch": "12 chicken treats",
        "ingredients": (
            "Free-range chicken, oat flour, egg, sweet potato, parsley"
        ),
        "contains": ["chicken", "oats", "egg"],
    },
    "Bison Bites": {
        "price_usd": 21.00,
        "pouch": "12 bison treats",
        "ingredients": "Bison, oat flour, egg, pumpkin, rosemary",
        "contains": ["bison", "oats", "egg"],
    },
}

# Ingredients the card says are in NO treat.
NOT_IN_ANY_TREAT = [
    "beef", "wheat", "corn", "soy", "preservatives", "dyes", "fillers",
]

# Words customers use, mapped to the allergen names on the card.
ALLERGEN_SYNONYMS: dict[str, str] = {
    "chicken": "chicken", "poultry": "chicken",
    "bison": "bison", "buffalo": "bison",
    "lamb": "lamb", "mutton": "lamb", "sheep": "lamb",
    "oat": "oats", "oats": "oats", "oat flour": "oats",
    "grain": "oats", "grains": "oats",
    "egg": "egg", "eggs": "egg",
    "beef": "beef", "cow": "beef",
    "wheat": "wheat", "corn": "corn", "soy": "soy",
    "flax": "flaxseed", "flaxseed": "flaxseed",
    "sweet potato": "sweet potato", "potato": "sweet potato",
    "pumpkin": "pumpkin", "rosemary": "rosemary", "parsley": "parsley",
}

POLICIES: dict[str, str] = {
    "grain_free": (
        "Not grain-free. Every treat contains oat flour. There is no wheat, "
        "corn or soy in any treat."
    ),
    "ingredients_excluded": (
        "No beef, wheat, corn, soy, preservatives, dyes or fillers in any "
        "treat. Chicken is free-range, raised without growth hormones or "
        "antibiotics; lamb and bison come from ranchers who feed only "
        "non-GMO grain."
    ),
    "puppies": (
        "Wanda recommends the treats for puppies 12 weeks and older, and "
        "asking your vet first."
    ),
    "freshness": (
        "Treats stay fresh 2 weeks at room temperature once opened, or "
        "4 weeks in the fridge."
    ),
    "baking_and_dispatch": (
        "Every order is baked to order and ships within 3 business days."
    ),
    "shipping": (
        "US only. USPS Priority (1 to 3 days) or USPS Ground Advantage "
        "(2 to 5 days), charged at cost."
    ),
    "international": (
        "Salty Pawz ships within the US only, so no international orders "
        "(including Canada) yet."
    ),
    "gift_notes": "Gift notes are free and printed on the packing slip.",
    "not_offered_yet": (
        "Not offered yet: subscriptions, wholesale pricing, bulk discounts, "
        "international shipping, and paying outside Etsy."
    ),
    "how_to_order": (
        "Orders are placed and paid on Etsy. The Salty Pawz website links "
        "to the Etsy shop."
    ),
}

# Shipping transit times in calendar-ish business days (min, max).
SHIPPING_TRANSIT_DAYS = {
    "USPS Priority": (1, 3),
    "USPS Ground Advantage": (2, 5),
}
DISPATCH_BUSINESS_DAYS = 3
