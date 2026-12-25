import React, { useState, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  MapPin, BookOpen, ShoppingBasket, CheckCircle,
  Plus, Trash2, ChevronRight, AlertCircle, Loader2,
  LayoutDashboard, Search, X, ChevronDown, ChevronUp, Download,
} from 'lucide-react';
import { api, parseApiError } from '../api/api';
import StarterMenuPicker from '../components/StarterMenuPicker';
import { getMarket, marketInfo } from '../utils/market';
import {
  CATEGORY_META,
} from '../data/usaMenuData';
import { catalog } from '../data/catalog';

// ─── CSV Parser Helpers ───────────────────────────────────────────────────
function parseMenuCSV(text) {
  const lines = text.trim().split('\n');
  if (lines.length < 2) return [];
  
  const headers = lines[0].split(',').map(h => h.trim().toLowerCase());
  const dishIdx = headers.findIndex(h => h.includes('dish') || h.includes('name') || h.includes('item'));
  const categoryIdx = headers.findIndex(h => h.includes('category') || h.includes('type'));
  const priceIdx = headers.findIndex(h => h.includes('price') || h.includes('selling'));
  const costIdx = headers.findIndex(h => h.includes('cost'));
  const servingIdx = headers.findIndex(h => h.includes('serving') || h.includes('size'));

  const items = [];
  for (let i = 1; i < lines.length; i++) {
    const line = lines[i].trim();
    if (!line) continue;
    
    const cols = line.split(',').map(c => c.trim());
    if (dishIdx < 0 || !cols[dishIdx]) continue;

    items.push({
      dish_name: cols[dishIdx],
      category: categoryIdx >= 0 ? (cols[categoryIdx] || 'main').toLowerCase() : 'main',
      selling_price: priceIdx >= 0 ? parseFloat(cols[priceIdx]) || 0 : 0,
      cost_per_serving: costIdx >= 0 ? parseFloat(cols[costIdx]) || 0 : 0,
      serving_size: servingIdx >= 0 ? parseFloat(cols[servingIdx]) || 200 : 200,
    });
  }
  return items;
}

function parseIngredientsCSV(text) {
  const lines = text.trim().split('\n');
  if (lines.length < 2) return [];
  
  const headers = lines[0].split(',').map(h => h.trim().toLowerCase());
  const nameIdx = headers.findIndex(h => h.includes('ingredient') || h.includes('name') || h.includes('item'));
  const unitIdx = headers.findIndex(h => h.includes('unit'));
  const costIdx = headers.findIndex(h => h.includes('cost') || h.includes('price'));

  const items = [];
  for (let i = 1; i < lines.length; i++) {
    const line = lines[i].trim();
    if (!line) continue;
    
    const cols = line.split(',').map(c => c.trim());
    if (nameIdx < 0 || !cols[nameIdx]) continue;

    items.push({
      name: cols[nameIdx],
      unit: unitIdx >= 0 ? (cols[unitIdx] || 'lbs') : 'lbs',
      unit_cost: costIdx >= 0 ? parseFloat(cols[costIdx]) || 0 : 0,
    });
  }
  return items;
}

const STEPS = [
  { label: 'Location',    Icon: MapPin },
  { label: 'Menu',        Icon: BookOpen },
  { label: 'Ingredients', Icon: ShoppingBasket },
  { label: 'Done',        Icon: CheckCircle },
];

const inputCls  = 'w-full border border-stone-200 rounded-xl px-4 py-2.5 text-stone-900 font-semibold text-sm placeholder-stone-300 focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-100 bg-white';
const labelCls  = 'block text-[11px] font-black uppercase tracking-widest text-stone-400 mb-1.5';
const selectCls = inputCls;

// ─── Searchable quick-select + manual-entry picker ────────────────────────────

/**
 * MenuItemPicker
 * Shows a search box that filters USA_MENU_ITEMS, letting users click to add
 * pre-filled items. Users can also click "Add custom item" for a blank row.
 */
function MenuItemPicker({ items, onChange, showPresets = true }) {
  const [query, setQuery]         = useState('');
  const [activeCategory, setActiveCategory] = useState('all');
  const [showSuggestions, setShowSuggestions] = useState(true);
  const [csvError, setCSVError] = useState('');

  const categories = useMemo(() => {
    const cats = ['all', ...new Set(catalog().menuItems.map(i => i.category))];
    return cats;
  }, []);

  const filtered = useMemo(() => {
    return catalog().menuItems.filter(item => {
      const matchQ = !query || item.dish_name.toLowerCase().includes(query.toLowerCase());
      const matchC = activeCategory === 'all' || item.category === activeCategory;
      const alreadyAdded = items.some(i => i.dish_name === item.dish_name && !i._custom);
      return matchQ && matchC && !alreadyAdded;
    });
  }, [query, activeCategory, items]);

  const addPreset = (preset) => {
    onChange([...items, { ...preset, serving_size: 200, _preset: true }]);
  };

  const addCustom = () => {
    onChange([...items, { dish_name: '', category: 'main', serving_size: 200, selling_price: 0, cost_per_serving: 0, _custom: true }]);
  };

  const removeItem = (idx) => {
    onChange(items.filter((_, i) => i !== idx));
  };

  const handleItemField = (idx, field, val) => {
    const next = [...items];
    next[idx] = { ...next[idx], [field]: ['dish_name', 'category'].includes(field) ? val : parseFloat(val) || 0 };
    onChange(next);
  };

  const handleCSVUpload = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    
    const reader = new FileReader();
    reader.onload = (event) => {
      try {
        const text = event.target?.result;
        if (typeof text !== 'string') {
          setCSVError('Invalid file format');
          return;
        }
        const parsed = parseMenuCSV(text);
        if (parsed.length === 0) {
          setCSVError('No valid items found. Check CSV format.');
          return;
        }
        onChange([...items, ...parsed]);
        setCSVError('');
      } catch (e) {
        setCSVError('Failed to parse CSV file');
      }
    };
    reader.readAsText(file);
  };

  const downloadMenuTemplate = () => {
    const template = `Dish Name,Category,Selling Price,Cost Per Serving,Serving Size
Grilled Chicken,main,12.99,3.50,200
Caesar Salad,side,8.99,2.00,150
Garlic Bread,starch,3.99,1.00,100`;
    
    const blob = new Blob([template], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'menu_template.csv';
    a.click();
    window.URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-4">
      {csvError && (
        <div className="flex items-center gap-2 p-2.5 bg-red-50 border border-red-100 rounded-xl text-xs text-red-600 font-semibold">
          <AlertCircle className="w-3.5 h-3.5 flex-shrink-0" /> {csvError}
        </div>
      )}

      {/* CSV Upload Option */}
      <div className="border-2 border-dashed border-brand-300 rounded-lg p-3 bg-brand-50 hover:bg-brand-100 transition-colors">
        <label className="flex flex-col items-center gap-2 cursor-pointer">
          <div className="flex items-center gap-2 text-brand-700 font-bold text-sm">
            <Download className="w-4 h-4" /> Upload CSV
          </div>
          <input
            type="file"
            accept=".csv,.txt"
            onChange={handleCSVUpload}
            className="hidden"
          />
          <p className="text-xs text-brand-600">Click to upload menu CSV or <button type="button" onClick={downloadMenuTemplate} className="underline font-bold">download template</button></p>
        </label>
      </div>

      {/* Search & filter */}
      {showPresets && <button
        type="button"
        onClick={() => setShowSuggestions(v => !v)}
        className="w-full flex items-center justify-between px-4 py-2.5 bg-brand-50 hover:bg-brand-100 border border-brand-200 rounded-xl text-sm font-bold text-brand-700 transition-colors"
      >
        <span>{catalog().flag} Browse common menu items</span>
        {showSuggestions ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
      </button>}

      {showPresets && showSuggestions && (
        <div className="border border-stone-200 rounded-xl overflow-hidden bg-white">
          {/* Search input */}
          <div className="p-3 border-b border-stone-100">
            <div className="relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-stone-400" />
              <input
                type="text"
                placeholder="Search menu items…"
                value={query}
                onChange={e => setQuery(e.target.value)}
                className="w-full pl-9 pr-4 py-2 border border-stone-200 rounded-lg text-sm text-stone-800 placeholder-stone-400 focus:outline-none focus:border-brand-400 focus:ring-1 focus:ring-brand-100"
              />
              {query && (
                <button onClick={() => setQuery('')} className="absolute right-3 top-1/2 -translate-y-1/2 text-stone-400 hover:text-stone-600">
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>

          {/* Category tabs */}
          <div className="flex gap-1 px-3 py-2 border-b border-stone-100 overflow-x-auto scrollbar-hide">
            {categories.map(cat => {
              const meta = CATEGORY_META[cat];
              const label = cat === 'all' ? '🍽️ All' : `${meta?.emoji ?? ''} ${meta?.label ?? cat}`;
              return (
                <button
                  key={cat}
                  type="button"
                  onClick={() => setActiveCategory(cat)}
                  className={`flex-shrink-0 px-3 py-1 rounded-full text-xs font-bold transition-colors whitespace-nowrap ${
                    activeCategory === cat
                      ? 'bg-brand-500 text-white'
                      : 'bg-stone-100 text-stone-500 hover:bg-stone-200'
                  }`}
                >
                  {label}
                </button>
              );
            })}
          </div>

          {/* Suggestion chips */}
          <div className="p-3 max-h-48 overflow-y-auto">
            {filtered.length === 0 ? (
              <p className="text-stone-400 text-xs text-center py-4 font-semibold">
                {query ? `No matches for "${query}" — use "Add custom item" below` : 'All items in this category already added'}
              </p>
            ) : (
              <div className="flex flex-wrap gap-1.5">
                {filtered.map(item => (
                  <button
                    key={item.dish_name}
                    type="button"
                    onClick={() => addPreset(item)}
                    className="px-3 py-1.5 bg-stone-50 hover:bg-brand-50 border border-stone-200 hover:border-brand-300 rounded-lg text-xs font-semibold text-stone-700 hover:text-brand-700 transition-colors flex items-center gap-1"
                  >
                    <Plus className="w-3 h-3" />
                    {item.dish_name}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Added items list */}
      {items.length > 0 && (
        <div className="space-y-3">
          <p className="text-[11px] font-black uppercase tracking-widest text-stone-400">
            Your Menu Items ({items.length})
          </p>
          {items.map((item, i) => (
            <div key={i} className="p-4 bg-stone-50 rounded-xl border border-stone-100">
              <div className="flex justify-between mb-2">
                <span className="text-xs font-black text-stone-500 uppercase tracking-wider">
                  {item._preset ? (CATEGORY_META[item.category]?.emoji ?? '🍽️') + ' ' : '✏️ '}Item {i + 1}
                </span>
                <button onClick={() => removeItem(i)} className="text-red-400 hover:text-red-600 flex items-center gap-1 text-xs font-bold">
                  <Trash2 className="w-3.5 h-3.5" /> Remove
                </button>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="text"
                  placeholder="Dish name"
                  value={item.dish_name}
                  onChange={e => handleItemField(i, 'dish_name', e.target.value)}
                  className={inputCls}
                />
                <select
                  value={item.category}
                  onChange={e => handleItemField(i, 'category', e.target.value)}
                  className={selectCls}
                >
                  {Object.entries(CATEGORY_META).map(([val, meta]) => (
                    <option key={val} value={val}>{meta.emoji} {meta.label}</option>
                  ))}
                </select>
                <input
                  type="number"
                  step="any"
                  min="0"
                  placeholder={`Selling price (${marketInfo().symbol})`}
                  value={item.selling_price || ''}
                  onChange={e => handleItemField(i, 'selling_price', e.target.value)}
                  className={inputCls}
                />
                <input
                  type="number"
                  step="any"
                  min="0"
                  placeholder={`Cost per serving (${marketInfo().symbol})`}
                  value={item.cost_per_serving || ''}
                  onChange={e => handleItemField(i, 'cost_per_serving', e.target.value)}
                  className={inputCls}
                />
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Add custom item button */}
      <button
        type="button"
        onClick={addCustom}
        className="w-full py-2.5 border-2 border-dashed border-stone-200 hover:border-brand-300 text-stone-500 hover:text-brand-600 font-bold rounded-xl text-sm hover:bg-brand-50 transition-colors flex items-center justify-center gap-1.5"
      >
        <Plus className="w-4 h-4" /> Add custom item
      </button>
    </div>
  );
}

/**
 * IngredientPicker
 * Shows grouped USA ingredients with a search, let users click to add
 * pre-filled ingredients. Manual entry also available.
 */
function IngredientPicker({ ingredients, onChange, showPresets = true }) {
  const india = getMarket() === 'IN';
  const [query, setQuery]       = useState('');
  const [activeCategory, setActiveCategory] = useState('all');
  const [showSuggestions, setShowSuggestions] = useState(true);
  const [csvError, setCSVError] = useState('');

  const filtered = useMemo(() => {
    return catalog().ingredients.filter(ing => {
      const matchQ = !query || ing.name.toLowerCase().includes(query.toLowerCase());
      const matchC = activeCategory === 'all' || ing.category === activeCategory;
      const alreadyAdded = ingredients.some(i => i.name === ing.name && !i._custom);
      return matchQ && matchC && !alreadyAdded;
    });
  }, [query, activeCategory, ingredients]);

  const addPreset = (preset) => {
    const { category: _c, ...rest } = preset;
    onChange([...ingredients, { ...rest, _preset: true }]);
  };

  const addCustom = () => {
    onChange([...ingredients, { name: '', unit: india ? 'kg' : 'lbs', unit_cost: 0, _custom: true }]);
  };

  const removeIng = (idx) => onChange(ingredients.filter((_, i) => i !== idx));

  const handleIngField = (idx, field, val) => {
    const next = [...ingredients];
    next[idx] = { ...next[idx], [field]: ['name', 'unit'].includes(field) ? val : parseFloat(val) || 0 };
    onChange(next);
  };

  const units = india ? ['kg', 'g', 'l', 'ml', 'pcs'] : ['lbs', 'oz', 'fl oz', 'gal', 'pcs'];

  const handleCSVUpload = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    
    const reader = new FileReader();
    reader.onload = (event) => {
      try {
        const text = event.target?.result;
        if (typeof text !== 'string') {
          setCSVError('Invalid file format');
          return;
        }
        const parsed = parseIngredientsCSV(text);
        if (parsed.length === 0) {
          setCSVError('No valid items found. Check CSV format.');
          return;
        }
        onChange([...ingredients, ...parsed]);
        setCSVError('');
      } catch (e) {
        setCSVError('Failed to parse CSV file');
      }
    };
    reader.readAsText(file);
  };

  const downloadIngTemplate = () => {
    const template = india
      ? `Ingredient Name,Unit,Cost Per Unit
Basmati Rice,kg,110
Cooking Oil,l,150
Onion,kg,35`
      : `Ingredient Name,Unit,Cost Per Unit
Chicken Breast,lbs,4.50
Olive Oil,fl oz,0.50
Tomato,pcs,0.75`;
    
    const blob = new Blob([template], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'ingredients_template.csv';
    a.click();
    window.URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-4">
      {csvError && (
        <div className="flex items-center gap-2 p-2.5 bg-red-50 border border-red-100 rounded-xl text-xs text-red-600 font-semibold">
          <AlertCircle className="w-3.5 h-3.5 flex-shrink-0" /> {csvError}
        </div>
      )}

      {/* CSV Upload Option */}
      <div className="border-2 border-dashed border-brand-300 rounded-lg p-3 bg-brand-50 hover:bg-brand-100 transition-colors">
        <label className="flex flex-col items-center gap-2 cursor-pointer">
          <div className="flex items-center gap-2 text-brand-700 font-bold text-sm">
            <Download className="w-4 h-4" /> Upload CSV
          </div>
          <input
            type="file"
            accept=".csv,.txt"
            onChange={handleCSVUpload}
            className="hidden"
          />
          <p className="text-xs text-brand-600">Click to upload ingredients CSV or <button type="button" onClick={downloadIngTemplate} className="underline font-bold">download template</button></p>
        </label>
      </div>

      {/* Toggle suggestions */}
      {showPresets && <button
        type="button"
        onClick={() => setShowSuggestions(v => !v)}
        className="w-full flex items-center justify-between px-4 py-2.5 bg-brand-50 hover:bg-brand-100 border border-brand-200 rounded-xl text-sm font-bold text-brand-700 transition-colors"
      >
        <span>{catalog().flag} Browse common ingredients</span>
        {showSuggestions ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
      </button>}

      {showPresets && showSuggestions && (
        <div className="border border-stone-200 rounded-xl overflow-hidden bg-white">
          {/* Search */}
          <div className="p-3 border-b border-stone-100">
            <div className="relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-stone-400" />
              <input
                type="text"
                placeholder="Search ingredients…"
                value={query}
                onChange={e => setQuery(e.target.value)}
                className="w-full pl-9 pr-4 py-2 border border-stone-200 rounded-lg text-sm text-stone-800 placeholder-stone-400 focus:outline-none focus:border-brand-400 focus:ring-1 focus:ring-brand-100"
              />
              {query && (
                <button onClick={() => setQuery('')} className="absolute right-3 top-1/2 -translate-y-1/2 text-stone-400 hover:text-stone-600">
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>

          {/* Category tabs */}
          <div className="flex gap-1 px-3 py-2 border-b border-stone-100 overflow-x-auto scrollbar-hide">
            {['all', ...catalog().ingredientCategories].map(cat => (
              <button
                key={cat}
                type="button"
                onClick={() => setActiveCategory(cat)}
                className={`flex-shrink-0 px-3 py-1 rounded-full text-xs font-bold transition-colors whitespace-nowrap ${
                  activeCategory === cat
                    ? 'bg-brand-500 text-white'
                    : 'bg-stone-100 text-stone-500 hover:bg-stone-200'
                }`}
              >
                {cat === 'all' ? '🧺 All' : cat}
              </button>
            ))}
          </div>

          {/* Suggestion chips */}
          <div className="p-3 max-h-48 overflow-y-auto">
            {filtered.length === 0 ? (
              <p className="text-stone-400 text-xs text-center py-4 font-semibold">
                {query ? `No matches for "${query}"` : 'All items in this category already added'}
              </p>
            ) : (
              <div className="flex flex-wrap gap-1.5">
                {filtered.map(ing => (
                  <button
                    key={ing.name}
                    type="button"
                    onClick={() => addPreset(ing)}
                    className="px-3 py-1.5 bg-stone-50 hover:bg-brand-50 border border-stone-200 hover:border-brand-300 rounded-lg text-xs font-semibold text-stone-700 hover:text-brand-700 transition-colors flex items-center gap-1"
                  >
                    <Plus className="w-3 h-3" />
                    {ing.name}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Added ingredients list */}
      {ingredients.length > 0 && (
        <div className="space-y-3">
          <p className="text-[11px] font-black uppercase tracking-widest text-stone-400">
            Your Ingredients ({ingredients.length})
          </p>
          {ingredients.map((ing, i) => (
            <div key={i} className="p-4 bg-stone-50 rounded-xl border border-stone-100">
              <div className="flex justify-between mb-2">
                <span className="text-xs font-black text-stone-500 uppercase tracking-wider">
                  {ing._preset ? '🛒 ' : '✏️ '}Ingredient {i + 1}
                </span>
                <button onClick={() => removeIng(i)} className="text-red-400 hover:text-red-600 flex items-center gap-1 text-xs font-bold">
                  <Trash2 className="w-3.5 h-3.5" /> Remove
                </button>
              </div>
              <div className="grid grid-cols-3 gap-2">
                <input
                  type="text"
                  placeholder="Ingredient name"
                  value={ing.name}
                  onChange={e => handleIngField(i, 'name', e.target.value)}
                  className={`${inputCls} col-span-1`}
                />
                <select
                  value={ing.unit}
                  onChange={e => handleIngField(i, 'unit', e.target.value)}
                  className={`${selectCls} col-span-1`}
                >
                  {units.map(u => <option key={u} value={u}>{u}</option>)}
                </select>
                <input
                  type="number"
                  step="any"
                  min="0"
                  placeholder={`/unit`}
                  value={ing.unit_cost || ''}
                  onChange={e => handleIngField(i, 'unit_cost', e.target.value)}
                  className={`${inputCls} col-span-1`}
                />
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Manual entry button */}
      <button
        type="button"
        onClick={addCustom}
        className="w-full py-2.5 border-2 border-dashed border-stone-200 hover:border-brand-300 text-stone-500 hover:text-brand-600 font-bold rounded-xl text-sm hover:bg-brand-50 transition-colors flex items-center justify-center gap-1.5"
      >
        <Plus className="w-4 h-4" /> Add custom ingredient
      </button>
    </div>
  );
}

// ─── Main Onboarding wizard ───────────────────────────────────────────────────

export default function Onboarding() {
  const navigate = useNavigate();
  const [step, setStep]     = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError]   = useState('');
  const orgId = localStorage.getItem('organization_id');
  const india = getMarket() === 'IN';
  const [starterAdded, setStarterAdded] = useState(0);   // dishes added from the starter menu (India)

  const [formData, setFormData] = useState({
    location_name: '',
    address: '',
    avg_daily_meals: '',
    meal_periods: ['breakfast', 'lunch', 'dinner'],
    menu_name: 'Standard Menu',
    menu_items: [],
    ingredients: [],
  });

  const handleLocChange = e => setFormData(p => ({ ...p, [e.target.name]: e.target.value }));

  const toggleMealPeriod = (period) => {
    setFormData(p => {
      const next = p.meal_periods.includes(period)
        ? p.meal_periods.filter(m => m !== period)
        : [...p.meal_periods, period];
      return next.length > 0 ? { ...p, meal_periods: next } : p;
    });
  };

  const handleCreateLocation = async () => {
    setError(''); setLoading(true);
    try {
      const res = await api.post(`/organizations/${orgId}/locations`, {
        name: formData.location_name,
        address: formData.address,
        avg_daily_meals: parseInt(formData.avg_daily_meals),
        meal_periods: formData.meal_periods.join(','),
      });
      localStorage.setItem('location_id', res.data.id);
      setStep(2);
    } catch (err) {
      setError(parseApiError(err, 'Failed to create location'));
    } finally {
      setLoading(false);
    }
  };

  const handleCreateMenu = async () => {
    setError(''); setLoading(true);
    try {
      const locationId = localStorage.getItem('location_id');
      const validItems = formData.menu_items.filter(i => i.dish_name?.trim());
      if (!validItems.length && starterAdded > 0) {
        setStep(3);                       // the starter dishes were already saved with their recipes
        return;
      }
      if (!validItems.length) {
        setError('Add at least one menu item.');
        setLoading(false);
        return;
      }
      // Strip internal _preset / _custom flags before sending
      const cleanItems = validItems.map(({ _preset: _p, _custom: _c, ...rest }) => ({
        ...rest,
        recipes: [],
      }));
      await api.post('/menu/', {
        location_id: parseInt(locationId),
        name: formData.menu_name,
        items: cleanItems,
      });
      setStep(3);
    } catch (err) {
      setError(parseApiError(err, 'Failed to create menu'));
    } finally {
      setLoading(false);
    }
  };

  const handleCreateIngredients = async () => {
    setError(''); setLoading(true);
    try {
      const valid = formData.ingredients.filter(i => i.name?.trim());
      for (const ing of valid) {
        const { _preset: _p, _custom: _c, ...rest } = ing;
        await api.post('/menu/ingredients', rest);
      }
      setStep(4);
    } catch (err) {
      setError(parseApiError(err, 'Failed to save ingredients'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-surface p-4 flex items-start justify-center pt-10">
      <div className="w-full max-w-xl">

        {/* Logo */}
        <div className="text-center mb-6">
          <div className="inline-flex items-center gap-2 mb-1">
            <img src="/foodflow-logo.png" alt="FoodFlow AI" className="h-11 w-auto object-contain" />
          </div>
          <p className="text-stone-500 text-sm font-semibold">Let's get your kitchen set up</p>
        </div>

        {/* Progress steps */}
        <div className="flex gap-2 mb-6">
          {STEPS.map(({ label, Icon }, i) => {
            const n = i + 1;
            const done   = step > n;
            const active = step === n;
            return (
              <div key={label} className="flex-1 flex flex-col items-center gap-1">
                <div className={`w-8 h-8 rounded-full flex items-center justify-center transition-all ${
                  done ? 'bg-green-500 text-white' : active ? 'bg-brand-500 text-white' : 'bg-stone-200 text-stone-400'
                }`}>
                  {done ? <CheckCircle className="w-4 h-4" /> : <Icon className="w-4 h-4" />}
                </div>
                <span className={`text-[10px] font-bold ${active ? 'text-brand-500' : 'text-stone-400'}`}>{label}</span>
              </div>
            );
          })}
        </div>

        <div className="bg-white rounded-2xl border border-stone-200 shadow-sm p-7">

          {error && (
            <div className="mb-4 p-3 bg-red-50 border border-red-100 rounded-xl flex items-start gap-2">
              <AlertCircle className="w-4 h-4 text-red-500 mt-0.5 flex-shrink-0" />
              <p className="text-red-600 text-sm font-semibold">{error}</p>
            </div>
          )}

          {/* ── Step 1: Location ── */}
          {step === 1 && (
            <div className="space-y-4">
              <h2 className="text-xl font-black text-stone-900 mb-4">Set up your kitchen</h2>
              <div>
                <label className={labelCls}>Kitchen Name</label>
                <input type="text" name="location_name" value={formData.location_name} onChange={handleLocChange} required placeholder="Main Kitchen · Rooftop Cafe" className={inputCls} />
              </div>
              <div>
                <label className={labelCls}>Address</label>
                <input type="text" name="address" value={formData.address} onChange={handleLocChange} placeholder={india ? '12, 100 Feet Road, Indiranagar, Bengaluru' : '123 Main St, New York'} className={inputCls} />
              </div>
              <div>
                <label className={labelCls}>Average Daily Meals</label>
                <input type="number" name="avg_daily_meals" value={formData.avg_daily_meals} onChange={handleLocChange} required placeholder="500" className={inputCls} />
              </div>
              <div>
                <label className={labelCls}>Meal Periods</label>
                <div className="flex gap-2">
                  {[
                    { value: 'breakfast', icon: '🥞', label: 'Breakfast' },
                    { value: 'lunch',     icon: '🌞', label: 'Lunch' },
                    { value: 'dinner',    icon: '🌙', label: 'Dinner' },
                  ].map(({ value, icon, label }) => {
                    const active = formData.meal_periods.includes(value);
                    return (
                      <button
                        key={value}
                        type="button"
                        onClick={() => toggleMealPeriod(value)}
                        className={`flex-1 flex flex-col items-center gap-1 py-3 px-2 rounded-xl border-2 text-xs font-bold transition-all ${
                          active
                            ? 'bg-brand-50 border-brand-400 text-brand-600 shadow-sm'
                            : 'border-stone-200 text-stone-400 hover:border-stone-300 hover:text-stone-600'
                        }`}
                      >
                        <span className="text-xl">{icon}</span>
                        <span>{label}</span>
                        {active && <span className="text-[9px] font-black text-brand-400 uppercase tracking-wide">✓ On</span>}
                      </button>
                    );
                  })}
                </div>
                <p className="text-xs text-stone-400 mt-1.5 font-semibold">Select all that apply — at least one required</p>
              </div>
              <button
                onClick={handleCreateLocation}
                disabled={loading || !formData.location_name || !formData.avg_daily_meals}
                className="w-full bg-brand-500 hover:bg-brand-600 disabled:opacity-50 text-white font-black py-3 rounded-xl text-sm transition-colors mt-2 flex items-center justify-center gap-2"
              >
                {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <ChevronRight className="w-4 h-4" />}
                {loading ? 'Saving…' : 'Continue'}
              </button>
            </div>
          )}

          {/* ── Step 2: Menu ── */}
          {step === 2 && (
            <div className="space-y-4">
              <div>
                <h2 className="text-xl font-black text-stone-900 mb-1">Build your menu</h2>
                <p className="text-stone-400 text-sm font-semibold mb-4">
                  {india ? 'Tick the dishes you serve, or add your own items' : 'Pick from popular US dishes or add your own items'}
                </p>
              </div>

              {india && (
                <StarterMenuPicker locationId={Number(localStorage.getItem('location_id'))}
                  onAdded={(r) => setStarterAdded((n) => n + (r.added?.length || 0))} />
              )}
              {india && starterAdded > 0 && (
                <p role="status" className="text-sm font-semibold text-green-700">{starterAdded} dish{starterAdded === 1 ? '' : 'es'} added with typical recipes.</p>
              )}

              <MenuItemPicker
                items={formData.menu_items}
                showPresets={!india}
                onChange={items => setFormData(p => ({ ...p, menu_items: items }))}
              />

              <button
                onClick={handleCreateMenu}
                disabled={loading || (formData.menu_items.filter(i => i.dish_name?.trim()).length === 0 && starterAdded === 0)}
                className="w-full bg-brand-500 hover:bg-brand-600 disabled:opacity-50 text-white font-black py-3 rounded-xl text-sm transition-colors flex items-center justify-center gap-2"
              >
                {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <ChevronRight className="w-4 h-4" />}
                {loading ? 'Saving…' : `Continue with ${formData.menu_items.filter(i => i.dish_name?.trim()).length + starterAdded} item${formData.menu_items.filter(i => i.dish_name?.trim()).length + starterAdded !== 1 ? 's' : ''}`}
              </button>
            </div>
          )}

          {/* ── Step 3: Ingredients ── */}
          {step === 3 && (
            <div className="space-y-4">
              <div>
                <h2 className="text-xl font-black text-stone-900 mb-1">Add ingredients</h2>
                <p className="text-stone-400 text-sm font-semibold">
                  Optional — helps with inventory &amp; cost tracking
                </p>
              </div>

              {india && starterAdded > 0 && (
                <p className="text-sm text-stone-600 bg-stone-50 border border-stone-200 rounded-xl p-3">
                  The ingredients for your chosen dishes were added in kg and litres. Tap them below to add typical prices, or set your own prices later on the Recipes page.
                </p>
              )}
              <IngredientPicker
                ingredients={formData.ingredients}
                onChange={ings => setFormData(p => ({ ...p, ingredients: ings }))}
              />

              <div className="flex gap-2 pt-1">
                <button
                  onClick={() => setStep(4)}
                  className="flex-1 py-3 border border-stone-200 text-stone-600 font-bold rounded-xl text-sm hover:bg-stone-50 transition-colors"
                >
                  Skip
                </button>
                <button
                  onClick={handleCreateIngredients}
                  disabled={loading}
                  className="flex-1 bg-brand-500 hover:bg-brand-600 disabled:opacity-50 text-white font-black py-3 rounded-xl text-sm transition-colors flex items-center justify-center gap-2"
                >
                  {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <CheckCircle className="w-4 h-4" />}
                  {loading ? 'Saving…' : `Save${formData.ingredients.filter(i => i.name?.trim()).length > 0 ? ` (${formData.ingredients.filter(i => i.name?.trim()).length})` : ''} & Continue`}
                </button>
              </div>
            </div>
          )}

          {/* ── Step 4: Done ── */}
          {step === 4 && (
            <div className="text-center py-4">
              <div className="inline-flex items-center justify-center w-16 h-16 bg-green-100 border border-green-200 rounded-2xl mb-4">
                <CheckCircle className="w-8 h-8 text-green-600" />
              </div>
              <h2 className="text-2xl font-black text-stone-900 mb-2">All set!</h2>
              <p className="text-stone-500 font-semibold text-sm mb-7">Your kitchen is ready. Let's make your first prediction.</p>
              <button
                onClick={() => {
                  localStorage.setItem('onboarding_completed', 'true');
                  navigate('/store');
                }}
                className="w-full bg-brand-500 hover:bg-brand-600 text-white font-black py-3 rounded-xl text-sm transition-colors shadow-sm flex items-center justify-center gap-2"
              >
                <LayoutDashboard className="w-4 h-4" />
                Go to Dashboard
              </button>
            </div>
          )}

        </div>
      </div>
    </div>
  );
}
