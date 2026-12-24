"""
Turn forecast servings into ingredient requirements using real recipes.

purchased_qty_per_serving = recipe_qty / (yield_pct / 100) × (1 + waste_allowance_pct / 100)

Recipe units are converted into the ingredient's stocking unit. When that is not
possible (e.g. recipe says "each", ingredient is stocked in "lb"), the line is
reported as an issue instead of guessed.
"""
from collections import defaultdict
from datetime import date
from typing import Dict, Iterable, List, Optional, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.channel_mix import location_mix, takeout_share
from app.models.db_models import Ingredient, Inventory, Menu, MenuItem, Recipe
from app.units import convert, normalize_unit


def menu_items_for_location(db: Session, org_id: int, location_id: int) -> Dict[str, MenuItem]:
    """Map lowercase dish name → MenuItem. Location menu wins over other menus in the org."""
    rows = (
        db.query(MenuItem, Menu.location_id)
        .join(Menu, MenuItem.menu_id == Menu.id)
        .filter(Menu.organization_id == org_id)
        .all()
    )
    result: Dict[str, MenuItem] = {}
    for item, loc_id in sorted(rows, key=lambda r: r[1] == location_id):  # location's own last → wins
        result[item.dish_name.strip().lower()] = item
    return result


def _resolve_ingredient(db: Session, org_id: int, recipe: Recipe, cache: dict) -> Optional[Ingredient]:
    key = recipe.ingredient_id or recipe.ingredient_name.strip().lower()
    if key in cache:
        return cache[key]
    ing = None
    if recipe.ingredient_id:
        ing = db.query(Ingredient).filter(
            Ingredient.id == recipe.ingredient_id, Ingredient.organization_id == org_id).first()
    if ing is None:
        ing = db.query(Ingredient).filter(
            Ingredient.organization_id == org_id,
            func.lower(Ingredient.name) == recipe.ingredient_name.strip().lower(),
        ).first()
    cache[key] = ing
    return ing


def per_serving_purchased(recipe: Recipe) -> float:
    yield_pct = recipe.yield_pct if recipe.yield_pct and recipe.yield_pct > 0 else 100.0
    allowance = recipe.waste_allowance_pct or 0.0
    return (recipe.quantity or 0.0) / (yield_pct / 100.0) * (1 + allowance / 100.0)


def ingredient_requirements(
    db: Session, org_id: int, location_id: int,
    servings: Iterable[Tuple[date, str, float]],
) -> dict:
    """
    servings: (date, menu_item_name, servings)
    Returns requirements per ingredient plus explicit gaps.
    """
    items = menu_items_for_location(db, org_id, location_id)
    cache: dict = {}
    req: Dict[int, dict] = {}
    no_recipe = defaultdict(float)
    not_on_menu = defaultdict(float)
    issues: List[str] = []
    unmatched = defaultdict(float)
    packaging_unknown: set = set()
    mix_cache: dict = {}

    def takeout(dish: str) -> float:
        # Packaging goes with pickup and 3PD orders only. With no channel data every serving is assumed to need it
        # (over-ordering a box is cheaper than running out), and the ingredient is reported in the gaps.
        if "mix" not in mix_cache:
            mix_cache["mix"] = location_mix(db, org_id, location_id, date.today())
        share = takeout_share(mix_cache["mix"], dish)
        return 1.0 if share is None else share

    for d, name, qty in servings:
        if qty <= 0:
            continue
        mi = items.get(name.strip().lower())
        if mi is None:
            not_on_menu[name] += qty
            continue
        if not mi.recipes:
            no_recipe[mi.dish_name] += qty
            continue
        for r in mi.recipes:
            ing = _resolve_ingredient(db, org_id, r, cache)
            if ing is None:
                unmatched[r.ingredient_name] += qty
                continue
            needed_recipe_units = per_serving_purchased(r) * qty
            if ing.is_packaging:
                share = takeout(mi.dish_name)
                if 'mix' in mix_cache and not mix_cache['mix'].get('available'):
                    packaging_unknown.add(ing.name)
                needed_recipe_units *= share
            converted = convert(needed_recipe_units, r.unit, ing.unit)
            if converted is None:
                issues.append(
                    f"{mi.dish_name}: recipe uses '{r.unit}' of {ing.name} but it is stocked in "
                    f"'{ing.unit}'. Change the recipe unit so it can be converted."
                )
                continue
            row = req.setdefault(ing.id, {
                "ingredient_id": ing.id, "ingredient_name": ing.name,
                "unit": normalize_unit(ing.unit) or ing.unit, "required_qty": 0.0,
                "unit_cost": ing.unit_cost or 0.0, "used_by": set(), "by_date": defaultdict(float),
                "is_packaging": bool(ing.is_packaging),
            })
            row["required_qty"] += converted
            row["used_by"].add(mi.dish_name)
            row["by_date"][d.isoformat()] += converted

    inv = {i.ingredient_id: i for i in db.query(Inventory).filter(
        Inventory.organization_id == org_id, Inventory.location_id == location_id).all()}

    lines = []
    for ing_id, row in req.items():
        on_hand = inv[ing_id].current_stock if ing_id in inv and inv[ing_id].current_stock is not None else None
        lines.append({
            "ingredient_id": ing_id,
            "ingredient_name": row["ingredient_name"],
            "unit": row["unit"],
            "required_qty": round(row["required_qty"], 3),
            "on_hand_qty": on_hand,
            "shortfall_qty": None if on_hand is None else round(max(0.0, row["required_qty"] - on_hand), 3),
            "estimated_cost_usd": round(row["required_qty"] * row["unit_cost"], 2),
            "used_by": sorted(row["used_by"]),
            "is_packaging": row["is_packaging"],
            "by_date": {k: round(v, 3) for k, v in sorted(row["by_date"].items())},
        })
    lines.sort(key=lambda l: l["ingredient_name"].lower())
    # de-duplicate issue messages
    issues = list(dict.fromkeys(issues))
    return {
        "ingredients": lines,
        "items_without_recipe": [{"menu_item_name": k, "servings": round(v, 1)} for k, v in no_recipe.items()],
        "items_not_on_menu": [{"menu_item_name": k, "servings": round(v, 1)} for k, v in not_on_menu.items()],
        "recipe_ingredients_not_in_inventory_list": [{"ingredient_name": k, "servings": round(v, 1)} for k, v in unmatched.items()],
        "issues": issues,
        "packaging_without_channel_data": sorted(packaging_unknown),
    }
