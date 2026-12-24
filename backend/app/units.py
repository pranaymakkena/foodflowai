"""
Food-service unit conversion (US customary + metric).

Units are grouped by dimension. Conversion only happens within a dimension:
weight <-> weight, volume <-> volume. "each" style units never convert to
weight or volume, because that needs an item-specific density/count rule.
"""
from typing import Optional

# Factor to convert 1 unit into the dimension's base unit.
_WEIGHT_TO_OZ = {
    "oz": 1.0,
    "lb": 16.0,
    "g": 1 / 28.349523125,
    "kg": 1000 / 28.349523125,
}
_VOLUME_TO_FLOZ = {
    "fl oz": 1.0,
    "tsp": 1 / 6,
    "tbsp": 0.5,
    "cup": 8.0,
    "pt": 16.0,
    "qt": 32.0,
    "gal": 128.0,
    "ml": 1 / 29.5735295625,
    "l": 1000 / 29.5735295625,
}
_COUNT = {"each": 1.0, "dozen": 12.0, "case": None}  # case size varies → not convertible

_ALIASES = {
    "lbs": "lb", "pound": "lb", "pounds": "lb", "#": "lb",
    "ounce": "oz", "ounces": "oz",
    "gram": "g", "grams": "g", "kilogram": "kg", "kgs": "kg",
    "floz": "fl oz", "fl. oz": "fl oz", "fl_oz": "fl oz", "fluid ounce": "fl oz", "fluid ounces": "fl oz",
    "teaspoon": "tsp", "tablespoon": "tbsp", "cups": "cup",
    "pint": "pt", "pints": "pt", "quart": "qt", "quarts": "qt",
    "gallon": "gal", "gallons": "gal",
    "milliliter": "ml", "millilitre": "ml", "liter": "l", "litre": "l", "liters": "l", "ltr": "l",
    "pc": "each", "pcs": "each", "piece": "each", "pieces": "each", "ea": "each", "unit": "each",
    "units": "each", "count": "each", "ct": "each",
}


def normalize_unit(unit: Optional[str]) -> Optional[str]:
    if unit is None:
        return None
    u = str(unit).strip().lower()
    return _ALIASES.get(u, u)


def dimension(unit: Optional[str]) -> Optional[str]:
    u = normalize_unit(unit)
    if u in _WEIGHT_TO_OZ:
        return "weight"
    if u in _VOLUME_TO_FLOZ:
        return "volume"
    if u in _COUNT:
        return "count"
    return None


def convert(quantity: float, from_unit: Optional[str], to_unit: Optional[str]) -> Optional[float]:
    """
    Convert quantity between units. Returns None when the conversion is not
    defined (different dimensions, unknown unit, or case-sized units).
    """
    f, t = normalize_unit(from_unit), normalize_unit(to_unit)
    if f is None or t is None:
        return None
    if f == t:
        return float(quantity)
    for table in (_WEIGHT_TO_OZ, _VOLUME_TO_FLOZ, _COUNT):
        if f in table and t in table:
            if table[f] is None or table[t] is None:
                return None
            return float(quantity) * table[f] / table[t]
    return None
