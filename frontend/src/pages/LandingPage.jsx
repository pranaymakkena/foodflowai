import React from 'react';
import { Link } from 'react-router-dom';
import {
  TrendingUp, ClipboardList, Utensils, PenLine, Brain, Sparkles, Trash2, AlertTriangle, HelpCircle,
  CalendarDays, CloudRain, Clock, Users, BookOpen, History, Leaf, IndianRupee, Building2, ArrowRight,
} from 'lucide-react';
import { BRAND } from '../brand';
import { useAuth } from '../context/AuthContext';

// Hero photo: free Unsplash licence, credit shown on the photo
const HERO = {
  src: (w) => `https://images.unsplash.com/photo-1742281257687-092746ad6021?w=${w}&q=80&auto=format&fit=crop`,
  alt: 'Indian thali with curries, rice and sides on a banana leaf',
  by: 'Zoshua Colah', credit: 'https://unsplash.com/photos/indian-thali-is-served-with-side-dishes-gep3f7NQzZY',
};

const PROBLEMS = [
  { Icon: Trash2, title: 'Too much', text: 'Over-preparation turns into food waste and lost money.' },
  { Icon: AlertTriangle, title: 'Too little', text: 'Under-preparation means shortages, missed sales and unhappy guests.' },
  { Icon: HelpCircle, title: 'Still a guess', text: 'Billing and inventory tools record what happened. How much to cook is still decided by experience.' },
];

const FLOW = [
  { Icon: TrendingUp, label: 'Predict' },
  { Icon: ClipboardList, label: 'Prepare' },
  { Icon: Utensils, label: 'Serve' },
  { Icon: PenLine, label: 'Record' },
  { Icon: Brain, label: 'Learn' },
  { Icon: Sparkles, label: 'Optimize' },
];

const SIGNALS = [
  { Icon: History, text: 'Past sales per dish' },
  { Icon: Clock, text: 'Day and meal period' },
  { Icon: CloudRain, text: 'Weather' },
  { Icon: CalendarDays, text: 'Festivals, holidays and local events' },
  { Icon: Users, text: 'Expected guests and promotions' },
  { Icon: BookOpen, text: 'Menu and recipes' },
];

// From the simulated Bengaluru demo store (one day). Illustrative only.
const EXAMPLE_DISHES = [
  ['Chicken Biryani', 112, 120], ['Butter Naan', 182, 183], ['Idli (2 pcs)', 82, 83], ['Dal Makhani', 52, 60],
];
const EXAMPLE_INGREDIENTS = [
  ['Basmati rice', '32.7 kg'], ['Chicken', '35 kg'], ['Curd', '25.3 kg'], ['Dosa batter', '15 kg'], ['Atta', '14 kg'],
];

const IMPACT = [
  { Icon: ClipboardList, title: 'Operational', text: 'Better preparation decisions and fewer shortages.' },
  { Icon: IndianRupee, title: 'Economic', text: 'Less money spent on food that is never sold.' },
  { Icon: Leaf, title: 'Environmental', text: 'Less food waste, and better use of food, water and energy.' },
  { Icon: Building2, title: 'Scalable', text: 'One system for many kitchens: restaurants, hotels, hostels, canteens.' },
];

const Section = ({ id, title, sub, children, className = '' }) => (
  <section id={id} className={`px-4 sm:px-6 py-14 sm:py-20 ${className}`}>
    <div className="max-w-6xl mx-auto">
      <h2 className="text-3xl sm:text-4xl font-black text-stone-900 text-center">{title}</h2>
      {sub && <p className="mt-3 text-lg text-stone-600 text-center max-w-2xl mx-auto">{sub}</p>}
      <div className="mt-10">{children}</div>
    </div>
  </section>
);

export default function LandingPage() {
  const { user } = useAuth();
  const primary = user ? { to: '/store', label: 'Open the app' } : { to: '/signup?market=IN', label: 'Get started' };

  return (
    <div className="min-h-screen bg-white text-stone-800">
      {/* Top bar */}
      <header className="absolute top-0 inset-x-0 z-20 px-4 sm:px-6 py-4">
        <div className="max-w-6xl mx-auto flex items-center justify-between gap-3">
          <Link to="/" className="bg-white/95 rounded-xl px-3 py-2 shadow-sm" aria-label={BRAND.name}>
            <img src="/foodsavo.png" alt={`${BRAND.name} logo`} className="h-10 sm:h-12 w-auto" />
          </Link>
          <nav className="flex items-center gap-2">
            {!user && (
              <Link to="/login" className="px-4 min-h-[44px] flex items-center rounded-xl font-semibold text-white hover:bg-white/10">
                Log in
              </Link>)}
            <Link to={primary.to} className="px-4 min-h-[44px] flex items-center rounded-xl font-bold bg-orange-500 hover:bg-orange-600 text-white">
              {primary.label}
            </Link>
          </nav>
        </div>
      </header>

      {/* Hero */}
      <section className="relative min-h-[88vh] flex items-center overflow-hidden">
        <img src={HERO.src(1600)} srcSet={[800, 1200, 1600, 2200].map((w) => `${HERO.src(w)} ${w}w`).join(', ')}
          sizes="100vw" alt={HERO.alt} fetchpriority="high" className="absolute inset-0 w-full h-full object-cover"
          style={{ objectPosition: '65% 50%' }} />
        <div className="absolute inset-0 bg-gradient-to-r from-black/85 via-black/65 to-black/30" aria-hidden />
        <div className="relative z-10 w-full px-4 sm:px-6 pt-28 pb-16">
          <div className="max-w-6xl mx-auto">
            <div className="max-w-2xl">
              <p className="inline-block rounded-full bg-orange-500/90 text-white text-sm font-bold px-3 py-1">
                AI demand forecasting for Indian kitchens
              </p>
              <h1 className="mt-5 text-4xl sm:text-6xl font-black text-white leading-tight">
                Predict Smarter.<br />Prepare Better.<br /><span className="text-orange-400">Waste Less.</span>
              </h1>
              <p className="mt-5 text-lg sm:text-xl text-stone-200">
                {BRAND.name} forecasts how many plates of each dish you will sell, then tells your kitchen how much to
                cook: plates per dish and kilograms of each ingredient.
              </p>
              <div className="mt-8 flex flex-wrap gap-3">
                <Link to={primary.to} className="inline-flex items-center gap-2 px-6 min-h-[52px] rounded-xl font-bold text-lg bg-orange-500 hover:bg-orange-600 text-white">
                  {primary.label} <ArrowRight className="w-5 h-5" aria-hidden />
                </Link>
                <a href="#how" className="inline-flex items-center px-6 min-h-[52px] rounded-xl font-bold text-lg bg-white/15 hover:bg-white/25 text-white">
                  How it works
                </a>
              </div>
            </div>
          </div>
        </div>
        <a href={HERO.credit} target="_blank" rel="noopener noreferrer" className="absolute bottom-2 right-3 z-10 text-xs text-white/60 hover:text-white">
          Photo: {HERO.by} / Unsplash
        </a>
      </section>

      {/* Problem */}
      <Section title="Every day, a kitchen has to guess" className="bg-stone-50"
        sub="Food must be cooked before you know how many guests will come.">
        <div className="grid gap-5 md:grid-cols-3">
          {PROBLEMS.map(({ Icon, title, text }) => (
            <div key={title} className="bg-white rounded-2xl border border-stone-200 p-6">
              <Icon className="w-8 h-8 text-orange-600" aria-hidden />
              <h3 className="mt-3 text-xl font-black text-stone-900">{title}</h3>
              <p className="mt-2 text-stone-600">{text}</p>
            </div>))}
        </div>
      </Section>

      {/* How it works */}
      <Section id="how" title="How it works" sub="Signals go in, a forecast comes out, and the forecast becomes a prep plan.">
        <div className="grid gap-5 lg:grid-cols-3">
          <div className="rounded-2xl border border-stone-200 p-6">
            <p className="text-sm font-black uppercase tracking-wider text-blue-700">1 · Demand signals</p>
            <ul className="mt-4 space-y-3">
              {SIGNALS.map(({ Icon, text }) => (
                <li key={text} className="flex items-center gap-3"><Icon className="w-5 h-5 text-blue-600 flex-shrink-0" aria-hidden />{text}</li>))}
            </ul>
          </div>
          <div className="rounded-2xl border border-stone-200 p-6">
            <p className="text-sm font-black uppercase tracking-wider text-purple-700">2 · AI forecast</p>
            <ul className="mt-4 space-y-3 text-stone-700">
              <li><b>Plates per dish</b>, per day and meal period</li>
              <li><b>A range</b> (low to high), not one number</li>
              <li><b>Confidence</b> and a data-quality label</li>
              <li>XGBoost is tested against simple baselines on recent weeks, and the more accurate one is used</li>
            </ul>
          </div>
          <div className="rounded-2xl border border-stone-200 p-6">
            <p className="text-sm font-black uppercase tracking-wider text-orange-700">3 · Prep plan</p>
            <ul className="mt-4 space-y-3 text-stone-700">
              <li><b>How many plates</b> of each dish to make</li>
              <li><b>A safety buffer</b> so you don't run out</li>
              <li><b>Ingredient totals</b> in kg, litres and pieces, from each dish's recipe</li>
              <li>Works for any dish: biryani, dosa, thali, naan, chai…</li>
            </ul>
          </div>
        </div>

        <ol className="mt-10 flex flex-wrap justify-center items-center gap-2 sm:gap-3" aria-label="Workflow">
          {FLOW.map(({ Icon, label }, i) => (
            <li key={label} className="flex items-center gap-2 sm:gap-3">
              <span className="flex items-center gap-2 rounded-full bg-stone-900 text-white px-4 min-h-[44px] font-bold">
                <Icon className="w-4 h-4" aria-hidden /> {label}
              </span>
              {i < FLOW.length - 1 && <ArrowRight className="w-4 h-4 text-stone-400" aria-hidden />}
            </li>))}
        </ol>
        <p className="mt-4 text-center text-stone-600">
          After service, staff record what sold and what was thrown away with big picture buttons in English, हिन्दी and
          తెలుగు. The next forecast learns from it.
        </p>
      </Section>

      {/* Example output */}
      <Section title="What the kitchen sees" className="bg-stone-50" sub="Example from the demo store, one day.">
        <div className="grid gap-5 md:grid-cols-2 max-w-4xl mx-auto">
          <div className="bg-white rounded-2xl border border-stone-200 p-6">
            <h3 className="font-black text-stone-900">Dishes</h3>
            <table className="mt-3 w-full text-left">
              <thead><tr className="text-sm text-stone-500"><th className="py-1 font-semibold">Dish</th>
                <th className="py-1 font-semibold text-right">Forecast</th><th className="py-1 font-semibold text-right">Make</th></tr></thead>
              <tbody>
                {EXAMPLE_DISHES.map(([dish, fc, make]) => (
                  <tr key={dish} className="border-t border-stone-100">
                    <td className="py-2 font-semibold">{dish}</td><td className="py-2 text-right text-stone-500">{fc}</td>
                    <td className="py-2 text-right font-black text-orange-600">{make}</td></tr>))}
              </tbody>
            </table>
          </div>
          <div className="bg-white rounded-2xl border border-stone-200 p-6">
            <h3 className="font-black text-stone-900">Ingredients for the day</h3>
            <ul className="mt-3">
              {EXAMPLE_INGREDIENTS.map(([name, qty]) => (
                <li key={name} className="flex justify-between border-t border-stone-100 py-2 first:border-t-0">
                  <span className="font-semibold">{name}</span><span className="font-black">{qty}</span></li>))}
            </ul>
          </div>
        </div>
        <p className="mt-4 text-center text-sm text-stone-500">Demonstration output from simulated data, not validated real-world accuracy.</p>
      </Section>

      {/* Impact */}
      <Section title="Expected impact">
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {IMPACT.map(({ Icon, title, text }) => (
            <div key={title} className="rounded-2xl border border-stone-200 p-6">
              <Icon className="w-8 h-8 text-green-700" aria-hidden />
              <h3 className="mt-3 text-lg font-black text-stone-900">{title}</h3>
              <p className="mt-2 text-stone-600">{text}</p>
            </div>))}
        </div>
        <div className="mt-12 text-center">
          <Link to={primary.to} className="inline-flex items-center gap-2 px-8 min-h-[56px] rounded-xl font-bold text-lg bg-orange-500 hover:bg-orange-600 text-white">
            {primary.label} <ArrowRight className="w-5 h-5" aria-hidden />
          </Link>
        </div>
      </Section>

      <footer className="bg-stone-900 text-stone-400 px-4 sm:px-6 py-8">
        <div className="max-w-6xl mx-auto flex flex-wrap items-center justify-between gap-4 text-sm">
          <p>© {new Date().getFullYear()} {BRAND.name}{BRAND.parent && <span data-brand-keep>, a {BRAND.parent} product</span>}</p>
          <nav className="flex gap-5">
            <Link to="/privacy" className="hover:text-white">Privacy</Link>
            <Link to="/terms" className="hover:text-white">Terms</Link>
            <Link to="/cookies" className="hover:text-white">Cookies</Link>
          </nav>
        </div>
      </footer>
    </div>
  );
}
