"""Address completeness. Kickoff: house number, landmark and pincode are all required."""

import re

# Pincode prefixes of the ten pilot cities in the seed data. Used to keep the `city` field
# consistent when a customer's corrected pincode belongs to a different pilot city.
CITY_BY_PREFIX = {
    "110": "Delhi",
    "226": "Lucknow",
    "302": "Jaipur",
    "400": "Mumbai",
    "411": "Pune",
    "500": "Hyderabad",
    "560": "Bengaluru",
    "600": "Chennai",
    "641": "Coimbatore",
    "800": "Patna",
}


_AREA_NUMBER = re.compile(
    r"\b(?:sector|phase|block|lane|cross|stage|main|floor|street|gali|road|ward|area)"
    r"\s*(?:no\.?)?\s*\d+|\b\d+(?:st|nd|rd|th)\b",
    re.I,
)


def pincode_format_ok(pincode: str) -> bool:
    return re.fullmatch(r"[1-9][0-9]{5}", pincode) is not None


def has_house_number(line1: str) -> bool:
    """A digit that is not just part of an area name: "Sector 21" alone is not a house number."""
    rest = _AREA_NUMBER.sub(" ", line1)
    return any(character.isdigit() for character in rest)


def missing_address_parts(fields: dict) -> list[str]:
    missing = []
    if not has_house_number(fields.get("line1") or ""):
        missing.append("line1")
    if not (fields.get("landmark") or "").strip():
        missing.append("landmark")
    if not fields.get("pincode"):
        missing.append("pincode")
    return missing


def resolve_city(pincode: str, stated: str | None, shipment_city: str) -> str:
    return stated or CITY_BY_PREFIX.get(pincode[:3]) or shipment_city
