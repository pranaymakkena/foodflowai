// Picture for a dish or ingredient, picked from words in its name (English and common Indian names).
// First match wins, so more specific words come first. Emoji are used because they are colourful,
// work on every phone without downloads, and need no setup from the owner.

const DISH_RULES = [
  [['biryani', 'pulao', 'fried rice'], '🍛'],
  [['dosa', 'uttapam', 'pancake', 'crepe'], '🥞'],
  [['idli', 'idly'], '🍥'],
  [['vada', 'donut', 'doughnut'], '🍩'],
  [['samosa', 'momo', 'dumpling', 'empanada', 'kachori'], '🥟'],
  // Curries before breads, so "Chole Bhature" and "Paneer Butter Masala" don't all look the same
  [['chole', 'rajma', 'chana', 'beans'], '🫘'],
  [['dal', 'daal', 'lentil'], '🥣'],
  [['paneer'], '🧀'],
  [['butter chicken', 'chicken curry', 'chicken masala', 'chicken korma', 'chicken tikka masala'], '🍗'],
  [['naan', 'roti', 'chapati', 'paratha', 'kulcha', 'tortilla', 'bhature', 'puri', 'poori'], '🫓'],
  [['thali', 'combo', 'meal', 'platter'], '🍱'],
  [['burger'], '🍔'], [['pizza'], '🍕'], [['taco', 'burrito', 'quesadilla'], '🌮'],
  [['fries', 'chips'], '🍟'], [['hot dog'], '🌭'], [['sandwich', 'sub', 'wrap', 'roll'], '🥪'],
  [['salad'], '🥗'], [['soup', 'rasam', 'sambar', 'stew', 'chili'], '🍲'],
  [['pasta', 'noodle', 'spaghetti', 'mac'], '🍝'],
  [['wings', 'tandoori', 'tikka', 'fried chicken', 'chicken 65'], '🍗'],
  [['ribs', 'bbq', 'kebab', 'kabab'], '🍖'], [['steak', 'beef', 'mutton', 'lamb'], '🥩'],
  [['fish', 'prawn', 'shrimp'], '🍤'],
  [['coffee', 'latte', 'espresso', 'cappuccino'], '☕'], [['chai', 'tea'], '🍵'],
  [['lassi', 'shake', 'smoothie', 'soda', 'cola', 'lemonade', 'juice'], '🥤'],
  [['ice cream', 'kulfi', 'sundae'], '🍨'], [['cake', 'pastry', 'brownie'], '🍰'],
  [['gulab', 'jamun', 'halwa', 'kheer', 'payasam', 'dessert', 'sweet', 'ladoo', 'jalebi', 'rasgulla'], '🍮'],
  [['cookie'], '🍪'], [['egg', 'omelette', 'omelet'], '🍳'],
  [['curry', 'masala', 'makhani', 'korma', 'sabzi', 'kadai', 'vindaloo'], '🥘'],
  [['rice'], '🍚'], [['bread', 'toast', 'bun'], '🍞'],
];

const INGREDIENT_RULES = [
  [['box', 'bag', 'cup', 'lid', 'container', 'napkin', 'straw', 'packaging'], '📦'],
  [['chicken'], '🍗'], [['mutton', 'lamb', 'goat', 'beef', 'pork', 'meat', 'bacon'], '🥩'],
  [['fish', 'salmon', 'tuna'], '🐟'], [['prawn', 'shrimp'], '🦐'], [['egg'], '🥚'],
  [['paneer', 'cheese', 'khoya', 'mawa'], '🧀'], [['butter', 'ghee'], '🧈'],
  [['milk', 'cream'], '🥛'], [['curd', 'yogurt', 'yoghurt', 'dahi'], '🥣'],
  [['rice'], '🍚'], [['atta', 'flour', 'maida', 'wheat', 'besan', 'rava', 'sooji', 'semolina'], '🌾'],
  [['batter'], '🥣'], [['bread', 'bun', 'tortilla'], '🍞'], [['pasta', 'noodle'], '🍝'],
  [['dal', 'lentil', 'chana', 'chickpea', 'chole', 'rajma', 'bean', 'toor', 'urad', 'moong'], '🫘'],
  [['peas'], '🫛'], [['onion'], '🧅'], [['garlic', 'ginger'], '🧄'], [['tomato'], '🍅'], [['potato'], '🥔'],
  [['carrot'], '🥕'], [['corn'], '🌽'], [['chilli', 'chili', 'pepper', 'jalapeno'], '🌶️'],
  [['lettuce', 'spinach', 'palak', 'cabbage', 'greens'], '🥬'], [['mint', 'coriander', 'cilantro', 'herb', 'leaves', 'basil'], '🌿'],
  [['lemon', 'lime'], '🍋'], [['mushroom'], '🍄'], [['avocado'], '🥑'], [['cucumber'], '🥒'], [['coconut'], '🥥'],
  [['vegetable', 'veg', 'broccoli'], '🥦'], [['fruit', 'apple', 'banana', 'mango'], '🍎'],
  [['oil'], '🫗'], [['sugar', 'jaggery', 'honey', 'syrup'], '🍯'], [['salt'], '🧂'],
  [['masala', 'spice', 'garam', 'turmeric', 'cumin', 'jeera', 'powder'], '🌶️'],
  [['cashew', 'nut', 'almond', 'peanut'], '🥜'], [['tea leaves', 'tea'], '🍵'], [['coffee'], '☕'],
  [['sauce', 'ketchup', 'paste', 'chutney'], '🥫'], [['water', 'soda'], '💧'],
];

function match(rules, name, fallback) {
  const s = ` ${(name || '').toLowerCase()} `;
  for (const [words, icon] of rules) {
    if (words.some((w) => s.includes(w))) return icon;
  }
  return fallback;
}

export const dishIcon = (name, category) => match(DISH_RULES, `${name || ''} ${category || ''}`, '🍽️');
export const ingredientIcon = (name, storage) =>
  match(INGREDIENT_RULES, name, storage === 'frozen' ? '🧊' : storage === 'refrigerated' ? '❄️' : '🥫');
