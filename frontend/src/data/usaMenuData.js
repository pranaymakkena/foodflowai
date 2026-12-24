/**
 * Common USA restaurant menu items and ingredients catalog.
 * Used in Onboarding and Dashboard for quick-select suggestions.
 */

export const USA_MENU_CATEGORIES = [
  'main',
  'side',
  'dessert',
  'beverage',
  'appetizer',
  'breakfast',
  'salad',
  'soup',
  'sandwich',
  'pizza',
  'burger',
];

export const USA_MENU_ITEMS = [
  // Burgers & Sandwiches
  { dish_name: 'Classic Cheeseburger',         category: 'burger',    selling_price: 12.99, cost_per_serving: 4.50 },
  { dish_name: 'Bacon Cheeseburger',            category: 'burger',    selling_price: 14.99, cost_per_serving: 5.50 },
  { dish_name: 'Veggie Burger',                 category: 'burger',    selling_price: 11.99, cost_per_serving: 3.80 },
  { dish_name: 'Grilled Chicken Sandwich',      category: 'sandwich',  selling_price: 11.99, cost_per_serving: 3.90 },
  { dish_name: 'BLT Sandwich',                  category: 'sandwich',  selling_price: 9.99,  cost_per_serving: 3.20 },
  { dish_name: 'Turkey Club Sandwich',          category: 'sandwich',  selling_price: 11.99, cost_per_serving: 4.00 },
  { dish_name: 'Philly Cheesesteak',            category: 'sandwich',  selling_price: 13.99, cost_per_serving: 5.00 },
  { dish_name: 'Pulled Pork Sandwich',          category: 'sandwich',  selling_price: 12.99, cost_per_serving: 4.20 },
  { dish_name: 'Ruben Sandwich',                category: 'sandwich',  selling_price: 12.99, cost_per_serving: 4.50 },

  // Pizza
  { dish_name: 'Pepperoni Pizza (slice)',        category: 'pizza',     selling_price: 4.99,  cost_per_serving: 1.50 },
  { dish_name: 'Cheese Pizza (slice)',           category: 'pizza',     selling_price: 3.99,  cost_per_serving: 1.20 },
  { dish_name: 'Margherita Pizza (slice)',       category: 'pizza',     selling_price: 4.99,  cost_per_serving: 1.60 },
  { dish_name: 'BBQ Chicken Pizza (slice)',      category: 'pizza',     selling_price: 5.99,  cost_per_serving: 2.00 },
  { dish_name: 'Veggie Pizza (slice)',           category: 'pizza',     selling_price: 4.99,  cost_per_serving: 1.70 },

  // Main Courses
  { dish_name: 'Grilled Salmon',                category: 'main',      selling_price: 21.99, cost_per_serving: 8.00 },
  { dish_name: 'Grilled Chicken Breast',        category: 'main',      selling_price: 15.99, cost_per_serving: 4.80 },
  { dish_name: 'BBQ Ribs',                       category: 'main',      selling_price: 24.99, cost_per_serving: 9.00 },
  { dish_name: 'NY Strip Steak',                 category: 'main',      selling_price: 32.99, cost_per_serving: 14.00 },
  { dish_name: 'Ribeye Steak',                   category: 'main',      selling_price: 36.99, cost_per_serving: 16.00 },
  { dish_name: 'Fried Chicken',                  category: 'main',      selling_price: 14.99, cost_per_serving: 4.50 },
  { dish_name: 'Fish and Chips',                 category: 'main',      selling_price: 14.99, cost_per_serving: 5.00 },
  { dish_name: 'Mac and Cheese',                 category: 'main',      selling_price: 10.99, cost_per_serving: 2.80 },
  { dish_name: 'Spaghetti Bolognese',            category: 'main',      selling_price: 14.99, cost_per_serving: 4.50 },
  { dish_name: 'Fettuccine Alfredo',             category: 'main',      selling_price: 14.99, cost_per_serving: 3.80 },
  { dish_name: 'Chicken Alfredo',                category: 'main',      selling_price: 16.99, cost_per_serving: 5.20 },
  { dish_name: 'Shrimp Scampi',                  category: 'main',      selling_price: 19.99, cost_per_serving: 7.50 },
  { dish_name: 'Beef Tacos (3)',                  category: 'main',      selling_price: 12.99, cost_per_serving: 4.20 },
  { dish_name: 'Chicken Burrito',                category: 'main',      selling_price: 11.99, cost_per_serving: 3.80 },
  { dish_name: 'Buffalo Wings (8 pc)',           category: 'main',      selling_price: 14.99, cost_per_serving: 5.00 },
  { dish_name: 'Meatloaf',                       category: 'main',      selling_price: 13.99, cost_per_serving: 4.00 },
  { dish_name: 'Chicken Pot Pie',                category: 'main',      selling_price: 13.99, cost_per_serving: 3.90 },
  { dish_name: 'Roast Beef',                     category: 'main',      selling_price: 17.99, cost_per_serving: 6.50 },
  { dish_name: 'Chicken Tikka Masala',           category: 'main',      selling_price: 15.99, cost_per_serving: 4.80 },
  { dish_name: 'Clam Chowder',                   category: 'soup',      selling_price: 7.99,  cost_per_serving: 2.50 },

  // Breakfast
  { dish_name: 'Pancakes',                       category: 'breakfast', selling_price: 9.99,  cost_per_serving: 2.20 },
  { dish_name: 'Belgian Waffles',                category: 'breakfast', selling_price: 10.99, cost_per_serving: 2.50 },
  { dish_name: 'Eggs Benedict',                  category: 'breakfast', selling_price: 13.99, cost_per_serving: 4.20 },
  { dish_name: 'Classic Omelette',               category: 'breakfast', selling_price: 10.99, cost_per_serving: 2.80 },
  { dish_name: 'Breakfast Burrito',              category: 'breakfast', selling_price: 10.99, cost_per_serving: 3.20 },
  { dish_name: 'French Toast',                   category: 'breakfast', selling_price: 9.99,  cost_per_serving: 2.00 },
  { dish_name: 'Avocado Toast',                  category: 'breakfast', selling_price: 11.99, cost_per_serving: 3.00 },
  { dish_name: 'Bagel with Cream Cheese',        category: 'breakfast', selling_price: 5.99,  cost_per_serving: 1.50 },
  { dish_name: 'Granola Bowl with Berries',      category: 'breakfast', selling_price: 8.99,  cost_per_serving: 2.50 },

  // Salads
  { dish_name: 'Caesar Salad',                   category: 'salad',     selling_price: 11.99, cost_per_serving: 3.20 },
  { dish_name: 'Cobb Salad',                     category: 'salad',     selling_price: 14.99, cost_per_serving: 4.80 },
  { dish_name: 'Greek Salad',                    category: 'salad',     selling_price: 12.99, cost_per_serving: 3.50 },
  { dish_name: 'Garden Salad',                   category: 'salad',     selling_price: 9.99,  cost_per_serving: 2.50 },
  { dish_name: 'Chicken Caesar Salad',           category: 'salad',     selling_price: 14.99, cost_per_serving: 4.50 },

  // Soups
  { dish_name: 'Tomato Basil Soup',              category: 'soup',      selling_price: 6.99,  cost_per_serving: 1.80 },
  { dish_name: 'French Onion Soup',              category: 'soup',      selling_price: 7.99,  cost_per_serving: 2.20 },
  { dish_name: 'Chicken Noodle Soup',            category: 'soup',      selling_price: 6.99,  cost_per_serving: 1.80 },
  { dish_name: 'Beef Chili',                     category: 'soup',      selling_price: 8.99,  cost_per_serving: 2.80 },

  // Appetizers
  { dish_name: 'Mozzarella Sticks',              category: 'appetizer', selling_price: 8.99,  cost_per_serving: 2.20 },
  { dish_name: 'Onion Rings',                    category: 'appetizer', selling_price: 6.99,  cost_per_serving: 1.50 },
  { dish_name: 'Loaded Nachos',                  category: 'appetizer', selling_price: 10.99, cost_per_serving: 3.00 },
  { dish_name: 'Spinach Artichoke Dip',          category: 'appetizer', selling_price: 9.99,  cost_per_serving: 2.80 },
  { dish_name: 'Chicken Tenders (5 pc)',         category: 'appetizer', selling_price: 10.99, cost_per_serving: 3.50 },
  { dish_name: 'Garlic Bread',                   category: 'appetizer', selling_price: 4.99,  cost_per_serving: 1.00 },
  { dish_name: 'Shrimp Cocktail',                category: 'appetizer', selling_price: 12.99, cost_per_serving: 4.80 },
  { dish_name: 'Bruschetta',                     category: 'appetizer', selling_price: 8.99,  cost_per_serving: 2.00 },

  // Side Dishes
  { dish_name: 'French Fries',                   category: 'side',      selling_price: 4.99,  cost_per_serving: 1.00 },
  { dish_name: 'Sweet Potato Fries',             category: 'side',      selling_price: 5.99,  cost_per_serving: 1.50 },
  { dish_name: 'Coleslaw',                       category: 'side',      selling_price: 3.99,  cost_per_serving: 0.80 },
  { dish_name: 'Mashed Potatoes',                category: 'side',      selling_price: 4.99,  cost_per_serving: 1.20 },
  { dish_name: 'Steamed Vegetables',             category: 'side',      selling_price: 4.99,  cost_per_serving: 1.30 },
  { dish_name: 'Corn on the Cob',                category: 'side',      selling_price: 3.99,  cost_per_serving: 0.80 },
  { dish_name: 'Side Salad',                     category: 'side',      selling_price: 4.99,  cost_per_serving: 1.20 },
  { dish_name: 'Baked Beans',                    category: 'side',      selling_price: 3.99,  cost_per_serving: 0.90 },
  { dish_name: 'Rice Pilaf',                     category: 'side',      selling_price: 3.99,  cost_per_serving: 0.70 },

  // Desserts
  { dish_name: 'New York Cheesecake',            category: 'dessert',   selling_price: 7.99,  cost_per_serving: 2.20 },
  { dish_name: 'Chocolate Lava Cake',            category: 'dessert',   selling_price: 8.99,  cost_per_serving: 2.50 },
  { dish_name: 'Apple Pie',                      category: 'dessert',   selling_price: 6.99,  cost_per_serving: 1.80 },
  { dish_name: 'Brownie Sundae',                 category: 'dessert',   selling_price: 7.99,  cost_per_serving: 2.20 },
  { dish_name: 'Banana Split',                   category: 'dessert',   selling_price: 7.99,  cost_per_serving: 2.00 },
  { dish_name: 'Tiramisu',                       category: 'dessert',   selling_price: 7.99,  cost_per_serving: 2.50 },
  { dish_name: 'Creme Brulee',                   category: 'dessert',   selling_price: 8.99,  cost_per_serving: 2.00 },
  { dish_name: 'Ice Cream Sundae',               category: 'dessert',   selling_price: 6.99,  cost_per_serving: 1.80 },

  // Beverages
  { dish_name: 'Iced Coffee',                    category: 'beverage',  selling_price: 4.99,  cost_per_serving: 0.80 },
  { dish_name: 'Fresh Lemonade',                 category: 'beverage',  selling_price: 3.99,  cost_per_serving: 0.60 },
  { dish_name: 'Iced Tea',                       category: 'beverage',  selling_price: 2.99,  cost_per_serving: 0.30 },
  { dish_name: 'Milkshake',                      category: 'beverage',  selling_price: 6.99,  cost_per_serving: 1.80 },
  { dish_name: 'Smoothie',                       category: 'beverage',  selling_price: 6.99,  cost_per_serving: 1.50 },
  { dish_name: 'Orange Juice',                   category: 'beverage',  selling_price: 3.99,  cost_per_serving: 0.70 },
  { dish_name: 'Hot Coffee',                     category: 'beverage',  selling_price: 2.99,  cost_per_serving: 0.40 },
  { dish_name: 'Hot Chocolate',                  category: 'beverage',  selling_price: 3.99,  cost_per_serving: 0.60 },
];

// Category display labels and emoji
export const CATEGORY_META = {
  main:       { label: 'Main Course',  emoji: '🍽️' },
  side:       { label: 'Side Dish',    emoji: '🥗' },
  dessert:    { label: 'Dessert',      emoji: '🍰' },
  beverage:   { label: 'Beverage',     emoji: '🥤' },
  appetizer:  { label: 'Appetizer',    emoji: '🥨' },
  breakfast:  { label: 'Breakfast',    emoji: '🥞' },
  salad:      { label: 'Salad',        emoji: '🥙' },
  soup:       { label: 'Soup',         emoji: '🍲' },
  sandwich:   { label: 'Sandwich',     emoji: '🥪' },
  pizza:      { label: 'Pizza',        emoji: '🍕' },
  burger:     { label: 'Burger',       emoji: '🍔' },
};

// ────────────────────────────────────────────────────────────────────────────────
// Common USA restaurant ingredients
// ────────────────────────────────────────────────────────────────────────────────

export const USA_INGREDIENT_CATEGORIES = [
  'Proteins',
  'Produce',
  'Dairy',
  'Grains & Starches',
  'Oils & Fats',
  'Condiments & Sauces',
  'Spices & Seasonings',
  'Beverages',
];

export const USA_INGREDIENTS = [
  // Proteins
  { name: 'Chicken Breast',         unit: 'lbs', unit_cost: 3.99,  category: 'Proteins' },
  { name: 'Ground Beef (80/20)',     unit: 'lbs', unit_cost: 5.49,  category: 'Proteins' },
  { name: 'Bacon',                   unit: 'lbs', unit_cost: 6.99,  category: 'Proteins' },
  { name: 'Salmon Fillet',           unit: 'lbs', unit_cost: 9.99,  category: 'Proteins' },
  { name: 'Shrimp',                  unit: 'lbs', unit_cost: 8.99,  category: 'Proteins' },
  { name: 'Turkey (sliced)',         unit: 'lbs', unit_cost: 5.99,  category: 'Proteins' },
  { name: 'Beef Ribeye',             unit: 'lbs', unit_cost: 18.99, category: 'Proteins' },
  { name: 'Pork Ribs',               unit: 'lbs', unit_cost: 4.99,  category: 'Proteins' },
  { name: 'Tuna (canned)',           unit: 'lbs', unit_cost: 2.99,  category: 'Proteins' },
  { name: 'Eggs',                    unit: 'pcs', unit_cost: 0.25,  category: 'Proteins' },
  { name: 'Italian Sausage',         unit: 'lbs', unit_cost: 4.99,  category: 'Proteins' },
  { name: 'Pepperoni',               unit: 'lbs', unit_cost: 4.99,  category: 'Proteins' },

  // Produce
  { name: 'Romaine Lettuce',         unit: 'lbs', unit_cost: 1.99,  category: 'Produce' },
  { name: 'Tomatoes',                unit: 'lbs', unit_cost: 1.99,  category: 'Produce' },
  { name: 'Onions',                  unit: 'lbs', unit_cost: 0.89,  category: 'Produce' },
  { name: 'Garlic',                  unit: 'lbs', unit_cost: 2.49,  category: 'Produce' },
  { name: 'Bell Peppers',            unit: 'lbs', unit_cost: 1.99,  category: 'Produce' },
  { name: 'Avocado',                 unit: 'pcs', unit_cost: 1.49,  category: 'Produce' },
  { name: 'Broccoli',                unit: 'lbs', unit_cost: 1.49,  category: 'Produce' },
  { name: 'Spinach',                 unit: 'lbs', unit_cost: 2.99,  category: 'Produce' },
  { name: 'Mushrooms',               unit: 'lbs', unit_cost: 3.49,  category: 'Produce' },
  { name: 'Potatoes (Russet)',       unit: 'lbs', unit_cost: 0.79,  category: 'Produce' },
  { name: 'Sweet Potatoes',          unit: 'lbs', unit_cost: 1.29,  category: 'Produce' },
  { name: 'Corn',                    unit: 'pcs', unit_cost: 0.50,  category: 'Produce' },
  { name: 'Jalapeños',               unit: 'lbs', unit_cost: 1.99,  category: 'Produce' },
  { name: 'Celery',                  unit: 'lbs', unit_cost: 1.29,  category: 'Produce' },
  { name: 'Carrots',                 unit: 'lbs', unit_cost: 0.99,  category: 'Produce' },
  { name: 'Cucumber',                unit: 'lbs', unit_cost: 0.99,  category: 'Produce' },
  { name: 'Lemon',                   unit: 'pcs', unit_cost: 0.49,  category: 'Produce' },
  { name: 'Lime',                    unit: 'pcs', unit_cost: 0.39,  category: 'Produce' },

  // Dairy
  { name: 'Cheddar Cheese',          unit: 'lbs', unit_cost: 4.99,  category: 'Dairy' },
  { name: 'Mozzarella Cheese',       unit: 'lbs', unit_cost: 5.49,  category: 'Dairy' },
  { name: 'Parmesan Cheese',         unit: 'lbs', unit_cost: 7.99,  category: 'Dairy' },
  { name: 'Cream Cheese',            unit: 'lbs', unit_cost: 3.99,  category: 'Dairy' },
  { name: 'Heavy Cream',             unit: 'fl oz', unit_cost: 0.12, category: 'Dairy' },
  { name: 'Butter',                  unit: 'lbs', unit_cost: 4.49,  category: 'Dairy' },
  { name: 'Milk (whole)',            unit: 'gal', unit_cost: 3.99,  category: 'Dairy' },
  { name: 'Sour Cream',              unit: 'lbs', unit_cost: 2.99,  category: 'Dairy' },
  { name: 'Greek Yogurt',            unit: 'lbs', unit_cost: 3.49,  category: 'Dairy' },

  // Grains & Starches
  { name: 'All-Purpose Flour',       unit: 'lbs', unit_cost: 0.69,  category: 'Grains & Starches' },
  { name: 'White Rice',              unit: 'lbs', unit_cost: 0.89,  category: 'Grains & Starches' },
  { name: 'Spaghetti / Pasta',       unit: 'lbs', unit_cost: 1.29,  category: 'Grains & Starches' },
  { name: 'Burger Buns',             unit: 'pcs', unit_cost: 0.40,  category: 'Grains & Starches' },
  { name: 'Sandwich Bread',          unit: 'lbs', unit_cost: 1.99,  category: 'Grains & Starches' },
  { name: 'Pizza Dough',             unit: 'lbs', unit_cost: 1.49,  category: 'Grains & Starches' },
  { name: 'Tortillas (flour)',       unit: 'pcs', unit_cost: 0.25,  category: 'Grains & Starches' },
  { name: 'Oats',                    unit: 'lbs', unit_cost: 1.49,  category: 'Grains & Starches' },
  { name: 'Breadcrumbs',             unit: 'lbs', unit_cost: 1.99,  category: 'Grains & Starches' },

  // Oils & Fats
  { name: 'Vegetable Oil',           unit: 'gal', unit_cost: 8.99,  category: 'Oils & Fats' },
  { name: 'Olive Oil',               unit: 'fl oz', unit_cost: 0.50, category: 'Oils & Fats' },
  { name: 'Canola Oil',              unit: 'gal', unit_cost: 7.99,  category: 'Oils & Fats' },

  // Condiments & Sauces
  { name: 'Ketchup',                 unit: 'oz', unit_cost: 0.05,  category: 'Condiments & Sauces' },
  { name: 'Mustard',                 unit: 'oz', unit_cost: 0.04,  category: 'Condiments & Sauces' },
  { name: 'Mayonnaise',              unit: 'lbs', unit_cost: 2.49,  category: 'Condiments & Sauces' },
  { name: 'BBQ Sauce',               unit: 'oz', unit_cost: 0.08,  category: 'Condiments & Sauces' },
  { name: 'Buffalo Sauce',           unit: 'fl oz', unit_cost: 0.12, category: 'Condiments & Sauces' },
  { name: 'Ranch Dressing',          unit: 'fl oz', unit_cost: 0.15, category: 'Condiments & Sauces' },
  { name: 'Caesar Dressing',         unit: 'fl oz', unit_cost: 0.18, category: 'Condiments & Sauces' },
  { name: 'Marinara Sauce',          unit: 'oz', unit_cost: 0.10,  category: 'Condiments & Sauces' },
  { name: 'Alfredo Sauce',           unit: 'oz', unit_cost: 0.15,  category: 'Condiments & Sauces' },
  { name: 'Soy Sauce',               unit: 'fl oz', unit_cost: 0.08, category: 'Condiments & Sauces' },
  { name: 'Worcestershire Sauce',    unit: 'fl oz', unit_cost: 0.10, category: 'Condiments & Sauces' },
  { name: 'Hot Sauce',               unit: 'fl oz', unit_cost: 0.08, category: 'Condiments & Sauces' },

  // Spices & Seasonings
  { name: 'Salt',                    unit: 'lbs', unit_cost: 0.49,  category: 'Spices & Seasonings' },
  { name: 'Black Pepper',            unit: 'oz', unit_cost: 0.50,  category: 'Spices & Seasonings' },
  { name: 'Garlic Powder',           unit: 'oz', unit_cost: 0.60,  category: 'Spices & Seasonings' },
  { name: 'Onion Powder',            unit: 'oz', unit_cost: 0.50,  category: 'Spices & Seasonings' },
  { name: 'Paprika',                 unit: 'oz', unit_cost: 0.60,  category: 'Spices & Seasonings' },
  { name: 'Cumin',                   unit: 'oz', unit_cost: 0.70,  category: 'Spices & Seasonings' },
  { name: 'Italian Seasoning',       unit: 'oz', unit_cost: 0.60,  category: 'Spices & Seasonings' },
  { name: 'Cajun Seasoning',         unit: 'oz', unit_cost: 0.70,  category: 'Spices & Seasonings' },
  { name: 'Chili Powder',            unit: 'oz', unit_cost: 0.60,  category: 'Spices & Seasonings' },
  { name: 'Cinnamon',                unit: 'oz', unit_cost: 0.80,  category: 'Spices & Seasonings' },
  { name: 'Sugar',                   unit: 'lbs', unit_cost: 0.79,  category: 'Spices & Seasonings' },
  { name: 'Baking Powder',           unit: 'oz', unit_cost: 0.30,  category: 'Spices & Seasonings' },

  // Beverages (ingredients / bulk)
  { name: 'Coffee Beans',            unit: 'lbs', unit_cost: 8.99,  category: 'Beverages' },
  { name: 'Tea Bags',                unit: 'pcs', unit_cost: 0.10,  category: 'Beverages' },
  { name: 'Orange Juice (bulk)',     unit: 'gal', unit_cost: 6.99,  category: 'Beverages' },
  { name: 'Lemon Juice',             unit: 'fl oz', unit_cost: 0.08, category: 'Beverages' },
];
