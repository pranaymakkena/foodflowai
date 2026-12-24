import React, { useState, useEffect } from 'react';
import { BRAND } from '../brand';
import { useNavigate, useLocation } from 'react-router-dom';
import { api } from '../api/api';
import { useAuth } from '../context/AuthContext';
import { indiaContent } from './landingIndia';

const NAV_LINKS = [
  { label: 'Home',         href: 'hero' },
  { label: 'How It Works', href: 'how-it-works' },
  { label: 'Integrations', href: 'integrations' },
  { label: 'Pricing',      href: 'pricing' },
  { label: 'FAQ',          href: 'faq' },
];

const PROBLEMS = [
  {
    num: '01',
    icon: '🗑️',
    title: 'Food Waste',
    desc: 'Prepared, never sold. Margin thrown away before the doors even open.',
    bg: 'bg-red-50', border: 'border-red-100',
  },
  {
    num: '02',
    icon: '📦',
    title: 'Stockouts',
    desc: 'Best sellers run out while guests are still asking for them.',
    bg: 'bg-orange-50', border: 'border-orange-100',
  },
  {
    num: '03',
    icon: '🌦️',
    title: 'Unpredictable Demand',
    desc: 'Weather, events, a quiet Tuesday. Guesswork simply can\'t keep up.',
    bg: 'bg-amber-50', border: 'border-amber-100',
  },
  {
    num: '04',
    icon: '📉',
    title: 'Shrinking Margins',
    desc: 'Waste, labor and purchasing quietly erode what you earn.',
    bg: 'bg-rose-50', border: 'border-rose-100',
  },
];

const HOW_IT_WORKS = [
  {
    step: '01', icon: '📋', title: 'Plan', sub: 'What is coming?',
    desc: 'Estimate demand by item, service period, and branch using sales history and local patterns.',
  },
  {
    step: '02', icon: '🍳', title: 'Prepare', sub: 'What does the team need?',
    desc: 'Set prep quantities in lbs & oz, check ingredients, and plan team coverage.',
  },
  {
    step: '03', icon: '📡', title: 'Monitor', sub: 'What is changing now?',
    desc: 'Follow sales pace and flag low stock while there is time to act.',
  },
  {
    step: '04', icon: '🔄', title: 'Improve', sub: 'What should carry forward?',
    desc: 'Review waste, labor and results, then feed them into tomorrow\'s plan.',
  },
];

const FEATURES_BEFORE = [
  { icon: '🔮', title: 'Demand Forecasting', desc: 'Sales history, weekdays, US holidays and recent trends, per menu item.' },
  { icon: '⚖️', title: 'Prep Planning', desc: 'Exact quantities per item in lbs & oz, ready before service.' },
  { icon: '🗄️', title: 'Inventory Check', desc: 'Know what you have against what the plan needs.' },
  { icon: '♻️', title: 'Waste Prevention', desc: 'Catch recurring waste before it becomes a habit.' },
];

const FEATURES_DURING = [
  { icon: '📈', title: 'Production Monitoring', desc: 'Pace against plan, as service unfolds.' },
  { icon: '🔔', title: 'Alerts', desc: 'Early warning when an item trends high or low.' },
  { icon: '👨‍🍳', title: 'Staff Coordination', desc: 'Chefs and managers act on the same picture.' },
  { icon: '🧠', title: 'Operational Insights', desc: 'See why today was different from the plan.' },
];

const ANALYTICS = [
  { icon: '💵', title: 'Costs', desc: 'Food and labor cost, tied to what was planned.' },
  { icon: '📊', title: 'Margins', desc: 'Margin by dish, daypart and branch.' },
  { icon: '🏆', title: 'Performance', desc: 'Forecast accuracy and service pace over time.' },
  { icon: '📄', title: 'Reports', desc: 'Clear reports your team can act on and export.' },
];

const INTEGRATIONS = [
  {
    icon: '🔗',
    title: 'Connect Your POS',
    badge: 'Square',
    badgeColor: 'bg-green-100 text-green-700',
    desc: 'Sync item sales automatically from Square. Other POS systems: upload a sales report.',
    cta: 'Connect POS',
  },
  {
    icon: '📂',
    title: 'Upload CSV or Excel',
    badge: 'Works Now',
    badgeColor: 'bg-blue-100 text-blue-700',
    desc: 'Bring historical sales without changing the tools your team already uses.',
    cta: 'Upload Data',
  },
  {
    icon: '🚀',
    title: 'Record Deliveries & Counts',
    badge: 'Built In',
    badgeColor: 'bg-purple-100 text-purple-700',
    desc: 'Log supplier deliveries, costs and stock counts so purchasing works from real numbers.',
    cta: 'Track Stock',
  },
  {
    icon: '✏️',
    title: 'Start Manually',
    badge: 'No POS Required',
    badgeColor: 'bg-stone-100 text-stone-600',
    desc: 'Enter a starting baseline and let each service build the history.',
    cta: 'Start Free',
  },
];

const WHO = [
  { icon: '👨‍🍳', role: 'Chefs', desc: 'Review the morning plan instead of guessing it. Your overrides make it better.' },
  { icon: '📋', role: 'Managers', desc: 'Follow pace, stock and staffing live, and act before service slips.' },
  { icon: '🏪', role: 'Owners', desc: 'See waste, costs and margins without chasing spreadsheets.' },
  { icon: '🏢', role: 'Multi-Branch Operators', desc: 'Compare locations, roll up the network, drill into one kitchen.' },
];

const ITEM_TYPES = [
  { icon: '🥩', label: 'Proteins' },
  { icon: '🥦', label: 'Produce' },
  { icon: '🧀', label: 'Dairy' },
  { icon: '🍞', label: 'Dry Goods' },
  { icon: '🥤', label: 'Beverages' },
  { icon: '🧂', label: 'Seasonings' },
  { icon: '❄️', label: 'Frozen' },
  { icon: '💾', label: 'Saved Items' },
];

const PRICING = [
  {
    name: 'Starter',
    target: 'Independent restaurants & single stores',
    price: '$49',
    period: '/mo per location',
    annualPrice: '$40.83',
    annualPeriod: '/mo per location',
    annualNote: '$490 per location per year, billed annually',
    desc: 'Forecast demand, plan prep and stay on top of stock at each store.',
    features: [
      'Item-level demand forecasts',
      'Daily prep lists in lbs & oz',
      'Inventory, deliveries & stock counts',
      'Purchase recommendations',
      'Waste tracking & money-saved report',
      'Kitchen mode in 4 languages',
      'CSV / Excel import from any POS',
    ],
    highlighted: false,
    cta: 'Start 14-day free trial',
  },
  {
    name: 'Growth',
    target: 'Restaurant groups & franchise operators',
    price: '$99',
    period: '/mo per location',
    annualPrice: '$82.50',
    annualPeriod: '/mo per location',
    annualNote: '$990 per location per year, billed annually',
    desc: 'Everything in Starter, plus automatic sales sync and a view across all your stores.',
    features: [
      'Everything in Starter',
      'Square POS sync',
      'Franchise HQ dashboard & location comparison',
      'Regions and store-level permissions',
      'Monthly money-saved reports',
    ],
    highlighted: true,
    cta: 'Start 14-day free trial',
  },
  {
    name: 'Enterprise',
    target: 'Large franchise systems',
    price: 'Custom',
    period: '',
    annualPrice: 'Custom',
    annualPeriod: '',
    desc: 'For brands with many locations or custom integration needs.',
    features: [
      'Everything in Growth',
      'Custom integrations',
      'Priority support',
      'Volume pricing',
    ],
    highlighted: false,
    cta: 'Talk to Sales',
  },
];

const FAQS = [
  {
    q: 'How long does it take to get started?',
    a: 'Usually under an hour: add your stores, upload a sales report from your POS, and add recipes for your top items. No special hardware needed.',
  },
  {
    q: 'Do I need to replace my existing POS or tools?',
    a: 'No. FoodSavo reads the sales your POS already records. It never changes anything in your POS.',
  },
  {
    q: 'How does the demand forecast work?',
    a: 'It learns each menu item’s pattern from your sales history (weekdays, holidays, recent trends) and predicts units for each day and daypart. It also checks itself against your past sales and only uses the advanced model when it beats a simple same-day-last-week estimate.',
  },
  {
    q: 'How much sales history do I need?',
    a: 'Four weeks gets you started; eight weeks or more gives the most reliable forecasts. New items get a simple starter estimate that’s clearly labelled until enough sales come in.',
  },
  {
    q: 'What is the daily prep list?',
    a: 'Each morning FoodSavo turns tomorrow’s forecast into how many of each item to prep. Staff tick items off, enter what they actually made, and report anything that ran out or was left over.',
  },
  {
    q: 'How do purchase recommendations work?',
    a: 'FoodSavo multiplies the forecast by your recipes, subtracts what’s in stock, adds a safety buffer, and rounds up to your supplier’s pack sizes. Each item shows how much to order and the date to order by.',
  },
  {
    q: 'How do you measure my savings?',
    a: 'You pick a “before” period as your baseline. FoodSavo compares your recorded waste cost against it and shows estimated and verified savings separately, after subtracting your FoodSavo subscription.',
  },
  {
    q: 'Does it work for franchises and multi-location groups?',
    a: 'Yes. Group stores into regions, compare sales, waste and forecast accuracy across locations on the HQ dashboard, and export reports. Managers and staff can be limited to their own stores.',
  },
  {
    q: 'What units does FoodSavo use?',
    a: 'US units by default: pounds and ounces, gallons and fluid ounces, and USD. Metric units also work, and recipes convert between them automatically.',
  },
  {
    q: 'How is my data being secured?',
    a: 'All data is encrypted in transit and at rest. We follow industry-standard access controls, and your kitchen data is never shared or sold to third parties.',
  },
  {
    q: 'Which POS systems work with FoodSavo?',
    a: 'Square connects directly on the Growth plan. For Toast, Clover and any other POS, export your product mix or item sales report and upload it: FoodSavo maps the columns for you.',
  },
  {
    q: 'Is there a free trial?',
    a: 'Yes. 14 days with every Growth feature included, and no card needed.',
  },
  {
    q: 'How do I pay?',
    a: 'With PayPal or a card through PayPal checkout. Choose a plan in Plans & billing and pay; your plan starts as soon as the payment goes through, and a receipt is emailed to you.',
  },
  {
    q: 'Can I change or cancel my plan anytime?',
    a: 'Yes. Plans are billed per location, monthly or yearly. You can stop renewal at any time from Plans & billing and keep access until the end of the period you paid for.',
  },
  {
    q: 'Can I export or delete my data?',
    a: 'Yes. Account owners can download all their data or permanently delete the account from Settings at any time.',
  },
];

const LOGOS = ['Square (direct sync)', 'Toast (report import)', 'Clover (report import)', 'Any POS via CSV / Excel'];

const CAPABILITIES = [
  // What the product does, stated plainly. No outcome numbers until real customer results exist.
  {
    icon: '📈', accent: 'text-emerald-600', badge: 'Forecast',
    label: 'Demand per menu item',
    desc: 'Units of each item for each day and daypart, up to 30 days ahead, with a likely range.',
  },
  {
    icon: '🔍', accent: 'text-cyan-600', badge: 'Transparent',
    label: 'Accuracy you can check',
    desc: 'Every forecast is tested against your own past sales and shown next to what you actually sold.',
  },
  {
    icon: '📋', accent: 'text-orange-600', badge: 'Prep',
    label: 'Daily prep lists',
    desc: 'Tomorrow’s forecast becomes a checklist your team ticks off, with what was made, short or left over.',
  },
  {
    icon: '⚖️', accent: 'text-amber-600', badge: 'Recipes',
    label: 'Ingredients from recipes',
    desc: 'Servings × your recipes, with yield and trim loss, converted between lbs, oz, gallons and more.',
  },
  {
    icon: '🛒', accent: 'text-blue-600', badge: 'Purchasing',
    label: 'Orders that check stock',
    desc: 'What to buy, how much, and the date to order by, after stock on hand, safety stock and pack sizes.',
  },
  {
    icon: '♻️', accent: 'text-green-600', badge: 'Waste',
    label: 'Waste with a reason',
    desc: 'Log waste by item and cause, see its cost, and spot repeat overproduction.',
  },
  {
    icon: '🏢', accent: 'text-stone-700', badge: 'Franchise',
    label: 'Every store in one view',
    desc: 'Compare sales, waste and forecast accuracy by location and region, then export the report.',
  },
  {
    icon: '💵', accent: 'text-emerald-700', badge: 'ROI',
    label: 'Savings against your baseline',
    desc: 'Your waste cost compared with a period you choose, with the FoodSavo subscription subtracted.',
  },
];

// The forecasting and operations features added in FoodSavo 3.x. Stated as what the product does, no outcome claims.
const SMART_FEATURES = [
  { key: 'stockouts', icon: '🧩', title: 'Sell-outs don’t shrink tomorrow', badge: 'Cleaner data',
    desc: 'When an item ran out early, FoodSavo spots it from stock counts and sales timing and counts the demand you missed, not just what you sold.' },
  { key: 'heroes', icon: '⭐', title: 'Top sellers planned to sell', badge: 'Top 20% Heroes',
    desc: 'Your top 20% of items are planned toward the high side of demand so they run out less often; slow movers stay lean.' },
  { key: 'promos', icon: '🏷️', title: 'Promos that know their neighbours', badge: 'Promotions',
    desc: 'Put a deal on one burger and FoodSavo lowers the other burgers, because guests switch rather than order more.' },
  { key: 'weather', icon: '🌦️', title: 'Weather and holidays built in', badge: 'Weather',
    desc: 'Rain, heat, public holidays and the day before them, learned from your own history and shown on every forecast day.' },
  { key: 'analogs', icon: '🆕', title: 'New stores and dishes, day one', badge: 'Cold start',
    desc: 'Forecast a new outlet or dish from a similar one times a scale, until it has four weeks of its own sales.' },
  { key: 'batches', icon: '🍳', title: 'Prep in real batches', badge: 'Prep',
    desc: 'Rounds to your batch sizes, uses leftovers that are still within shelf life, and shows prep labor hours by daypart.' },
  { key: 'vendors', icon: '🚚', title: 'Orders that match delivery days', badge: 'Purchasing',
    desc: 'Knows each supplier’s delivery days and order cutoff, orders enough to last until the next delivery, and skips stock that will expire.' },
  { key: 'channels', icon: '🛵', title: 'Dine-in, pickup and delivery', badge: 'Channels',
    desc: 'See demand by channel, count boxes and bags only for takeaway orders, and get Square orders live as they close.' },
  { key: 'spikes', icon: '🔥', title: 'Viral spike? Adjust in seconds', badge: 'Overrides',
    desc: 'Add a promo or spike for an item and the prep list and orders update at once; a pace check scales the rest of today.' },
  { key: 'online', icon: '🌐', title: 'Online vs offline sales', badge: 'Sales',
    desc: 'See how much comes from pickup orders and delivery apps against dine-in, by day, by time of day and by dish.' },
  { key: 'shelf', icon: '⏰', title: 'Use-first shelf life colours', badge: 'Stock',
    desc: 'Every ingredient on the shelf turns red, yellow or green by how long it keeps, so the oldest stock gets used first.' },
  { key: 'profit', icon: '💹', title: 'Profit per dish and channel', badge: 'Profit',
    desc: 'See what each dish really earns dine-in, pickup and through delivery apps after commission, packaging, card fees, labor and waste.' },
  { key: 'menu', icon: '⭐', title: 'Menu engineering', badge: 'Menu',
    desc: 'Every dish sorted into Stars, Plowhorses, Puzzles and Dogs, with what to do about each one.' },
  { key: 'offers', icon: '🏷️', title: 'Offers that still make money', badge: 'Growth',
    desc: 'For slow days and stock that is about to expire, FoodSavo suggests the smallest discount that brings guests in and keeps your minimum margin.' },
  { key: 'bench', icon: '🏬', title: 'Store benchmarking', badge: 'Multi-store',
    desc: 'Food cost, waste, forecast accuracy and margin for every store against the group, with the fix for each store that falls behind.' },
  { key: 'guest', icon: '⭐', title: 'Guest feedback by dish', badge: 'Quality',
    desc: 'Staff tap what guests said about taste and quality. Each dish shows its main complaint, and food-safety reports stand out in red.' },
];

// Kitchen mode: picture buttons for kitchen staff, in four languages, with read-aloud
const KITCHEN_MODE = {
  tiles: [['🍳', 'Make today', 'bg-orange-500'], ['🗑️', 'Thrown away', 'bg-red-500'], ['📦', 'Delivery came', 'bg-green-600'],
    ['⏰', 'Use first', 'bg-yellow-400'], ['⭐', 'Guest said', 'bg-purple-600'], ['💰', 'Sold today', 'bg-blue-600']],
  points: [
    ['🖼️', 'Pictures first', 'Big picture buttons and food icons, so staff find their task without reading.'],
    ['🔊', 'Reads aloud', 'A Listen button on every screen reads the task and the numbers out loud.'],
    ['🎨', 'Colours that mean something', 'Green is good, yellow is soon, red is act now. The same everywhere.'],
    ['📱', 'Phone and tablet ready', 'Large numbers and buttons big enough for busy hands.'],
  ],
};

// Everything that differs between the US page (/) and the India page (/in) comes from one content object.
const US_CONTENT = {
  smartFeatures: SMART_FEATURES,
  howItWorks: HOW_IT_WORKS, featuresBefore: FEATURES_BEFORE, capabilities: CAPABILITIES, integrations: INTEGRATIONS,
  pricing: PRICING, faqs: FAQS, logos: LOGOS,
  posStrip: ['Square', 'Toast', 'Clover', 'Any POS (CSV / Excel)'],
  posLine: 'Zero proprietary hardware. Integrates with your existing POS in minutes:',
  tagline: 'Kitchen intelligence for US restaurants, chains, and foodservice operators.',
  footer: '🍽️ FoodSavo · Kitchen Intelligence for US Restaurants',
  pricingNote: 'Prices in USD, per location, excluding applicable sales tax (added at checkout where it applies). Annual billing = 2 months free. Paid via PayPal. 14-day free trial, no card needed.',
  taxShort: 'excl. taxes',
  sampleVenue: 'Main St. Kitchen', sampleDate: 'Mon, Oct 23',
  previewStats: [
    { label: 'Meals Forecasted', value: '312', sub: 'Today' },
    { label: 'Forecast Accuracy', value: '91%', sub: '30-day avg' },
    { label: 'Waste Saved', value: '18 lbs', sub: 'vs last week' },
    { label: 'Projected Margin', value: '$1,840', sub: 'Today' },
  ],
  prepRows: [
    { item: 'Grilled Steak', qty: '38 lbs', status: 'On track', ok: true },
    { item: 'Beef Brisket', qty: '22 lbs', status: 'Alert ↑', ok: false },
    { item: 'Salmon Fillet', qty: '14 lbs', status: 'On track', ok: true },
  ],
  topPrep: [
    { name: 'Grilled Chicken', qty: '38 lbs', ok: true },
    { name: 'Beef Brisket', qty: '22 lbs', ok: false },
    { name: 'Salmon', qty: '14 lbs', ok: true },
  ],
  topPrepStats: [
    { label: 'Expected Demand', value: '+12%', sub: 'vs typical Monday', bg: 'bg-brand-50', color: 'text-brand-600' },
    { label: 'Plan Reliability', value: '91%', sub: 'Good shape', bg: 'bg-green-50', color: 'text-green-700' },
    { label: 'Projected Margin', value: '$1,840', sub: 'Today', bg: 'bg-stone-50', color: 'text-stone-900' },
  ],
  // [Unsplash photo id, alt text] for the four hero photos
  heroPhotos: [
    ['photo-1568901346375-23c9450c58cd', 'Burger'],
    ['photo-1513104890138-7c749659a591', 'Pizza'],
    ['photo-1551504734-5ee1c4a1479b', 'Tacos'],
    ['photo-1544025162-d76694265947', 'BBQ Ribs'],
  ],
};

// Full-width hero background per market (free Unsplash licence; credit shown on the photo)
const HERO_BG = {
  US: { id: 'photo-1615937722923-67f6deaf2cc9', alt: 'Grilled steak, fries and sides on a restaurant table',
    by: 'Madie Hamilton', credit: 'https://unsplash.com/photos/grilled-meat-on-black-pan-Q9yr-cvJr30', pos: '70% 50%' },
  IN: { id: 'photo-1742281257687-092746ad6021', alt: 'Indian thali with curries, rice and sides on a banana leaf',
    by: 'Zoshua Colah', credit: 'https://unsplash.com/photos/indian-thali-is-served-with-side-dishes-gep3f7NQzZY', pos: '65% 50%' },
};
const heroBg = (id, w) => `https://images.unsplash.com/${id}?w=${w}&q=80&auto=format&fit=crop`;

const heroPhoto = (id, size, q) =>
  `https://images.unsplash.com/${id}?w=${size}&h=${size}&fit=crop&auto=format&q=${q}`;

function FAQItem({ q, a }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="border border-stone-200 rounded-2xl bg-white overflow-hidden shadow-sm hover:border-stone-300 transition-colors">
      <button
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        className="w-full flex items-center justify-between px-5 sm:px-6 py-5 text-left font-bold text-stone-900 hover:bg-stone-50 transition-colors"
      >
        <span className="text-lg sm:text-xl font-bold text-stone-900 pr-4 leading-snug">{q}</span>
        <span className={`text-brand-500 text-3xl font-black shrink-0 transition-transform ${open ? 'rotate-45' : ''}`}>+</span>
      </button>
      {open && (
        <div className="px-5 sm:px-6 pb-5 text-lg text-stone-600 leading-relaxed border-t border-stone-100 pt-4">
          {a}
        </div>
      )}
    </div>
  );
}

export default function LandingPage({ market = 'US' }) {
  const india = market === 'IN';
  const C = india ? { ...US_CONTENT, ...indiaContent(US_CONTENT) } : US_CONTENT;
  const signupPath = india ? '/signup?market=IN' : '/signup';
  const navigate = useNavigate();
  const location = useLocation();
  const { isAuthenticated, logout } = useAuth();
  const [billingCycle, setBillingCycle] = useState('monthly'); // 'monthly' or 'annual'
  const [navOpen, setNavOpen] = useState(false);
  const [leadForm, setLeadForm] = useState({
    name: '', email: '', phone: '', business_name: '',
    business_type: '', location_count: '', avg_daily_meals: '',
  });
  const [leadSubmitted, setLeadSubmitted] = useState(false);
  const [submitError, setSubmitError] = useState('');

  // Scroll to top on About page link click
  useEffect(() => {
    if (location.pathname === '/landing') {
      window.scrollTo(0, 0);
    }
  }, [location.pathname]);

  const handleLeadChange = e => {
    const { name, value } = e.target;
    setLeadForm(prev => ({ ...prev, [name]: value }));
  };

  const handleLeadSubmit = async (e) => {
    e.preventDefault();
    setSubmitError('');
    try {
      await api.post('/leads/', {
        ...leadForm,
        location_count: leadForm.location_count ? parseInt(leadForm.location_count) : null,
        avg_daily_meals: leadForm.avg_daily_meals ? parseInt(leadForm.avg_daily_meals) : null,
        source: 'website',
      });
      setLeadSubmitted(true);
    } catch (err) {
      setSubmitError(err.response?.data?.detail || 'Failed to submit. Please try again.');
    }
  };

  const scrollTo = (id) => {
    const el = document.getElementById(id);
    if (el) el.scrollIntoView({ behavior: 'smooth' });
  };

  // Scroll-reveal: section headings, cards and FAQ items fade up as they enter the viewport.
  useEffect(() => {
    if (typeof IntersectionObserver === 'undefined') return undefined;   // content just stays visible
    const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    const SELECTOR = [
      'section:not(#hero) h2', 'section:not(#hero) h2 + p', 'section:not(#hero) .grid > *',
      '#faq .space-y-3 > *', '[data-reveal]',
    ].join(', ');
    const targets = [];
    document.querySelectorAll(SELECTOR).forEach((el) => {
      if (el.closest('#hero') || targets.includes(el)) return;
      if (el.parentElement?.closest('[data-reveal]')) return;   // don't animate inside an animating parent
      el.setAttribute('data-reveal', '');
      if (!el.style.getPropertyValue('--reveal-delay')) {
        const siblings = [...el.parentElement.children];
        el.style.setProperty('--reveal-delay', `${(siblings.indexOf(el) % 4) * 80}ms`);
      }
      targets.push(el);
    });
    if (reduce) { targets.forEach((el) => el.setAttribute('data-revealed', '')); return undefined; }

    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => {
        if (e.isIntersecting) { e.target.setAttribute('data-revealed', ''); io.unobserve(e.target); }
      });
    }, { threshold: 0.12, rootMargin: '0px 0px -6% 0px' });
    targets.forEach((el) => io.observe(el));
    document.documentElement.classList.add('fs-reveal-ready');   // only now may content start hidden
    return () => { io.disconnect(); document.documentElement.classList.remove('fs-reveal-ready'); };
  }, []);

  return (
    <div className="min-h-screen bg-white" style={{ fontFamily: "Inter, 'Inter Fallback', system-ui, sans-serif" }}>

      {/* NAVBAR */}
      {/* Section links show from 1024px (lg); below that they live in the menu button */}
      <nav className="bg-white border-b border-stone-100 px-4 sm:px-6 py-3 sm:py-4 sticky top-0 z-50 shadow-sm">
        <div className="max-w-6xl mx-auto flex items-center justify-between gap-3">
          <button onClick={() => scrollTo('hero')} className="flex items-center gap-2.5 hover:opacity-80 transition-opacity flex-shrink-0">
            <img 
              src="/foodsavo.png" 
              alt="FoodSavo Logo" 
              width="2172" height="724"
              className="h-8 sm:h-10 w-auto object-contain"
            />
          </button>

          <div className="hidden lg:flex items-center bg-stone-100 rounded-full px-2 py-1.5 gap-0.5">
            {NAV_LINKS.map((n, i) => (
              <button key={n.href} onClick={() => scrollTo(n.href)}
                className={`px-3 xl:px-4 py-1.5 rounded-full text-sm xl:text-base font-semibold transition-all whitespace-nowrap ${
                  i === 0
                    ? 'bg-green-500 text-white shadow-sm'
                    : 'text-stone-600 hover:bg-white hover:text-stone-900'
                }`}>
                {n.label}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-1.5 sm:gap-3">
            {isAuthenticated ? (
              <>
                <button onClick={() => navigate('/store')}
                  className="text-sm sm:text-base text-stone-700 hover:text-stone-900 font-semibold px-2.5 sm:px-3 py-1.5">
                  Dashboard
                </button>
                <button onClick={() => { logout(); navigate('/login'); }}
                  className="text-xs sm:text-base bg-stone-100 hover:bg-stone-200 text-stone-800 font-semibold px-3 sm:px-5 py-2 sm:py-2.5 rounded-xl transition-colors shadow-sm">
                  Log Out
                </button>
              </>
            ) : (
              <>
                <button onClick={() => navigate(india ? '/' : '/in')}
                  className="hidden md:inline-block text-sm text-stone-500 hover:text-stone-800 font-semibold px-2 py-1.5 whitespace-nowrap">
                  {india ? 'US site' : 'India site'}
                </button>
                <button onClick={() => navigate('/login')} className="hidden sm:inline-block text-base text-stone-700 hover:text-stone-900 font-semibold px-3 py-1.5 whitespace-nowrap">
                  Sign In
                </button>
                <button onClick={() => navigate(signupPath)}
                  className="text-sm sm:text-base bg-brand-500 hover:bg-brand-600 text-white font-semibold px-3 sm:px-5 py-2 sm:py-2.5 rounded-xl transition-colors shadow-sm whitespace-nowrap">
                  Get Started Free
                </button>
              </>
            )}
            <button onClick={() => setNavOpen((o) => !o)} aria-label="Toggle menu" aria-expanded={navOpen}
              className="lg:hidden border border-stone-200 rounded-xl p-2 text-stone-700 hover:bg-stone-50 flex-shrink-0">
              {navOpen ? (
                <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M6 6l12 12M18 6L6 18" /></svg>
              ) : (
                <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M4 7h16M4 12h16M4 17h16" /></svg>
              )}
            </button>
          </div>
        </div>
        {navOpen && (
          <div className="lg:hidden max-w-6xl mx-auto mt-3 pt-3 border-t border-stone-100 grid grid-cols-1 sm:grid-cols-3 gap-1.5 sm:gap-2">
            {NAV_LINKS.map((n) => (
              <button key={n.href} onClick={() => { setNavOpen(false); scrollTo(n.href); }}
                className="text-left px-4 py-3 rounded-xl text-base font-semibold text-stone-700 bg-stone-50 hover:bg-stone-100">
                {n.label}
              </button>
            ))}
            {!isAuthenticated && (
              <button onClick={() => navigate('/login')}
                className="sm:hidden text-left px-4 py-3 rounded-xl text-base font-semibold text-stone-700 bg-stone-50 hover:bg-stone-100">
                Sign In
              </button>
            )}
          </div>
        )}
      </nav>

      {/* HERO — full-bleed food photo with a dark gradient so the text reads on any screen */}
      <section id="hero" className="relative mx-3 sm:mx-6 mt-4 sm:mt-6 mb-8 rounded-2xl sm:rounded-3xl overflow-hidden bg-stone-900 min-h-[560px] lg:min-h-[600px] flex items-center">
        <img
          src={heroBg(HERO_BG[india ? 'IN' : 'US'].id, 1600)}
          srcSet={[800, 1200, 1600, 2200].map((w) => `${heroBg(HERO_BG[india ? 'IN' : 'US'].id, w)} ${w}w`).join(', ')}
          sizes="100vw" alt={HERO_BG[india ? 'IN' : 'US'].alt} fetchpriority="high"
          className="absolute inset-0 w-full h-full object-cover" style={{ objectPosition: HERO_BG[india ? 'IN' : 'US'].pos }} />
        {/* Darker on the text side; on phones the whole photo is darkened because the text covers it */}
        <div className="absolute inset-0 bg-gradient-to-b from-stone-950/80 via-stone-950/70 to-stone-950/85 lg:bg-gradient-to-r lg:from-stone-950/90 lg:via-stone-950/60 lg:to-stone-950/10" aria-hidden />

        <div className="relative z-10 w-full max-w-6xl mx-auto px-6 sm:px-10 lg:px-14 py-16 lg:py-20">
          <div className="fs-hero-copy max-w-xl text-center lg:text-left mx-auto lg:mx-0">
            <div className="inline-flex items-center gap-2 bg-white/10 backdrop-blur-sm border border-white/25 rounded-full px-3.5 py-1.5 text-xs sm:text-sm font-semibold text-white mb-5 w-fit mx-auto lg:mx-0">
              <span className="w-1.5 h-1.5 rounded-full bg-green-400 animate-pulse" />
              {india ? 'Built for Indian kitchens' : 'AI-powered kitchen intelligence'}
            </div>

            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-black text-white leading-[1.05] mb-5" style={{ letterSpacing: '-0.025em', textShadow: '0 2px 24px rgba(0,0,0,.35)' }}>
              Run your kitchen<br />
              <span className="text-brand-400">smarter.</span>
            </h1>

            <p className="text-lg sm:text-xl text-stone-200 leading-relaxed mb-8 max-w-lg mx-auto lg:mx-0">
              {india
                ? 'Know what to cook, buy and staff for every service, cut waste, and see what each dish really earns, from dine-in to Zomato and Swiggy.'
                : 'Know what to cook, buy and staff for every service, cut waste, and see what each dish really earns, from dine-in to delivery apps.'}
            </p>

            <div className="flex flex-col sm:flex-row items-center gap-3 mx-auto lg:mx-0 w-full sm:w-auto">
              <button onClick={() => navigate(isAuthenticated ? '/store' : signupPath)}
                className="w-full sm:w-auto bg-brand-500 hover:bg-brand-600 text-white font-bold px-7 py-3.5 rounded-xl text-base transition-all shadow-lg shadow-black/20">
                Start free trial
              </button>
              <button onClick={() => scrollTo('how-it-works')}
                className="w-full sm:w-auto bg-white/10 hover:bg-white/20 backdrop-blur-sm border border-white/30 text-white font-semibold px-6 py-3.5 rounded-xl text-base transition-all">
                See how it works
              </button>
            </div>
            <p className="text-sm text-stone-300 mt-4">14-day free trial · No credit card</p>

            <ul className="mt-10 grid grid-cols-3 gap-3 sm:gap-6 max-w-md mx-auto lg:mx-0 border-t border-white/15 pt-6 text-left">
              {(india
                ? [['Prep', 'by dish & daypart'], ['Buying', 'from the forecast'], ['Staff app', 'in 4 languages']]
                : [['Prep', 'by dish & daypart'], ['Buying', 'from the forecast'], ['Profit', 'per dish & channel']]).map(([a, b]) => (
                <li key={a}>
                  <p className="text-white font-black text-base sm:text-lg leading-tight">{a}</p>
                  <p className="text-stone-300 text-xs sm:text-sm leading-snug">{b}</p>
                </li>))}
            </ul>
          </div>
        </div>
        <a href={HERO_BG[india ? 'IN' : 'US'].credit} target="_blank" rel="noopener noreferrer"
          className="absolute bottom-2 right-3 z-10 text-[10px] text-white/50 hover:text-white/80">Photo: {HERO_BG[india ? 'IN' : 'US'].by} / Unsplash</a>
      </section>

      {/* CAPABILITIES & HOW RESULTS ARE MEASURED */}
      <section id="metrics" className="mx-3 sm:mx-6 my-10 sm:my-16 rounded-2xl sm:rounded-3xl bg-gradient-to-b from-orange-50/70 to-white border border-stone-200 text-stone-900 p-6 sm:p-10 lg:p-14 relative overflow-hidden shadow-sm">
        {/* Ambient lighting glows */}
        <div className="absolute -top-24 -right-24 w-80 h-80 rounded-full bg-brand-500/10 blur-3xl pointer-events-none" />
        <div className="absolute -bottom-24 -left-24 w-80 h-80 rounded-full bg-emerald-500/10 blur-3xl pointer-events-none" />

        <div className="relative z-10 max-w-6xl mx-auto">
          {/* Header */}
          <div className="text-center max-w-3xl mx-auto mb-10 sm:mb-14">
            <div className="inline-flex items-center gap-2 bg-white border border-orange-200 rounded-full px-4 py-1.5 text-xs sm:text-sm font-bold text-orange-600 mb-4 shadow-sm">
              <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
              ✦ WHAT YOU GET
            </div>
            <h2 className="text-2xl sm:text-4xl lg:text-5xl font-black text-stone-900 leading-tight mb-4"
              style={{ letterSpacing: '-0.02em' }}>
              From Sales Data to Tomorrow’s Prep.
            </h2>
            <p className="text-stone-600 text-sm sm:text-base lg:text-lg leading-relaxed">
              FoodSavo learns from your own sales, recipes and stock, then tells each store what to prep, what to order and where food is being wasted.
            </p>
          </div>

          {/* Capability grid */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4 lg:gap-5 mb-10 sm:mb-12">
            {C.capabilities.map((m, i) => (
              <div
                key={m.label}
                data-reveal
                style={{ '--reveal-delay': `${(i % 4) * 80}ms` }}
                className="bg-white hover:shadow-md hover:-translate-y-0.5 border border-stone-200 hover:border-orange-200 rounded-2xl shadow-sm p-5 flex flex-col transition-all"
              >
                <div className="flex items-center justify-between mb-4">
                  <span className="text-2xl" aria-hidden>{m.icon}</span>
                  <span className={`text-xs font-bold px-2 py-0.5 rounded-full bg-stone-100 border border-stone-200 ${m.accent}`}>
                    {m.badge}
                  </span>
                </div>
                <p className="text-base sm:text-lg font-black text-stone-900 leading-tight mb-2">
                  {m.label}
                </p>
                <p className="text-sm text-stone-600 leading-relaxed">
                  {m.desc}
                </p>
              </div>
            ))}
          </div>

          {/* How results are measured (no invented benchmarks) */}
          <div data-reveal className="bg-stone-50 border border-stone-200 rounded-2xl p-5 sm:p-7 grid grid-cols-1 md:grid-cols-3 gap-4">
            {[
              { step: '1', title: 'Set your baseline', body: 'Pick a period from before FoodSavo, or enter the waste cost you tracked yourself.' },
              { step: '2', title: 'Run your kitchen', body: 'Prep from the forecast and log waste as it happens. Forecasts are checked against real sales every day.' },
              { step: '3', title: 'See your own numbers', body: 'Savings are shown as estimated or verified, after the FoodSavo subscription. Nothing is assumed.' },
            ].map((s) => (
              <div key={s.step} className="bg-white rounded-xl p-4 sm:p-5 border border-stone-200">
                <div className="flex items-center gap-2 mb-2">
                  <span className="w-7 h-7 rounded-full bg-emerald-600 text-white text-sm font-black flex items-center justify-center shrink-0">{s.step}</span>
                  <p className="text-base font-black text-stone-900">{s.title}</p>
                </div>
                <p className="text-sm text-stone-600 leading-relaxed">{s.body}</p>
              </div>
            ))}
          </div>

          {/* Integration compatibility strip */}
          <div className="mt-8 pt-6 border-t border-stone-200 flex flex-col sm:flex-row items-center justify-between gap-4 text-center sm:text-left">
            <div className="flex items-center gap-2 text-xs sm:text-sm text-stone-600">
              <span className="text-emerald-600 font-bold">✓</span>
              <span>{C.posLine}</span>
            </div>
            <div className="flex flex-wrap items-center justify-center gap-2">
              {C.posStrip.map(pos => (
                <span key={pos} className="text-xs font-semibold px-2.5 py-1 rounded-lg bg-white text-stone-700 border border-stone-200">
                  {pos}
                </span>
              ))}
            </div>
          </div>
        </div>
      </section>
      <section className="max-w-6xl mx-auto px-6 py-12 mb-12">
        <div className="bg-white rounded-3xl border border-stone-200 shadow-2xl overflow-hidden">
            <div className="bg-stone-50 border-b border-stone-200 px-4 py-3 flex items-center justify-between gap-3">
              <div className="flex items-center gap-2 min-w-0 flex-1">
                <img src="/foodsavo.png" alt="FoodSavo Logo" width="2172" height="724" className="h-6 w-auto object-contain shrink-0" />
                <span className="hidden min-[360px]:inline text-sm font-black text-stone-700 shrink-0">FoodSavo</span>
                <span className="text-sm text-stone-400 font-medium truncate min-w-0 hidden md:inline">· {C.sampleVenue} · {C.sampleDate}</span>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <span className="text-[10px] font-bold uppercase tracking-wider text-stone-500 bg-stone-200 px-2 py-0.5 rounded-full whitespace-nowrap">Sample data</span>
                <div className="hidden lg:block w-48 h-5 bg-stone-200 rounded-full" />
                <div className="hidden sm:block w-7 h-7 rounded-full bg-brand-100" />
              </div>
            </div>

            <div className="flex" style={{ minHeight: 280 }}>
              <div className="w-40 bg-stone-50 border-r border-stone-100 p-3 hidden sm:flex flex-col gap-1">
                {[
                  { icon: '🏠', label: 'Dashboard', active: true },
                  { icon: '🔮', label: 'Forecast' },
                  { icon: '📦', label: 'Inventory' },
                  { icon: '📊', label: 'Analytics' },
                  { icon: '📋', label: 'Prep Plans' },
                  { icon: '⚙️', label: 'Settings' },
                ].map(({ icon, label, active }) => (
                  <div key={label}
                    className={`flex items-center gap-2 px-3 py-2 rounded-lg text-xs font-semibold ${
                      active ? 'bg-brand-500 text-white' : 'text-stone-500'
                    }`}>
                    <span>{icon}</span> {label}
                  </div>
                ))}
              </div>

              <div className="flex-1 p-5 text-left">
                <p className="text-sm font-black text-stone-900 mb-4">Good morning, Chef 👋</p>

                {/* 2 columns on phones so values like ₹38,400 fit; min-w-0 + nowrap keeps them on one line */}
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 sm:gap-3 mb-4">
                  {C.previewStats.map(s => (
                    <div key={s.label} className="bg-stone-50 rounded-xl p-2.5 sm:p-3 min-w-0">
                      <p className="text-[9px] text-stone-400 font-semibold mb-0.5 truncate">{s.label}</p>
                      <p className="text-sm sm:text-base font-black text-stone-900 whitespace-nowrap tabular-nums">{s.value}</p>
                      <p className="text-[9px] text-stone-400">{s.sub}</p>
                    </div>
                  ))}
                </div>

                <div className="bg-stone-50 rounded-xl p-3">
                  <p className="text-[9px] font-black text-stone-400 uppercase tracking-widest mb-2">Today's Prep Plan</p>
                  {C.prepRows.map(row => (
                    <div key={row.item}
                      className="flex items-center justify-between bg-white rounded-lg px-3 py-2 mb-1.5 text-[10px]">
                      <span className="font-semibold text-stone-700 flex-1 truncate">{row.item}</span>
                      <span className="text-stone-600 font-bold w-20">{row.qty}</span>
                      <span className={`font-bold px-2 py-0.5 rounded-full text-[9px] ${
                        row.ok ? 'bg-green-50 text-green-600' : 'bg-brand-50 text-brand-500'
                      }`}>{row.status}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
      </section>

      {/* TRUSTED BY */}
      <div className="bg-stone-100 border-y border-stone-300 py-10">
        <p className="text-center text-xs font-black uppercase tracking-widest text-stone-500 mb-6">
          Works With Your POS
        </p>
        <div className="flex items-center justify-center gap-10 flex-wrap px-8 opacity-40 grayscale">
          {C.logos.map(l => (
            <span key={l} className="text-stone-800 font-black text-base tracking-tight">{l}</span>
          ))}
        </div>
      </div>

      {/* PROBLEM */}
      <section className="max-w-6xl mx-auto px-6 py-12">
        <div className="grid lg:grid-cols-2 gap-6 lg:gap-14 items-center">
          <div>
            <p className="text-base font-black uppercase tracking-widest text-brand-500 mb-4">The Problem</p>
            <h2 className="text-2xl sm:text-3xl lg:text-4xl font-black text-stone-900 leading-tight mb-6"
              style={{ letterSpacing: '-0.02em' }}>
              Your restaurant is losing more than you think.
            </h2>
            <p className="text-stone-500 text-lg sm:text-xl leading-relaxed mb-8">
              Every day, someone decides how much to prepare, what to buy, and when to produce more.
              Most of those decisions are still made on instinct - and the cost doesn't show up as a single line.
            </p>
            <button onClick={() => navigate(signupPath)}
              className="bg-red-500 hover:bg-red-600 text-white font-semibold px-6 py-3.5 rounded-xl text-lg transition-colors">
              See How Much You're Losing
            </button>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 sm:gap-4">
            {PROBLEMS.map(({ num, icon, title, desc, bg, border }) => (
              <div key={num} className={`rounded-2xl border-2 ${bg} ${border} p-4 sm:p-6`}>
                <div className="flex items-center gap-2 mb-3">
                  <span className="text-3xl sm:text-4xl">{icon}</span>
                  <span className="text-xs font-black text-stone-300">{num}</span>
                </div>
                <h4 className="font-black text-stone-900 text-lg sm:text-xl mb-2">{title}</h4>
                <p className="text-stone-600 text-sm sm:text-base leading-relaxed">{desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* MEET FOODSAVO */}
      <section className="bg-stone-900 py-12 sm:py-16 px-6">
        <div className="max-w-4xl mx-auto text-center">
          <p className="text-base sm:text-lg font-black uppercase tracking-widest text-brand-400 mb-4">Meet FoodSavo</p>
          <h2 className="text-2xl sm:text-3xl lg:text-4xl font-black text-white leading-tight mb-6"
            style={{ letterSpacing: '-0.02em' }}>
            From Guesswork to Intelligence.
          </h2>
          <p className="text-stone-400 text-lg sm:text-2xl leading-relaxed mb-6 max-w-2xl mx-auto px-4">
            Your restaurant makes hundreds of decisions every day - how much to prepare, what to buy,
            when to produce more, and what to do when food isn't selling.
          </p>
          <p className="text-stone-300 text-base sm:text-xl leading-relaxed max-w-2xl mx-auto mb-10 px-4">
            FoodSavo is the intelligence behind those decisions. It connects your sales, kitchen operations,
            inventory, and demand to help you reduce waste, prevent stockouts, protect your margins,
            and make smarter calls - every single service.
          </p>
          <div className="flex flex-wrap justify-center gap-3 sm:gap-4">
            <button onClick={() => navigate(signupPath)}
              className="bg-green-500 hover:bg-green-600 text-white font-semibold px-6 sm:px-7 py-3 sm:py-4 rounded-xl text-lg transition-colors">
              🚀 Start Free Trial
            </button>
            <button onClick={() => scrollTo('how-it-works')}
              className="border-2 border-stone-700 hover:border-stone-500 text-stone-300 font-semibold px-6 sm:px-7 py-3 sm:py-4 rounded-xl text-lg transition-colors">
              See How It Works
            </button>
          </div>
        </div>
      </section>

      {/* HOW IT WORKS */}
      <section id="how-it-works" className="max-w-6xl mx-auto px-6 py-12 sm:py-16">
        <div className="text-center mb-10 sm:mb-14">
          <p className="text-base sm:text-lg font-black uppercase tracking-widest text-brand-500 mb-4">How It Works</p>
          <h2 className="text-2xl sm:text-3xl lg:text-4xl font-black text-stone-900 leading-tight"
            style={{ letterSpacing: '-0.02em' }}>
            Plan. Prepare. Monitor. Improve.
          </h2>
          <p className="text-stone-500 text-lg sm:text-xl max-w-xl mx-auto mt-4 leading-relaxed px-4">
            One daily cycle. Every service gives your team more context for the next one.
          </p>
        </div>

        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-6">
          {C.howItWorks.map(({ step, icon, title, sub, desc }) => (
            <div key={step} className="bg-white border-2 border-stone-100 rounded-2xl p-5 sm:p-7 hover:border-brand-200 hover:shadow-md transition-all">
              <div className="flex items-center gap-3 mb-5">
                <span className="text-3xl sm:text-4xl">{icon}</span>
                <span className="text-xs font-black text-stone-300 tracking-widest">{step}</span>
              </div>
              <h4 className="font-black text-stone-900 text-lg sm:text-xl mb-1">{title}</h4>
              <p className="text-brand-500 text-sm sm:text-base font-bold mb-3">{sub}</p>
              <p className="text-stone-500 text-sm sm:text-base leading-relaxed">{desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* TODAY SCREEN */}
      <section className="bg-brand-500 py-12 sm:py-16 px-6 relative overflow-hidden">
        <div className="absolute -top-24 -right-24 w-96 h-96 rounded-full bg-brand-400 opacity-40" />
        <div className="absolute -bottom-20 -left-20 w-72 h-72 rounded-full bg-brand-600 opacity-30" />
        <div className="max-w-6xl mx-auto relative z-10">
          <div className="grid lg:grid-cols-2 gap-8 lg:gap-14 items-center">
            <div>
              <p className="text-base sm:text-lg font-black uppercase tracking-widest text-orange-200 mb-4">The Today Screen</p>
              <h2 className="text-2xl sm:text-3xl lg:text-4xl font-black text-white leading-tight mb-6"
                style={{ letterSpacing: '-0.02em' }}>
                One screen for the whole service day.
              </h2>
              <p className="text-orange-100 text-lg sm:text-xl leading-relaxed mb-8">
                Plan in the morning, run service against the plan, review after close.
                Each phase shows only what needs a decision - and every number says exactly where it came from.
              </p>
              <button onClick={() => navigate(signupPath)}
                className="bg-white text-green-600 hover:bg-green-50 font-bold px-6 sm:px-7 py-3 sm:py-4 rounded-xl text-lg transition-colors">
                See It In Your Kitchen
              </button>
            </div>

            <div className="bg-white rounded-2xl border border-stone-200 shadow-2xl overflow-hidden">
              <div className="bg-stone-50 border-b border-stone-200 px-4 py-3 flex items-center justify-between gap-3">
                <span className="text-sm font-black text-stone-700 flex items-center gap-1.5 min-w-0">
                  <img src="/foodsavo.png" alt="FoodSavo Logo" width="2172" height="724" className="h-5 w-auto object-contain shrink-0" />
                  <span className="truncate">FoodSavo · Today</span>
                </span>
                <span className="text-[10px] font-bold uppercase tracking-wider text-stone-500 bg-stone-200 px-2 py-0.5 rounded-full whitespace-nowrap shrink-0">Sample data</span>
              </div>
              <div className="p-4 sm:p-5">
                <p className="text-xs font-black text-stone-500 uppercase tracking-widest mb-3">{C.sampleVenue}</p>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mb-4">
                  {C.topPrepStats.map(s => (
                    <div key={s.label} className={`${s.bg} rounded-xl p-3 border border-stone-200 min-w-0`}>
                      <p className={`text-[9px] ${s.color} font-bold mb-0.5 truncate`}>{s.label}</p>
                      <p className={`text-base lg:text-lg font-black whitespace-nowrap tabular-nums ${s.color}`}>{s.value}</p>
                      <p className="text-[9px] text-stone-400">{s.sub}</p>
                    </div>
                  ))}
                </div>
                <div className="bg-stone-50 rounded-xl p-3">
                  <p className="text-[9px] font-black text-stone-400 uppercase tracking-widest mb-2">Top Prep Items</p>
                  {C.topPrep.map(r => (
                    <div key={r.name} className="flex items-center justify-between bg-white rounded-lg px-3 py-1.5 mb-1 text-[10px]">
                      <span className="font-semibold text-stone-700 flex-1 truncate">{r.name}</span>
                      <span className={`px-2 py-0.5 rounded-full font-bold text-[9px] flex-shrink-0 ${r.ok ? 'bg-green-50 text-green-600' : 'bg-brand-50 text-brand-500'}`}>
                        {r.ok ? '✓' : '↑'}
                      </span>
                      <span className="text-stone-600 font-bold w-12 text-right flex-shrink-0">{r.qty}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* KITCHEN MODE: for every cook, in four languages */}
      <section id="kitchen-mode" className="bg-orange-50 border-y border-orange-100 py-12 sm:py-16 px-6">
        <div className="max-w-6xl mx-auto grid lg:grid-cols-2 gap-10 items-center">
          <div>
            <p className="text-base sm:text-lg font-black uppercase tracking-widest text-brand-500 mb-4">Kitchen mode</p>
            <h2 className="text-2xl sm:text-3xl lg:text-4xl font-black text-stone-900 leading-tight mb-4" style={{ letterSpacing: '-0.02em' }}>
              Every cook can use it, in their own language
            </h2>
            <p className="text-stone-600 text-base sm:text-lg leading-relaxed mb-5">
              Kitchen staff get six big picture buttons instead of a full dashboard: what to make, what was thrown away, what was delivered,
              what to use first, what guests said and what sold. Pick {india ? 'हिन्दी, తెలుగు, English or Español' : 'English, Español, हिन्दी or తెలుగు'} from the globe button.
            </p>
            <div className="flex flex-wrap gap-2 mb-6">
              {(india ? ['हिन्दी', 'తెలుగు', 'English', 'Español'] : ['English', 'Español', 'हिन्दी', 'తెలుగు']).map((l) => (
                <span key={l} className="rounded-full bg-white border border-orange-200 px-4 py-2 font-bold text-stone-800">🌐 {l}</span>))}
            </div>
            <ul className="grid sm:grid-cols-2 gap-4">
              {KITCHEN_MODE.points.map(([icon, title, desc]) => (
                <li key={title} className="bg-white rounded-2xl border border-orange-100 p-4">
                  <p className="font-black text-stone-900"><span aria-hidden className="mr-1.5">{icon}</span>{title}</p>
                  <p className="text-stone-600 text-sm mt-1 leading-relaxed">{desc}</p>
                </li>))}
            </ul>
          </div>
          <div className="mx-auto w-full max-w-sm rounded-[2.5rem] border-8 border-stone-900 bg-[#f0ece6] p-4 shadow-2xl" aria-label="Kitchen mode on a phone">
            <p className="text-center text-sm font-bold text-stone-500 mb-1">{india ? 'नमस्ते, Ravi' : 'Hola, Maria'}</p>
            <p className="text-center text-lg font-black text-stone-900 mb-3">{india ? 'आप क्या करना चाहते हैं?' : '¿Qué quieres hacer?'}</p>
            <div className="grid grid-cols-2 gap-2.5">
              {KITCHEN_MODE.tiles.map(([icon, label, bg], i) => (
                <div key={label} className={`rounded-2xl ${bg} ${bg.includes('yellow') ? 'text-stone-900' : 'text-white'} flex flex-col items-center justify-center py-4 gap-1 shadow`}>
                  <span className="text-4xl" aria-hidden>{icon}</span>
                  <span className="text-sm font-black text-center leading-tight">
                    {(india ? ['आज बनाना है', 'फेंका गया', 'माल आया', 'पहले इस्तेमाल करें', 'ग्राहक ने कहा', 'आज बिका']
                      : ['Preparar hoy', 'Desechado', 'Llegó entrega', 'Usar primero', 'El cliente dijo', 'Vendido hoy'])[i]}
                  </span>
                </div>))}
            </div>
            <div className="mt-3 rounded-2xl bg-blue-600 text-white text-center font-bold py-3">🔊 {india ? 'सुनें' : 'Escuchar'}</div>
          </div>
        </div>
      </section>

      {/* SMARTER FORECASTS (new in 3.x) */}
      <section id="whats-new" className="max-w-6xl mx-auto px-6 py-12 sm:py-16">
        <div className="text-center max-w-3xl mx-auto mb-10 sm:mb-12">
          <p className="text-base sm:text-lg font-black uppercase tracking-widest text-brand-500 mb-4">New in FoodSavo</p>
          <h2 className="text-2xl sm:text-3xl lg:text-4xl font-black text-stone-900 leading-tight mb-4" style={{ letterSpacing: '-0.02em' }}>
            Forecasts That Understand Your Kitchen
          </h2>
          <p className="text-stone-600 text-base sm:text-lg leading-relaxed">
            Sell-outs, promos, weather, new dishes, batch sizes and supplier schedules: the things that make real kitchens hard to plan are now part of the plan.
          </p>
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {C.smartFeatures.map((f) => (
            <div key={f.key} className="bg-white rounded-2xl border border-stone-200 p-5 sm:p-6 shadow-sm hover:shadow-md transition-shadow flex flex-col">
              <div className="flex items-center justify-between mb-3">
                <span className="text-3xl" aria-hidden>{f.icon}</span>
                <span className="text-xs font-bold px-2 py-0.5 rounded-full bg-orange-50 border border-orange-200 text-orange-700">{f.badge}</span>
              </div>
              <h3 className="font-black text-stone-900 text-lg mb-2 leading-tight">{f.title}</h3>
              <p className="text-stone-600 text-sm sm:text-base leading-relaxed">{f.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* FEATURES */}
      <section className="bg-stone-100 border-y border-stone-300 py-12 sm:py-16 px-6">
        <div className="max-w-6xl mx-auto">
          <div className="inline-flex items-center gap-2 bg-white border border-green-200 rounded-full px-5 py-2 text-sm font-bold text-green-700 mb-6 shadow-sm">
            ✦ Kitchen Intelligence · Live Operations
          </div>
          <div className="grid lg:grid-cols-2 gap-8 items-end mb-12">
            <h2 className="text-2xl sm:text-3xl lg:text-4xl font-black text-stone-900 leading-tight"
              style={{ letterSpacing: '-0.02em' }}>
              Know What Tomorrow Needs.<br />Stay Ahead Tonight.
            </h2>
            <p className="text-stone-500 text-lg sm:text-xl leading-relaxed">
              The all-in-one toolkit to keep your kitchen organized, efficient, and one step ahead.
            </p>
          </div>

          <p className="text-base font-black uppercase tracking-widest text-stone-400 mb-5">Before Service</p>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-10">
            {C.featuresBefore.map(f => (
              <div key={f.title} className="bg-white rounded-2xl border border-stone-200 p-6 shadow-sm hover:shadow-md transition-shadow">
                <span className="text-4xl block mb-4">{f.icon}</span>
                <h4 className="font-black text-stone-900 text-lg sm:text-xl mb-2">{f.title}</h4>
                <p className="text-stone-500 text-base leading-relaxed">{f.desc}</p>
              </div>
            ))}
          </div>

          <p className="text-base font-black uppercase tracking-widest text-stone-400 mb-5">During Service</p>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {FEATURES_DURING.map(f => (
              <div key={f.title} className="bg-white rounded-2xl border border-stone-200 p-5 sm:p-6 shadow-sm hover:shadow-md transition-shadow">
                <span className="text-3xl sm:text-4xl block mb-4">{f.icon}</span>
                <h4 className="font-black text-stone-900 text-lg sm:text-xl mb-2">{f.title}</h4>
                <p className="text-stone-500 text-base leading-relaxed">{f.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* INGREDIENT TYPES */}
      <section className="max-w-6xl mx-auto px-6 py-12 sm:py-16">
        <div className="grid lg:grid-cols-2 gap-8 lg:gap-14 items-center">
          <div>
            <p className="text-base sm:text-lg font-black uppercase tracking-widest text-brand-500 mb-4">Ingredient Intelligence</p>
            <h2 className="text-2xl sm:text-3xl lg:text-4xl font-black text-stone-900 leading-tight mb-6"
              style={{ letterSpacing: '-0.02em' }}>
              Track Every Item<br />Your Kitchen Runs On.
            </h2>
            <p className="text-stone-500 text-lg sm:text-xl leading-relaxed mb-4">
              FoodSavo tracks inventory across every category - proteins by the pound, produce by the case,
              beverages by the unit. Every item type has a dedicated view.
            </p>
            <p className="text-stone-400 text-base sm:text-lg leading-relaxed mb-8">
              Save frequently used items, set par levels, and let the system alert you before
              you run short - not after.
            </p>
            <button onClick={() => navigate(signupPath)}
              className="bg-yellow-500 hover:bg-yellow-600 text-white font-bold px-6 py-3 sm:py-3.5 rounded-xl text-lg transition-colors">
              Browse All Item Types
            </button>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 sm:gap-3">
            {ITEM_TYPES.map(({ icon, label }) => (
              <div key={label}
                className="bg-white border-2 border-stone-100 rounded-2xl p-3 sm:p-5 flex flex-col items-center gap-2 sm:gap-3 hover:border-brand-300 hover:shadow-md transition-all cursor-pointer group">
                <span className="text-4xl sm:text-5xl group-hover:scale-110 transition-transform">{icon}</span>
                <span className="text-sm sm:text-lg font-bold text-stone-700 text-center leading-tight">{label}</span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ANALYTICS */}
      <section className="max-w-6xl mx-auto px-6 py-12 sm:py-16">
        <div className="text-center mb-10 sm:mb-14">
          <p className="text-base sm:text-lg font-black uppercase tracking-widest text-brand-500 mb-4">Analytics & Reporting</p>
          <h2 className="text-2xl sm:text-3xl lg:text-4xl font-black text-stone-900 leading-tight"
            style={{ letterSpacing: '-0.02em' }}>
            Your Numbers, Finally Making Sense.
          </h2>
          <p className="text-stone-500 text-lg sm:text-xl max-w-xl mx-auto mt-4 leading-relaxed px-4">
            Information that actually changes what someone does tomorrow morning.
          </p>
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-5">
          {ANALYTICS.map(a => (
            <div key={a.title} className="bg-white border-2 border-stone-100 rounded-2xl p-5 sm:p-7 hover:border-brand-200 hover:shadow-md transition-all">
              <span className="text-3xl sm:text-4xl block mb-4 sm:mb-5">{a.icon}</span>
              <h4 className="font-black text-stone-900 text-lg sm:text-xl mb-2">{a.title}</h4>
              <p className="text-stone-500 text-base leading-relaxed">{a.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* INTEGRATIONS */}
      <section id="integrations" className="bg-stone-100 border-y border-stone-300 py-12 sm:py-16 px-6">
        <div className="max-w-6xl mx-auto">
          <div className="text-center mb-10 sm:mb-14">
            <p className="text-base sm:text-lg font-black uppercase tracking-widest text-brand-500 mb-4">Integrations</p>
            <h2 className="text-2xl sm:text-3xl lg:text-4xl font-black text-stone-900 leading-tight"
              style={{ letterSpacing: '-0.02em' }}>
              Works With Your POS.
            </h2>
            <p className="text-stone-500 text-lg sm:text-xl max-w-xl mx-auto mt-4 leading-relaxed px-4">
              Sign up, then connect your data however works best. FoodSavo sits above your POS - it never replaces them.
            </p>
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-5">
            {C.integrations.map(({ icon, title, badge, badgeColor, desc, cta }) => (
              <div key={title} className="bg-white rounded-2xl border border-stone-200 p-5 sm:p-7 shadow-sm flex flex-col">
                <span className="text-3xl sm:text-4xl mb-4">{icon}</span>
                <h4 className="font-black text-stone-900 text-lg sm:text-xl mb-2">{title}</h4>
                <span className={`text-sm font-bold px-2.5 py-1 rounded-full self-start mb-4 ${badgeColor}`}>{badge}</span>
                <p className="text-stone-500 text-base leading-relaxed flex-1 mb-5">{desc}</p>
                <button onClick={() => navigate(signupPath)}
                  className="w-full bg-stone-100 hover:bg-brand-500 hover:text-white text-stone-700 font-bold py-2.5 rounded-xl text-base transition-colors">
                  {cta}
                </button>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* WHO IT'S FOR */}
      <section className="max-w-6xl mx-auto px-6 py-12 sm:py-16">
        <div className="text-center mb-10 sm:mb-14">
          <p className="text-xs sm:text-sm font-black uppercase tracking-widest text-brand-500 mb-4">Who It's For</p>
          <h2 className="text-2xl sm:text-3xl lg:text-4xl font-black text-stone-900 leading-tight"
            style={{ letterSpacing: '-0.02em' }}>
            Built For the People Running Your Restaurant.
          </h2>
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-5">
          {WHO.map(({ icon, role, desc }) => (
            <div key={role} className="bg-white border-2 border-stone-100 rounded-2xl p-5 sm:p-7 hover:border-brand-200 transition-colors">
              <span className="text-4xl sm:text-5xl block mb-4">{icon}</span>
              <h4 className="font-black text-stone-900 text-lg sm:text-xl mb-2">{role}</h4>
              <p className="text-stone-500 text-base leading-relaxed">{desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* PRICING */}
      <section id="pricing" className="max-w-6xl mx-auto px-6 py-12 sm:py-16">
        <div className="text-center mb-10 sm:mb-14">
          <div className="inline-flex items-center gap-2 bg-yellow-50 border border-yellow-200 rounded-full px-5 py-2 text-base sm:text-lg font-bold text-yellow-700 mb-6">
            ✦ Pricing
          </div>
          <h2 className="text-2xl sm:text-3xl lg:text-4xl font-black text-stone-900 leading-tight"
            style={{ letterSpacing: '-0.02em' }}>
            Simple, Transparent Pricing.
          </h2>
          <p className="text-stone-500 text-lg sm:text-xl mt-4 max-w-lg mx-auto leading-relaxed px-4">
            Choose a plan per location. Scale up as your group grows. All plans include 14-day free trial.
          </p>

          {/* Billing Toggle */}
          <div className="flex items-center justify-center gap-3 sm:gap-4 mt-8">
            <button
              onClick={() => setBillingCycle('monthly')}
              className={`px-5 sm:px-6 py-2 sm:py-2.5 rounded-xl font-bold text-base sm:text-lg transition-all ${
                billingCycle === 'monthly'
                  ? 'bg-brand-500 text-white shadow-lg'
                  : 'bg-stone-100 text-stone-700 hover:bg-stone-200'
              }`}
            >
              Monthly
            </button>
            <button
              onClick={() => setBillingCycle('annual')}
              className={`px-5 sm:px-6 py-2 sm:py-2.5 rounded-xl font-bold text-base sm:text-lg transition-all relative ${
                billingCycle === 'annual'
                  ? 'bg-brand-500 text-white shadow-lg'
                  : 'bg-stone-100 text-stone-700 hover:bg-stone-200'
              }`}
            >
              Annual
              <span className="absolute -top-2 -right-2 bg-green-500 text-white text-xs font-black px-2 py-0.5 rounded-full">
                2 months free
              </span>
            </button>
          </div>
        </div>

        <div className="grid lg:grid-cols-3 gap-4 sm:gap-6 max-w-xl lg:max-w-none mx-auto">
          {C.pricing.map(({ name, target, price, period, annualPrice, annualPeriod, annualNote, desc, features, highlighted, cta }) => {
            const displayPrice = billingCycle === 'annual' ? annualPrice : price;
            const displayPeriod = billingCycle === 'annual' ? annualPeriod : period;
            
            return (
              <div key={name}
                className={`rounded-2xl border-2 p-6 sm:p-8 flex flex-col transition-all hover:shadow-xl ${
                  highlighted
                    ? 'border-green-400 bg-green-500 shadow-2xl shadow-green-200 hover:shadow-green-300 hover:-translate-y-1'
                    : 'border-stone-200 bg-white shadow-sm hover:shadow-lg hover:border-stone-300 hover:-translate-y-1'
                }`}>
                {highlighted && (
                  <span className="text-sm font-black uppercase tracking-wider bg-white text-green-600 px-3 py-1.5 rounded-full mb-5 self-start">
                    🏆 Most Popular
                  </span>
                )}
                <h3 className={`font-black text-xl sm:text-2xl mb-1 ${highlighted ? 'text-white' : 'text-stone-900'}`}>{name}</h3>
                <p className={`text-base sm:text-lg font-semibold mb-5 ${highlighted ? 'text-green-100' : 'text-brand-500'}`}>{target}</p>
                <div className="flex flex-wrap items-baseline gap-x-1.5 mb-1">
                  <span className={`text-4xl xl:text-5xl font-black whitespace-nowrap ${highlighted ? 'text-white' : 'text-stone-900'}`}>{displayPrice}</span>
                  {displayPeriod && (
                    <span className={`text-base font-semibold whitespace-nowrap ${highlighted ? 'text-green-100' : 'text-stone-500'}`}>{displayPeriod}</span>
                  )}
                </div>
                {displayPeriod && (
                  <p className={`text-xs mb-1 ${highlighted ? 'text-green-100/80' : 'text-stone-400'}`}>{C.taxShort}</p>
                )}
                {billingCycle === 'annual' && annualNote && (
                  <p className={`text-sm font-medium mb-2 ${highlighted ? 'text-green-100' : 'text-stone-500'}`}>{annualNote}</p>
                )}
                {billingCycle === 'annual' && annualNote && (
                  <p className={`text-sm font-bold mb-4 px-2.5 py-1.5 rounded-lg self-start ${highlighted ? 'bg-white/20 text-white' : 'bg-green-50 text-green-700'}`}>
                    💰 2 months free when billed yearly
                  </p>
                )}
                {!(billingCycle === 'annual' && annualNote) && <div className="mb-4" />}
                <p className={`text-base sm:text-lg mb-6 sm:mb-7 leading-relaxed ${highlighted ? 'text-green-100' : 'text-stone-500'}`}>{desc}</p>
                
                {/* CTA Button */}
                <button
                  onClick={() => navigate(localStorage.getItem('access_token') ? '/plans' : signupPath)}
                  className={`w-full py-3 sm:py-3.5 rounded-xl font-bold text-lg sm:text-xl mb-6 sm:mb-7 transition-colors text-center block ${
                    highlighted
                      ? 'bg-white text-green-600 hover:bg-green-50'
                      : 'bg-brand-500 text-white hover:bg-brand-600'
                  }`}>
                  {cta}
                </button>

                <ul className="space-y-2 sm:space-y-3">
                  {features.map(f => (
                    <li key={f} className={`flex items-start gap-2.5 text-base font-medium ${highlighted ? 'text-green-100' : 'text-stone-600'}`}>
                      <span className={`mt-0.5 shrink-0 ${highlighted ? 'text-white' : 'text-green-500'}`}>✓</span>
                      <span>{f}</span>
                    </li>
                  ))}
                </ul>
              </div>
            );
          })}
        </div>

        <p className="text-center text-stone-400 text-base mt-8">
          {C.pricingNote}
        </p>
      </section>

      {/* FAQ */}
      <section id="faq" className="bg-stone-100 border-y border-stone-300 py-12 sm:py-16 px-4 sm:px-6">
        <div className="max-w-3xl mx-auto">
          <div className="text-center mb-10 sm:mb-12">
            <div className="inline-flex items-center gap-2 bg-white border border-yellow-200 rounded-full px-5 py-2 text-base sm:text-lg font-bold text-yellow-700 mb-6 shadow-sm">
              ✦ FAQ
            </div>
            <h2 className="text-2xl sm:text-3xl lg:text-4xl font-black text-stone-900 leading-tight"
              style={{ letterSpacing: '-0.02em' }}>
              Everything You Need to Know.
            </h2>
            <p className="text-stone-500 text-lg sm:text-xl mt-4 leading-relaxed px-4">
              Answers to questions kitchen teams ask before going live.
            </p>
          </div>
          <div className="space-y-3">
            {C.faqs.map(f => <FAQItem key={f.q} {...f} />)}
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="bg-stone-900 py-12 sm:py-16 px-6 relative overflow-hidden">
        <div className="absolute -top-28 -right-28 w-96 h-96 rounded-full bg-stone-800 opacity-50 pointer-events-none" />
        <div className="absolute -bottom-24 -left-24 w-80 h-80 rounded-full bg-stone-800 opacity-40 pointer-events-none" />

        <div className="max-w-2xl mx-auto text-center relative z-10">
          <h2 className="text-2xl sm:text-3xl lg:text-4xl font-black text-white mb-4 leading-tight"
            style={{ letterSpacing: '-0.02em' }}>
            Ready to Run a Smarter,<br />More Profitable Restaurant?
          </h2>
          <p className="text-stone-400 text-lg sm:text-xl mb-10 leading-relaxed px-4">
            See FoodSavo on your own kitchen's data. 14-day free trial. No credit card required.
          </p>

          {leadSubmitted ? (
            <div className="bg-white text-stone-900 rounded-2xl p-8 sm:p-10 max-w-md mx-auto">
              <span className="text-6xl block mb-4">✅</span>
              <h4 className="text-xl sm:text-2xl font-black mb-2">You're on the list!</h4>
              <p className="text-stone-500 text-base sm:text-lg">We'll reach out with early access details within one business day.</p>
            </div>
          ) : (
            <form onSubmit={handleLeadSubmit}
              className="bg-white text-stone-900 rounded-2xl p-5 sm:p-6 max-w-lg mx-auto text-left space-y-3 sm:space-y-4 shadow-2xl">
              {submitError && (
                <p className="text-red-600 bg-red-50 border border-red-100 rounded-xl px-4 py-3 text-base sm:text-lg font-semibold">{submitError}</p>
              )}
              <div>
                <input type="text" name="name" value={leadForm.name} onChange={handleLeadChange}
                  placeholder="Your Name *" required
                  className="w-full border border-stone-200 rounded-xl px-4 py-2.5 sm:py-3 text-base sm:text-lg font-medium text-stone-800 placeholder-stone-500 focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-100" />
              </div>
              <div>
                <input type="email" name="email" value={leadForm.email} onChange={handleLeadChange}
                  placeholder="Work Email *" required
                  className="w-full border border-stone-200 rounded-xl px-4 py-2.5 sm:py-3 text-base sm:text-lg font-medium text-stone-800 placeholder-stone-500 focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-100" />
              </div>
              <div>
                <input type="tel" name="phone" value={leadForm.phone} onChange={handleLeadChange}
                  placeholder="Phone *" required
                  className="w-full border border-stone-200 rounded-xl px-4 py-2.5 sm:py-3 text-base sm:text-lg font-medium text-stone-800 placeholder-stone-500 focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-100" />
              </div>
              <div>
                <input type="text" name="business_name" value={leadForm.business_name} onChange={handleLeadChange}
                  placeholder="Restaurant Name *" required
                  className="w-full border border-stone-200 rounded-xl px-4 py-2.5 sm:py-3 text-base sm:text-lg font-medium text-stone-800 placeholder-stone-500 focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-100" />
              </div>
              <div>
                <select name="business_type" value={leadForm.business_type} onChange={handleLeadChange} required
                  className="w-full border border-stone-200 rounded-xl px-4 py-2.5 sm:py-3 text-base sm:text-lg font-medium text-stone-800 bg-white focus:outline-none focus:border-brand-500">
                  <option value="">Business Type *</option>
                  <option value="restaurant">Full-Service Restaurant</option>
                  <option value="fast_casual">Fast Casual</option>
                  <option value="qsr">QSR / Quick Service</option>
                  <option value="hotel">Hotel F&B</option>
                  <option value="cafeteria">Cafeteria / Dining Hall</option>
                  <option value="ghost_kitchen">Ghost / Cloud Kitchen</option>
                  <option value="catering">Catering</option>
                </select>
              </div>
              <div>
                <input type="number" name="location_count" value={leadForm.location_count} onChange={handleLeadChange}
                  placeholder="# of Locations"
                  className="w-full border border-stone-200 rounded-xl px-4 py-2.5 sm:py-3 text-base sm:text-lg font-medium text-stone-800 placeholder-stone-500 focus:outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-100" />
              </div>
              <button type="submit"
                className="w-full bg-green-500 hover:bg-green-600 text-white font-black py-3 sm:py-4 rounded-xl text-lg transition-colors">
                Start Free Trial →
              </button>
              <p className="text-center text-stone-400 text-base">14 days free · No credit card · Cancel anytime</p>
            </form>
          )}
        </div>
      </section>

      {/* FOOTER */}
      <footer className="bg-stone-900">
        <div className="max-w-6xl mx-auto px-6 py-14 grid sm:grid-cols-4 gap-10">
          <div className="sm:col-span-1">
            <div className="flex items-center gap-2.5 mb-4">
              <img 
                src="/foodsavo.png" 
                alt="FoodSavo Logo" 
                className="h-10 w-auto object-contain"
              />
              <span className="text-white font-black text-lg">FoodSavo</span>
            </div>
            <p className="text-stone-500 text-base leading-relaxed mb-4">
              {C.tagline}
              Reduce waste. Prevent stockouts. Protect margins.
            </p>
            <p className="text-stone-600 text-sm">© 2026 FoodSavo · All rights reserved.</p>
          </div>

          <div>
            <p className="text-white font-black text-sm uppercase tracking-widest mb-5">Navigation</p>
            <ul className="space-y-3">
              {['Home', 'How It Works', 'Integrations', 'Pricing', 'FAQ', 'About'].map(l => (
                <li key={l}>
                  {l === 'About' ? (
                    <button onClick={() => { navigate('/about'); window.scrollTo(0, 0); }}
                      className="text-stone-400 hover:text-white text-base font-medium transition-colors">
                      {l}
                    </button>
                  ) : (
                    <button onClick={() => scrollTo(l.toLowerCase().replace(/ /g, '-'))}
                      className="text-stone-400 hover:text-white text-base font-medium transition-colors">
                      {l}
                    </button>
                  )}
                </li>
              ))}
            </ul>
          </div>

          <div>
            <p className="text-white font-black text-sm uppercase tracking-widest mb-5">Product</p>
            <ul className="space-y-3">
              {[
                { label: 'Today', path: '/store' },
                { label: 'Kitchen mode', path: '/kitchen' },
                { label: 'Forecast', path: '/forecast' },
                { label: 'Analytics', path: '/analytics' },
                { label: 'Quick Entry', path: '/quick-entry' },
              ].map(l => (
                <li key={l.label}>
                  <button onClick={() => { navigate(l.path); window.scrollTo(0, 0); }}
                    className="text-stone-400 hover:text-white text-base font-medium transition-colors">
                    {l.label}
                  </button>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <p className="text-white font-black text-sm uppercase tracking-widest mb-5">Legal</p>
            <ul className="space-y-3">
              {[
                { label: 'Privacy Policy', path: '/privacy' },
                { label: 'Terms of Service', path: '/terms' },
                { label: 'Cookie Policy', path: '/cookies' },
              ].map(l => (
                <li key={l.label}>
                  <button onClick={() => { navigate(l.path); window.scrollTo(0, 0); }} className="text-stone-400 hover:text-white text-base font-medium transition-colors">{l.label}</button>
                </li>
              ))}
            </ul>
          </div>
        </div>

        <div className="border-t border-stone-800 py-5 px-6">
          <p className="text-center text-stone-600 text-base">
            {C.footer}
            {BRAND.parent && <span data-brand-keep="true"> · a {BRAND.parent} product</span>}
          </p>
        </div>
      </footer>

    </div>
  );
}
