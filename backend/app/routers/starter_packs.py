"""
Starter menus (pick dishes instead of typing menu items and recipes by hand).

  GET  /starter-packs?location_id=      dishes available for the organization's market, grouped by category
  POST /starter-packs/import            add the chosen dishes (and their recipes) to a location

Dishes already on the location's menu are skipped, never overwritten. Prices and quantities are suggestions
and can be edited afterwards.
"""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.access import get_location_or_404
from app.database import get_db
from app.markets import market_info, org_market
from app.middleware import CurrentUser, RoleRequired
from app.models.db_models import AuditLog, Ingredient, Menu, MenuItem, Recipe, User
from app.starter_packs import INGREDIENT_UNITS, dishes_for

router = APIRouter(prefix="/starter-packs", tags=["starter-packs"])


def _existing_names(db: Session, org_id: int, location_id: int) -> set:
    rows = db.query(MenuItem.dish_name).join(Menu, Menu.id == MenuItem.menu_id).filter(
        Menu.organization_id == org_id, Menu.location_id == location_id).all()
    return {(r[0] or "").strip().lower() for r in rows}


@router.get("")
@router.get("/")
def list_pack(location_id: Optional[int] = None, current_user: User = Depends(CurrentUser()),
              db: Session = Depends(get_db)):
    market = org_market(db, current_user.organization_id)
    dishes = dishes_for(market)
    have = set()
    if location_id:
        get_location_or_404(db, current_user, location_id)
        have = _existing_names(db, current_user.organization_id, location_id)
    categories: dict = {}
    for key, name, category, price, lines in dishes:
        categories.setdefault(category, []).append({
            "key": key, "name": name, "suggested_price": price, "already_added": name.strip().lower() in have,
            "ingredients": [{"name": i, "quantity": q, "unit": u} for i, q, u in lines],
        })
    return {"market": market, "currency": market_info(market)["currency"], "available": bool(dishes),
            "note": "Prices and quantities are typical starting points. Edit them to match your kitchen.",
            "categories": [{"category": c, "dishes": d} for c, d in categories.items()]}


class ImportIn(BaseModel):
    location_id: int
    dish_keys: List[str] = Field(min_length=1, max_length=100)


@router.post("/import")
def import_pack(req: ImportIn, current_user: User = Depends(RoleRequired("owner", "admin", "manager")),
                db: Session = Depends(get_db)):
    org_id = current_user.organization_id
    loc = get_location_or_404(db, current_user, req.location_id)
    market = org_market(db, org_id)
    catalog = {d[0]: d for d in dishes_for(market)}
    if not catalog:
        raise HTTPException(status_code=400, detail="There is no starter menu for your region yet.")
    unknown = [k for k in req.dish_keys if k not in catalog]
    if unknown:
        raise HTTPException(status_code=400, detail=f"Unknown dishes: {', '.join(unknown[:5])}")

    menu = db.query(Menu).filter(Menu.organization_id == org_id, Menu.location_id == loc.id).order_by(Menu.id).first()
    if not menu:
        menu = Menu(organization_id=org_id, location_id=loc.id, name="Menu")
        db.add(menu)
        db.flush()
    have = _existing_names(db, org_id, loc.id)
    ingredients = {i.name.strip().lower(): i for i in db.query(Ingredient).filter(Ingredient.organization_id == org_id).all()}

    added, skipped = [], []
    for key in dict.fromkeys(req.dish_keys):          # de-duplicate, keep order
        _, name, category, price, lines = catalog[key]
        if name.strip().lower() in have:
            skipped.append(name)
            continue
        item = MenuItem(menu_id=menu.id, dish_name=name, category=category, selling_price=price)
        db.add(item)
        db.flush()
        for ing_name, qty, unit in lines:
            ing = ingredients.get(ing_name.lower())
            if not ing:
                ing = Ingredient(organization_id=org_id, name=ing_name, unit=INGREDIENT_UNITS[ing_name])
                db.add(ing)
                db.flush()
                ingredients[ing_name.lower()] = ing
            db.add(Recipe(menu_item_id=item.id, ingredient_name=ing.name, ingredient_id=ing.id,
                          quantity=qty, unit=unit, yield_pct=100.0, waste_allowance_pct=0.0))
        have.add(name.strip().lower())
        added.append(name)
    db.add(AuditLog(organization_id=org_id, user_id=current_user.id, action="starter_pack_import",
                    entity_type="Menu", entity_id=menu.id, changes=f"{len(added)} added, {len(skipped)} skipped"))
    db.commit()
    return {"location_id": loc.id, "added": added, "skipped_existing": skipped,
            "message": f"Added {len(added)} dish(es)" + (f"; {len(skipped)} already on the menu." if skipped else ".")
                       + " Review prices, recipes and ingredient costs on the Recipes page."}
