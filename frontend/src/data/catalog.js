/**
 * Quick-select catalog for the signed-in organization's market.
 * Called inside components (not at import time) because the market is known only after login.
 */
import { USA_INGREDIENTS, USA_INGREDIENT_CATEGORIES, USA_MENU_ITEMS } from './usaMenuData';
import { INDIA_INGREDIENTS, INDIA_INGREDIENT_CATEGORIES, INDIA_MENU_ITEMS } from './indiaMenuData';
import { getMarket } from '../utils/market';

export function catalog() {
  if (getMarket() === 'IN') {
    return {
      flag: '🇮🇳', menuItems: INDIA_MENU_ITEMS, ingredients: INDIA_INGREDIENTS,
      ingredientCategories: INDIA_INGREDIENT_CATEGORIES, units: ['kg', 'g', 'l', 'ml', 'pcs'], defaultUnit: 'kg',
    };
  }
  return {
    flag: '🇺🇸', menuItems: USA_MENU_ITEMS, ingredients: USA_INGREDIENTS,
    ingredientCategories: USA_INGREDIENT_CATEGORIES, units: ['lbs', 'oz', 'fl oz', 'gal', 'pcs'], defaultUnit: 'lbs',
  };
}
