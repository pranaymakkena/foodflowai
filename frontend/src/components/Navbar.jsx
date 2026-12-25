import React, { useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate, NavLink } from 'react-router-dom';
import {
  LayoutDashboard, TrendingUp, LogOut, Menu as MenuIcon, X, User, Upload, Trash2, DollarSign,
  ClipboardList, BookOpen, Zap, ChevronDown, Building2, Settings, BarChart3, ChefHat, CalendarDays, PieChart,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { LanguagePicker, useT } from '../i18n/LanguageContext';

// Each group has one colour, used for its icons in the menu, so related pages are easy to spot.
const GROUP_STYLE = {
  kitchen: { icon: 'text-orange-600', chip: 'bg-orange-100 text-orange-800' },
  stock: { icon: 'text-green-700', chip: 'bg-green-100 text-green-800' },
  sales: { icon: 'text-blue-600', chip: 'bg-blue-100 text-blue-800' },
  reports: { icon: 'text-purple-600', chip: 'bg-purple-100 text-purple-800' },
  staff: { icon: 'text-teal-700', chip: 'bg-teal-100 text-teal-800' },
  settings: { icon: 'text-stone-600', chip: 'bg-stone-200 text-stone-800' },
};

function menuGroups(user) {
  const role = user?.role;
  const owner = ['owner', 'admin'].includes(role);
  const staff = role === 'kitchen_staff';
  const groups = [
    { key: 'kitchen', label: 'grp_kitchen', items: [
      { label: 'nav_prep', path: '/prep', Icon: ClipboardList },
      { label: 'nav_waste', path: '/waste', Icon: Trash2 },
      { label: 'nav_recipes', path: '/recipes', Icon: BookOpen },
    ] },
  ];
  if (staff) return groups;
  return [...groups,
    { key: 'sales', label: 'grp_sales', items: [
      { label: 'nav_forecast', path: '/forecast', Icon: TrendingUp },
      { label: 'nav_events', path: '/events', Icon: CalendarDays },
      { label: 'nav_quick', path: '/quick-entry', Icon: Zap },
      { label: 'nav_import', path: '/import', Icon: Upload },
    ] },
    { key: 'reports', label: 'grp_reports', items: [
      { label: 'nav_online_offline', path: '/sales-overview', Icon: PieChart },
      ...(owner ? [{ label: 'nav_hq', path: '/hq', Icon: Building2 }] : []),
      { label: 'nav_roi', path: '/roi', Icon: DollarSign },
      { label: 'nav_analytics', path: '/analytics', Icon: BarChart3 },
    ] },
    { key: 'settings', label: 'grp_settings', items: [
      { label: 'nav_settings', path: '/settings', Icon: Settings },
    ] },
  ].filter((g) => g.items.length > 0);
}

export default function Navbar() {
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const { t } = useT();
  const [open, setOpen] = useState(false);
  const [moreOpen, setMoreOpen] = useState(false);
  const location = useLocation();
  const moreRef = useRef(null);

  const handleLogout = () => { logout(); navigate('/login'); };
  const staff = user?.role === 'kitchen_staff';
  const groups = menuGroups(user);

  // Top bar on large screens: the daily pages; everything else is under More
  const topItems = [
    { label: 'kitchen_mode', path: '/kitchen', Icon: ChefHat, activeCls: 'bg-orange-500 text-white' },
    { label: 'nav_today', path: '/store', Icon: LayoutDashboard, activeCls: 'bg-stone-800 text-white' },
    { label: 'nav_prep', path: '/prep', Icon: ClipboardList, activeCls: 'bg-orange-500 text-white' },
    { label: 'nav_waste', path: '/waste', Icon: Trash2, activeCls: 'bg-red-500 text-white' },
    // Only on very wide screens (labels in Spanish or Telugu are long); always reachable under More
    ...(staff ? [] : [
      { label: 'nav_forecast', path: '/forecast', Icon: TrendingUp, activeCls: 'bg-blue-600 text-white', wide: true },
    ]),
  ];

  useEffect(() => { setOpen(false); setMoreOpen(false); }, [location.pathname]);
  useEffect(() => {
    const onKey = (e) => { if (e.key === 'Escape') { setOpen(false); setMoreOpen(false); } };
    const onClick = (e) => { if (moreRef.current && !moreRef.current.contains(e.target)) setMoreOpen(false); };
    document.addEventListener('keydown', onKey);
    document.addEventListener('mousedown', onClick);
    return () => { document.removeEventListener('keydown', onKey); document.removeEventListener('mousedown', onClick); };
  }, []);

  const firstName = (user?.full_name || '').split(' ')[0] || 'Account';
  const linkCls = (isActive) => `flex items-center gap-3 px-4 min-h-[48px] rounded-xl text-base font-semibold ${isActive ? 'bg-stone-100 text-stone-900' : 'text-stone-700 hover:bg-stone-50'}`;

  const GroupList = ({ onPick, columns = '' }) => (
    <div className={`grid gap-4 ${columns}`}>
      {groups.map((g) => (
        <section key={g.key} aria-label={t(g.label)}>
          <p className={`inline-block text-xs font-black uppercase tracking-wider px-2.5 py-1 rounded-full mb-1.5 ${GROUP_STYLE[g.key].chip}`}>{t(g.label)}</p>
          <div className="space-y-0.5">
            {g.items.map(({ label, path, Icon }) => (
              <NavLink key={path} to={path} onClick={onPick} className={({ isActive }) => linkCls(isActive)}>
                <Icon className={`w-5 h-5 flex-shrink-0 ${GROUP_STYLE[g.key].icon}`} aria-hidden /> <span className="leading-tight py-1">{t(label)}</span>
              </NavLink>))}
          </div>
        </section>))}
    </div>
  );

  return (
    // Full link bar only from 1280px (xl); phones and tablets use the menu button.
    <nav className="bg-white border-b border-stone-200 px-3 sm:px-6 py-2 sticky top-0 z-50 shadow-sm">
      <div className="max-w-7xl mx-auto flex items-center justify-between gap-3">
        <button onClick={() => navigate(staff ? '/kitchen' : '/store')} className="flex items-center gap-2 flex-shrink-0 min-h-[48px] hover:opacity-80" aria-label="FoodFlow AI">
          <img src="/foodflow-logo.png" alt="FoodFlow AI Logo" className="h-10 sm:h-11 w-auto object-contain" />
        </button>

        {/* Desktop bar (≥1280px) */}
        <div className="hidden xl:flex items-center gap-0.5 flex-1 justify-center min-w-0">
          {topItems.map(({ label, path, Icon, activeCls, wide }) => (
            <NavLink key={path} to={path}
              className={({ isActive }) => `${wide ? 'hidden 2xl:flex' : 'flex'} px-3 min-h-[44px] rounded-full text-sm font-semibold transition-all items-center gap-1.5 whitespace-nowrap ${isActive ? activeCls : 'text-stone-600 hover:text-stone-900 hover:bg-stone-100'}`}>
              <Icon className="w-4 h-4 flex-shrink-0" aria-hidden /> <span>{t(label)}</span>
            </NavLink>))}
          <div className="relative" ref={moreRef}>
            <button onClick={() => setMoreOpen((o) => !o)} aria-expanded={moreOpen} aria-haspopup="menu"
              className="px-3 min-h-[44px] rounded-full text-sm font-semibold text-stone-600 hover:text-stone-900 hover:bg-stone-100 flex items-center gap-1 whitespace-nowrap">
              {t('more')} <ChevronDown className="w-4 h-4" aria-hidden />
            </button>
            {moreOpen && (
              <div role="menu" className="absolute right-0 mt-2 w-[36rem] max-w-[92vw] bg-white border border-stone-200 rounded-2xl shadow-xl p-4 z-50">
                <GroupList onPick={() => setMoreOpen(false)} columns="grid-cols-2" />
              </div>)}
          </div>
        </div>

        <div className="hidden xl:flex items-center gap-2 flex-shrink-0">
          <LanguagePicker />
          {user && (
            <span className="hidden 2xl:flex items-center gap-1.5 text-sm text-stone-500 font-medium max-w-[8rem]" title={user.full_name || ''}>
              <User className="w-3.5 h-3.5 flex-shrink-0" aria-hidden /><span className="truncate">{firstName}</span>
            </span>)}
          <button onClick={handleLogout} aria-label={t('logout')} title={t('logout')}
            className="flex items-center gap-1.5 text-sm text-stone-500 hover:text-stone-900 font-semibold min-h-[44px] px-2">
            <LogOut className="w-4 h-4" aria-hidden /><span className="hidden 2xl:inline">{t('logout')}</span>
          </button>
        </div>

        {/* Phones & tablets */}
        <div className="flex xl:hidden items-center gap-2 min-w-0">
          <LanguagePicker />
          <button className="flex items-center gap-2 border border-stone-200 rounded-xl px-3 min-h-[44px] text-sm font-semibold text-stone-700 hover:bg-stone-50 flex-shrink-0"
            onClick={() => setOpen((o) => !o)} aria-label={t('menu')} aria-expanded={open}>
            {open ? <X className="w-5 h-5" aria-hidden /> : <MenuIcon className="w-5 h-5" aria-hidden />}
            <span className="hidden sm:inline">{t('menu')}</span>
          </button>
        </div>
      </div>

      {open && (
        <div className="xl:hidden max-w-7xl mx-auto mt-2 pt-3 pb-2 border-t border-stone-100 max-h-[calc(100vh-4.5rem)] overflow-y-auto space-y-4">
          <div className="grid grid-cols-2 gap-2">
            <NavLink to="/kitchen" className="flex items-center justify-center gap-2 rounded-2xl bg-orange-500 text-white font-black text-base min-h-[60px]">
              <ChefHat className="w-6 h-6" aria-hidden /> {t('kitchen_mode')}
            </NavLink>
            <NavLink to="/store" className={({ isActive }) => `flex items-center justify-center gap-2 rounded-2xl font-black text-base min-h-[60px] ${isActive ? 'bg-stone-800 text-white' : 'bg-stone-100 text-stone-800'}`}>
              <LayoutDashboard className="w-6 h-6" aria-hidden /> {t('nav_today')}
            </NavLink>
          </div>
          <GroupList columns="sm:grid-cols-2 lg:grid-cols-3" />
          <button onClick={handleLogout} className="w-full sm:w-auto px-4 min-h-[48px] text-base font-semibold text-stone-600 hover:bg-stone-100 rounded-xl flex items-center gap-2">
            <LogOut className="w-5 h-5" aria-hidden /> {t('logout')}
          </button>
        </div>)}
    </nav>
  );
}
