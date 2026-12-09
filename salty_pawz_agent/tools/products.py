"""Product and policy tools. Deterministic: no AI, just the facts card."""

from __future__ import annotations

from ..knowledge import (
    ALLERGEN_SYNONYMS,
    NOT_IN_ANY_TREAT,
    POLICIES,
    PRODUCTS,
)


def _match_product(name: str) -> str | None:
    key = name.strip().lower()
    if len(key) < 3:
        return None
    for product in PRODUCTS:
        p = product.lower()
        if key == p or key in p or p.split()[0] in key:
            return product
    return None


def get_product_info(product_name: str = "") -> dict:
    """Look up a Salty Pawz treat's price, pouch contents and ingredients.

    Args:
        product_name: The treat to look up, such as "Lamb Lovies" or
            "party pooch". Leave empty to list every treat.

    Returns:
        A dict with the matching product(s), or an error if not found.
    """
    if not product_name.strip():
        return {"status": "ok", "products": PRODUCTS}
    match = _match_product(product_name)
    if match is None:
        return {
            "status": "not_found",
            "message": (
                f"No treat called '{product_name}'. Salty Pawz makes: "
                + ", ".join(PRODUCTS)
            ),
        }
    return {"status": "ok", "products": {match: PRODUCTS[match]}}


def check_allergens(allergens: list[str]) -> dict:
    """Say which treats are safe for a dog that must avoid certain foods.

    Use this for any allergy, intolerance or "my dog can't eat X" question.

    Args:
        allergens: Foods the dog must avoid, in the customer's words, for
            example ["chicken"] or ["beef", "grain"].

    Returns:
        safe_products and unsafe_products (with the reason), plus notes for
        allergens that appear in no treat, or that are unknown.
    """
    wanted = []
    unknown = []
    for raw in allergens:
        key = raw.strip().lower()
        if key.endswith(" allergy"):
            key = key[: -len(" allergy")]
        canon = ALLERGEN_SYNONYMS.get(key)
        if canon is None and key.endswith("s"):
            canon = ALLERGEN_SYNONYMS.get(key[:-1])
        if canon is None:
            unknown.append(raw)
        else:
            wanted.append(canon)

    safe, unsafe = [], {}
    for product, info in PRODUCTS.items():
        searchable = set(info["contains"]) | set(
            part.strip().lower().replace("free-range ", "")
            for part in info["ingredients"].split(",")
        )
        hits = sorted(a for a in set(wanted) if a in searchable)
        if hits:
            unsafe[product] = f"contains {', '.join(hits)}"
        else:
            safe.append(product)

    notes = []
    absent = sorted(a for a in set(wanted) if a in NOT_IN_ANY_TREAT)
    if absent:
        notes.append(f"No treat contains {', '.join(absent)}.")
    if "oats" in wanted:
        notes.append(POLICIES["grain_free"])
    if unknown:
        notes.append(
            "Not on the facts card, so check with Wanda: " + ", ".join(unknown)
        )
    notes.append(
        "For a dog with a medical condition, recommend checking with "
        "their vet."
    )
    return {
        "status": "ok",
        "allergens_checked": sorted(set(wanted)),
        "safe_products": safe,
        "unsafe_products": unsafe,
        "notes": notes,
        "needs_wanda": bool(unknown),
    }


def get_store_policy(topic: str) -> dict:
    """Look up a Salty Pawz policy.

    Args:
        topic: One of grain_free, ingredients_excluded, puppies, freshness,
            baking_and_dispatch, shipping, international, gift_notes,
            not_offered_yet, how_to_order. Use "all" to get every policy.

    Returns:
        The policy text, or the list of valid topics.
    """
    key = topic.strip().lower().replace(" ", "_").replace("-", "_")
    if key == "all":
        return {"status": "ok", "policies": POLICIES}
    aliases = {
        "grain": "grain_free", "puppy": "puppies", "fresh": "freshness",
        "shelf_life": "freshness", "canada": "international",
        "subscription": "not_offered_yet", "subscriptions": "not_offered_yet",
        "wholesale": "not_offered_yet", "discount": "not_offered_yet",
        "bulk": "not_offered_yet", "payment": "how_to_order",
        "gift_note": "gift_notes", "delivery": "shipping",
    }
    key = aliases.get(key, key)
    if key in POLICIES:
        return {"status": "ok", "topic": key, "policy": POLICIES[key]}
    return {
        "status": "not_found",
        "message": "Unknown topic.",
        "valid_topics": list(POLICIES),
    }
