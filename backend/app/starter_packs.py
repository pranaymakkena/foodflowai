"""
Starter menus: popular dishes a restaurant can pick instead of typing its menu and recipes from scratch.

Only an Indian pack exists today. Quantities are typical per-serving amounts for a restaurant portion and the prices
are typical menu prices in rupees. They are starting points: the app labels them "suggested" and every value can be
edited afterwards on the Recipes page. Weights are in grams and volumes in millilitres; ingredients are stocked in
kg / litres / pieces, and the app converts between them.

Each dish: (key, name, category, suggested price in INR, [(ingredient, quantity, unit), ...])
"""
from typing import Dict, List, Tuple

Line = Tuple[str, float, str]
Dish = Tuple[str, str, str, float, List[Line]]

# Unit each ingredient is stocked in (recipes use g / ml / each and are converted)
INGREDIENT_UNITS: Dict[str, str] = {
    "Basmati Rice": "kg", "Chicken (bone-in)": "kg", "Chicken (boneless)": "kg", "Mutton": "kg", "Paneer": "kg",
    "Onion": "kg", "Tomato": "kg", "Potato": "kg", "Mixed Vegetables": "kg", "Spinach": "kg", "Capsicum": "kg",
    "Green Peas": "kg", "Curd (Yogurt)": "kg", "Milk": "l", "Cream": "l", "Butter": "kg", "Ghee": "kg",
    "Cooking Oil": "l", "Ginger-Garlic Paste": "kg", "Garam Masala": "kg", "Biryani Masala": "kg",
    "Chole Masala": "kg", "Pav Bhaji Masala": "kg", "Sambar Masala": "kg", "Tandoori Masala": "kg",
    "Maida (Refined Flour)": "kg", "Atta (Wheat Flour)": "kg", "Besan (Gram Flour)": "kg", "Corn Flour": "kg",
    "Sugar": "kg", "Black Lentils (Urad)": "kg", "Toor Dal": "kg", "Chickpeas (Chole)": "kg", "Rajma": "kg",
    "Dosa Batter": "kg", "Idli Batter": "kg", "Pav (Bun)": "each", "Egg": "each", "Puri Shells": "each",
    "Noodles": "kg", "Soy Sauce": "l", "Tamarind": "kg", "Mint Leaves": "kg", "Cashew Nuts": "kg",
    "Khoya (Mawa)": "kg", "Tea Leaves": "kg", "Mango Pulp": "kg", "Pistachios": "kg", "Jeera (Cumin)": "kg",
}

INDIA_DISHES: List[Dish] = [
    # --- Rice & Biryani
    ("chicken-biryani", "Chicken Biryani", "Rice & Biryani", 280, [
        ("Basmati Rice", 150, "g"), ("Chicken (bone-in)", 200, "g"), ("Onion", 80, "g"), ("Curd (Yogurt)", 50, "g"),
        ("Ghee", 15, "g"), ("Cooking Oil", 20, "ml"), ("Ginger-Garlic Paste", 15, "g"), ("Biryani Masala", 10, "g"),
        ("Mint Leaves", 5, "g")]),
    ("mutton-biryani", "Mutton Biryani", "Rice & Biryani", 360, [
        ("Basmati Rice", 150, "g"), ("Mutton", 220, "g"), ("Onion", 80, "g"), ("Curd (Yogurt)", 50, "g"),
        ("Ghee", 15, "g"), ("Cooking Oil", 20, "ml"), ("Ginger-Garlic Paste", 15, "g"), ("Biryani Masala", 10, "g"),
        ("Mint Leaves", 5, "g")]),
    ("veg-biryani", "Veg Biryani", "Rice & Biryani", 220, [
        ("Basmati Rice", 150, "g"), ("Mixed Vegetables", 150, "g"), ("Onion", 70, "g"), ("Curd (Yogurt)", 40, "g"),
        ("Ghee", 12, "g"), ("Cooking Oil", 20, "ml"), ("Ginger-Garlic Paste", 12, "g"), ("Biryani Masala", 10, "g")]),
    ("jeera-rice", "Jeera Rice", "Rice & Biryani", 120, [
        ("Basmati Rice", 150, "g"), ("Ghee", 10, "g"), ("Jeera (Cumin)", 3, "g")]),
    ("steamed-rice", "Steamed Rice", "Rice & Biryani", 90, [("Basmati Rice", 150, "g")]),
    ("veg-fried-rice", "Veg Fried Rice", "Rice & Biryani", 170, [
        ("Basmati Rice", 150, "g"), ("Mixed Vegetables", 80, "g"), ("Soy Sauce", 10, "ml"), ("Cooking Oil", 20, "ml")]),
    # --- North Indian curries
    ("butter-chicken", "Butter Chicken", "North Indian", 320, [
        ("Chicken (boneless)", 200, "g"), ("Tomato", 150, "g"), ("Butter", 25, "g"), ("Cream", 40, "ml"),
        ("Onion", 40, "g"), ("Ginger-Garlic Paste", 12, "g"), ("Garam Masala", 5, "g"), ("Cooking Oil", 15, "ml")]),
    ("chicken-tikka-masala", "Chicken Tikka Masala", "North Indian", 300, [
        ("Chicken (boneless)", 180, "g"), ("Tomato", 120, "g"), ("Onion", 80, "g"), ("Cream", 30, "ml"),
        ("Curd (Yogurt)", 40, "g"), ("Ginger-Garlic Paste", 12, "g"), ("Garam Masala", 5, "g"), ("Cooking Oil", 20, "ml")]),
    ("paneer-butter-masala", "Paneer Butter Masala", "North Indian", 280, [
        ("Paneer", 120, "g"), ("Tomato", 150, "g"), ("Butter", 20, "g"), ("Cream", 40, "ml"), ("Onion", 40, "g"),
        ("Cashew Nuts", 15, "g"), ("Ginger-Garlic Paste", 10, "g"), ("Garam Masala", 4, "g")]),
    ("palak-paneer", "Palak Paneer", "North Indian", 260, [
        ("Paneer", 120, "g"), ("Spinach", 200, "g"), ("Onion", 50, "g"), ("Tomato", 50, "g"), ("Cream", 20, "ml"),
        ("Ginger-Garlic Paste", 10, "g"), ("Cooking Oil", 15, "ml"), ("Garam Masala", 3, "g")]),
    ("dal-makhani", "Dal Makhani", "North Indian", 220, [
        ("Black Lentils (Urad)", 60, "g"), ("Rajma", 15, "g"), ("Butter", 20, "g"), ("Cream", 30, "ml"),
        ("Tomato", 80, "g"), ("Onion", 30, "g"), ("Ginger-Garlic Paste", 10, "g")]),
    ("dal-tadka", "Dal Tadka", "North Indian", 180, [
        ("Toor Dal", 80, "g"), ("Onion", 40, "g"), ("Tomato", 50, "g"), ("Ghee", 10, "g"),
        ("Jeera (Cumin)", 3, "g"), ("Ginger-Garlic Paste", 8, "g")]),
    ("chole-bhature", "Chole Bhature", "North Indian", 180, [
        ("Chickpeas (Chole)", 100, "g"), ("Onion", 60, "g"), ("Tomato", 60, "g"), ("Maida (Refined Flour)", 120, "g"),
        ("Curd (Yogurt)", 20, "g"), ("Cooking Oil", 60, "ml"), ("Chole Masala", 8, "g")]),
    ("tandoori-chicken", "Tandoori Chicken (Half)", "Tandoor & Starters", 320, [
        ("Chicken (bone-in)", 350, "g"), ("Curd (Yogurt)", 60, "g"), ("Ginger-Garlic Paste", 15, "g"),
        ("Tandoori Masala", 10, "g"), ("Cooking Oil", 10, "ml")]),
    ("paneer-tikka", "Paneer Tikka", "Tandoor & Starters", 260, [
        ("Paneer", 150, "g"), ("Curd (Yogurt)", 50, "g"), ("Capsicum", 40, "g"), ("Onion", 30, "g"),
        ("Tandoori Masala", 6, "g"), ("Cooking Oil", 10, "ml")]),
    ("chilli-chicken", "Chilli Chicken", "Indo-Chinese", 260, [
        ("Chicken (boneless)", 200, "g"), ("Capsicum", 50, "g"), ("Onion", 50, "g"), ("Soy Sauce", 15, "ml"),
        ("Cooking Oil", 30, "ml"), ("Corn Flour", 15, "g"), ("Ginger-Garlic Paste", 10, "g")]),
    ("veg-hakka-noodles", "Veg Hakka Noodles", "Indo-Chinese", 180, [
        ("Noodles", 150, "g"), ("Mixed Vegetables", 100, "g"), ("Soy Sauce", 10, "ml"), ("Cooking Oil", 20, "ml")]),
    # --- Breads
    ("butter-naan", "Butter Naan", "Breads", 60, [
        ("Maida (Refined Flour)", 100, "g"), ("Curd (Yogurt)", 15, "g"), ("Butter", 10, "g"), ("Milk", 20, "ml")]),
    ("tandoori-roti", "Tandoori Roti", "Breads", 30, [("Atta (Wheat Flour)", 70, "g")]),
    ("aloo-paratha", "Aloo Paratha", "Breads", 90, [
        ("Atta (Wheat Flour)", 90, "g"), ("Potato", 80, "g"), ("Cooking Oil", 10, "ml")]),
    # --- South Indian
    ("masala-dosa", "Masala Dosa", "South Indian", 120, [
        ("Dosa Batter", 150, "g"), ("Potato", 120, "g"), ("Onion", 40, "g"), ("Cooking Oil", 15, "ml")]),
    ("idli", "Idli (2 pcs)", "South Indian", 70, [("Idli Batter", 120, "g")]),
    ("medu-vada", "Medu Vada (2 pcs)", "South Indian", 80, [
        ("Black Lentils (Urad)", 60, "g"), ("Onion", 10, "g"), ("Cooking Oil", 40, "ml")]),
    ("sambar", "Sambar (bowl)", "South Indian", 50, [
        ("Toor Dal", 40, "g"), ("Mixed Vegetables", 60, "g"), ("Tamarind", 5, "g"), ("Sambar Masala", 6, "g"),
        ("Cooking Oil", 5, "ml")]),
    # --- Street food & snacks
    ("samosa", "Samosa (2 pcs)", "Street Food & Snacks", 50, [
        ("Maida (Refined Flour)", 60, "g"), ("Potato", 120, "g"), ("Green Peas", 20, "g"), ("Cooking Oil", 50, "ml")]),
    ("pav-bhaji", "Pav Bhaji", "Street Food & Snacks", 150, [
        ("Pav (Bun)", 2, "each"), ("Mixed Vegetables", 200, "g"), ("Tomato", 80, "g"), ("Onion", 40, "g"),
        ("Butter", 25, "g"), ("Pav Bhaji Masala", 8, "g")]),
    ("vada-pav", "Vada Pav", "Street Food & Snacks", 40, [
        ("Pav (Bun)", 1, "each"), ("Potato", 100, "g"), ("Besan (Gram Flour)", 20, "g"), ("Cooking Oil", 40, "ml")]),
    ("pani-puri", "Pani Puri (6 pcs)", "Street Food & Snacks", 60, [
        ("Puri Shells", 6, "each"), ("Potato", 40, "g"), ("Chickpeas (Chole)", 30, "g"), ("Mint Leaves", 10, "g"),
        ("Tamarind", 10, "g")]),
    ("egg-bhurji", "Egg Bhurji", "Street Food & Snacks", 90, [
        ("Egg", 2, "each"), ("Onion", 40, "g"), ("Tomato", 30, "g"), ("Cooking Oil", 15, "ml")]),
    # --- Thali
    ("veg-thali", "Veg Thali", "Thali", 250, [
        ("Basmati Rice", 100, "g"), ("Atta (Wheat Flour)", 70, "g"), ("Toor Dal", 40, "g"),
        ("Mixed Vegetables", 120, "g"), ("Paneer", 50, "g"), ("Curd (Yogurt)", 60, "g"), ("Cooking Oil", 15, "ml")]),
    # --- Desserts
    ("gulab-jamun", "Gulab Jamun (2 pcs)", "Desserts", 80, [
        ("Khoya (Mawa)", 50, "g"), ("Sugar", 60, "g"), ("Maida (Refined Flour)", 10, "g"), ("Ghee", 30, "g")]),
    ("rasmalai", "Rasmalai (2 pcs)", "Desserts", 120, [
        ("Milk", 200, "ml"), ("Sugar", 30, "g"), ("Paneer", 80, "g"), ("Pistachios", 2, "g")]),
    # --- Beverages
    ("masala-chai", "Masala Chai", "Beverages", 30, [
        ("Milk", 100, "ml"), ("Tea Leaves", 3, "g"), ("Sugar", 10, "g")]),
    ("sweet-lassi", "Sweet Lassi", "Beverages", 70, [("Curd (Yogurt)", 200, "g"), ("Sugar", 25, "g")]),
    ("mango-lassi", "Mango Lassi", "Beverages", 90, [
        ("Curd (Yogurt)", 150, "g"), ("Mango Pulp", 100, "g"), ("Sugar", 15, "g")]),
]


def dishes_for(market: str) -> List[Dish]:
    return INDIA_DISHES if market == "IN" else []


def _check() -> None:
    """Catch typos in the data at import time (also run by a test)."""
    keys = set()
    for key, name, cat, price, lines in INDIA_DISHES:
        assert key not in keys, f"duplicate key {key}"
        keys.add(key)
        assert price > 0 and lines, key
        for ing, qty, unit in lines:
            assert ing in INGREDIENT_UNITS, f"{key}: unknown ingredient {ing}"
            assert qty > 0 and unit in ("g", "ml", "each"), f"{key}: bad line {ing}"
            stock = INGREDIENT_UNITS[ing]
            assert (unit == "g" and stock == "kg") or (unit == "ml" and stock == "l") or (unit == "each" == stock), \
                f"{key}: {ing} recipe unit {unit} doesn't match stock unit {stock}"


_check()
