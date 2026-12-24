/**
 * Indian restaurant menu items and ingredients for quick-select (India accounts only).
 *
 * Ingredient names match the starter-menu recipes on the server, so picking "Onion" here and adding
 * "Chicken Biryani" from the dish list share one ingredient. Prices are typical wholesale rupee prices
 * per kg / litre / piece and are only a starting point: change them to what your suppliers charge.
 * Menu prices are typical restaurant prices in rupees.
 */
export const INDIA_INGREDIENT_CATEGORIES = [
  'Rice, Flours & Batters', 'Dals & Pulses', 'Vegetables & Herbs', 'Dairy',
  'Meat, Fish & Eggs', 'Spices & Masalas', 'Oils & Ghee', 'Sweeteners, Nuts & Others',
];

const I = (name, unit, unit_cost, category) => ({ name, unit, unit_cost, category });

export const INDIA_INGREDIENTS = [
  // Rice, flours & batters
  I('Basmati Rice', 'kg', 110, 'Rice, Flours & Batters'),
  I('Sona Masoori Rice', 'kg', 60, 'Rice, Flours & Batters'),
  I('Atta (Wheat Flour)', 'kg', 40, 'Rice, Flours & Batters'),
  I('Maida (Refined Flour)', 'kg', 45, 'Rice, Flours & Batters'),
  I('Besan (Gram Flour)', 'kg', 90, 'Rice, Flours & Batters'),
  I('Rava (Semolina)', 'kg', 50, 'Rice, Flours & Batters'),
  I('Poha (Flattened Rice)', 'kg', 60, 'Rice, Flours & Batters'),
  I('Corn Flour', 'kg', 80, 'Rice, Flours & Batters'),
  I('Noodles', 'kg', 120, 'Rice, Flours & Batters'),
  I('Dosa Batter', 'kg', 60, 'Rice, Flours & Batters'),
  I('Idli Batter', 'kg', 60, 'Rice, Flours & Batters'),
  I('Pav (Bun)', 'pcs', 4, 'Rice, Flours & Batters'),
  I('Puri Shells', 'pcs', 1, 'Rice, Flours & Batters'),
  // Dals & pulses
  I('Toor Dal', 'kg', 150, 'Dals & Pulses'),
  I('Moong Dal', 'kg', 120, 'Dals & Pulses'),
  I('Masoor Dal', 'kg', 100, 'Dals & Pulses'),
  I('Chana Dal', 'kg', 90, 'Dals & Pulses'),
  I('Black Lentils (Urad)', 'kg', 130, 'Dals & Pulses'),
  I('Chickpeas (Chole)', 'kg', 100, 'Dals & Pulses'),
  I('Rajma', 'kg', 140, 'Dals & Pulses'),
  // Vegetables & herbs
  I('Onion', 'kg', 35, 'Vegetables & Herbs'),
  I('Tomato', 'kg', 30, 'Vegetables & Herbs'),
  I('Potato', 'kg', 30, 'Vegetables & Herbs'),
  I('Green Chilli', 'kg', 60, 'Vegetables & Herbs'),
  I('Ginger', 'kg', 120, 'Vegetables & Herbs'),
  I('Garlic', 'kg', 200, 'Vegetables & Herbs'),
  I('Ginger-Garlic Paste', 'kg', 150, 'Vegetables & Herbs'),
  I('Capsicum', 'kg', 60, 'Vegetables & Herbs'),
  I('Spinach', 'kg', 40, 'Vegetables & Herbs'),
  I('Cauliflower', 'kg', 40, 'Vegetables & Herbs'),
  I('Green Peas', 'kg', 80, 'Vegetables & Herbs'),
  I('Carrot', 'kg', 45, 'Vegetables & Herbs'),
  I('Mixed Vegetables', 'kg', 50, 'Vegetables & Herbs'),
  I('Coriander Leaves', 'kg', 80, 'Vegetables & Herbs'),
  I('Mint Leaves', 'kg', 100, 'Vegetables & Herbs'),
  I('Curry Leaves', 'kg', 100, 'Vegetables & Herbs'),
  I('Lemon', 'pcs', 5, 'Vegetables & Herbs'),
  // Dairy
  I('Milk', 'l', 56, 'Dairy'),
  I('Curd (Yogurt)', 'kg', 70, 'Dairy'),
  I('Paneer', 'kg', 340, 'Dairy'),
  I('Butter', 'kg', 520, 'Dairy'),
  I('Ghee', 'kg', 600, 'Dairy'),
  I('Cream', 'l', 220, 'Dairy'),
  I('Khoya (Mawa)', 'kg', 400, 'Dairy'),
  I('Cheese', 'kg', 450, 'Dairy'),
  // Meat, fish & eggs
  I('Chicken (bone-in)', 'kg', 220, 'Meat, Fish & Eggs'),
  I('Chicken (boneless)', 'kg', 320, 'Meat, Fish & Eggs'),
  I('Mutton', 'kg', 750, 'Meat, Fish & Eggs'),
  I('Fish (Surmai)', 'kg', 650, 'Meat, Fish & Eggs'),
  I('Prawns', 'kg', 600, 'Meat, Fish & Eggs'),
  I('Egg', 'pcs', 6, 'Meat, Fish & Eggs'),
  // Spices & masalas
  I('Jeera (Cumin)', 'kg', 400, 'Spices & Masalas'),
  I('Turmeric Powder', 'kg', 250, 'Spices & Masalas'),
  I('Red Chilli Powder', 'kg', 350, 'Spices & Masalas'),
  I('Coriander Powder', 'kg', 220, 'Spices & Masalas'),
  I('Garam Masala', 'kg', 600, 'Spices & Masalas'),
  I('Biryani Masala', 'kg', 700, 'Spices & Masalas'),
  I('Chole Masala', 'kg', 600, 'Spices & Masalas'),
  I('Pav Bhaji Masala', 'kg', 600, 'Spices & Masalas'),
  I('Sambar Masala', 'kg', 400, 'Spices & Masalas'),
  I('Tandoori Masala', 'kg', 600, 'Spices & Masalas'),
  I('Mustard Seeds', 'kg', 150, 'Spices & Masalas'),
  I('Salt', 'kg', 25, 'Spices & Masalas'),
  // Oils & ghee
  I('Cooking Oil', 'l', 150, 'Oils & Ghee'),
  I('Mustard Oil', 'l', 180, 'Oils & Ghee'),
  I('Coconut Oil', 'l', 250, 'Oils & Ghee'),
  // Sweeteners, nuts & others
  I('Sugar', 'kg', 45, 'Sweeteners, Nuts & Others'),
  I('Jaggery', 'kg', 70, 'Sweeteners, Nuts & Others'),
  I('Tea Leaves', 'kg', 400, 'Sweeteners, Nuts & Others'),
  I('Tamarind', 'kg', 150, 'Sweeteners, Nuts & Others'),
  I('Cashew Nuts', 'kg', 900, 'Sweeteners, Nuts & Others'),
  I('Pistachios', 'kg', 1600, 'Sweeteners, Nuts & Others'),
  I('Mango Pulp', 'kg', 180, 'Sweeteners, Nuts & Others'),
  I('Soy Sauce', 'l', 200, 'Sweeteners, Nuts & Others'),
];

const M = (dish_name, category, selling_price, cost_per_serving) => ({ dish_name, category, selling_price, cost_per_serving });

// Categories use the shared CATEGORY_META keys so labels and emoji work on every screen
export const INDIA_MENU_ITEMS = [
  M('Chicken Biryani', 'main', 280, 95), M('Mutton Biryani', 'main', 360, 140), M('Veg Biryani', 'main', 220, 70),
  M('Butter Chicken', 'main', 320, 110), M('Paneer Butter Masala', 'main', 280, 90), M('Palak Paneer', 'main', 260, 80),
  M('Dal Makhani', 'main', 220, 55), M('Dal Tadka', 'main', 180, 40), M('Chole Bhature', 'main', 180, 50),
  M('Veg Thali', 'main', 250, 85), M('Jeera Rice', 'side', 120, 30), M('Butter Naan', 'side', 60, 14),
  M('Tandoori Roti', 'side', 30, 6), M('Masala Dosa', 'breakfast', 120, 35), M('Idli (2 pcs)', 'breakfast', 70, 18),
  M('Medu Vada (2 pcs)', 'breakfast', 80, 20), M('Samosa (2 pcs)', 'appetizer', 50, 14), M('Paneer Tikka', 'appetizer', 260, 85),
  M('Tandoori Chicken (Half)', 'appetizer', 320, 110), M('Chilli Chicken', 'appetizer', 260, 85), M('Sambar (bowl)', 'soup', 50, 12),
  M('Gulab Jamun (2 pcs)', 'dessert', 80, 22), M('Rasmalai (2 pcs)', 'dessert', 120, 40), M('Masala Chai', 'beverage', 30, 9),
  M('Sweet Lassi', 'beverage', 70, 20), M('Mango Lassi', 'beverage', 90, 30),
];
