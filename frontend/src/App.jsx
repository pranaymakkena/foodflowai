import React, { useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';

// Pages
import LandingPage from './pages/LandingPage';
import Signup from './pages/Signup';
import Login from './pages/Login';
import ForgotPassword from './pages/ForgotPassword';
import ResetPassword from './pages/ResetPassword';
import Onboarding from './pages/Onboarding';
// Retired from the app (step 4 deletes the files): pages/Dashboard.jsx, pages/Predictions.jsx
import QuickEntry from './pages/QuickEntry';
import Analytics from './pages/Analytics';
import Feedback from './pages/Feedback';
import Privacy from './pages/Privacy';
import Terms from './pages/Terms';
import Cookies from './pages/Cookies';
import { KeepBusinessName } from './brand';
import About from './pages/About';
import ImportWizard from './pages/ImportWizard';
import WasteTracking from './pages/WasteTracking';
import ROIDashboard from './pages/ROIDashboard';
import Forecast from './pages/Forecast';
import SalesOverview from './pages/SalesOverview';
import KitchenPrep from './pages/KitchenPrep';
import Recipes from './pages/Recipes';
import HQDashboard from './pages/HQDashboard';
import StoreDashboard from './pages/StoreDashboard';
import Settings from './pages/Settings';
import LocalEvents from './pages/LocalEvents';
import KitchenHome from './pages/kitchen/KitchenHome';
import MakeToday from './pages/kitchen/MakeToday';
import ThrownAway from './pages/kitchen/ThrownAway';
import SalesCount from './pages/kitchen/SalesCount';
import { KitchenBar } from './pages/kitchen/KitchenUI';
import { LanguageProvider } from './i18n/LanguageContext';
import { AcceptInvite, VerifyEmail } from './pages/AccountLinks';

// Components
import Navbar from './components/Navbar';
import ErrorBoundary from './components/ErrorBoundary';
import CookieBanner from './components/CookieBanner';

// Reset scroll on page change (React Router doesn't), so a tap on "Get Started"
// near the bottom of the landing page doesn't open Sign up half-way down.
function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => { window.scrollTo(0, 0); }, [pathname]);
  return null;
}

function ProtectedRoute({ children, isAuthenticated, requiresOnboarding = false, kitchen = false }) {
  const location = useLocation();
  const { loading } = useAuth();

  // Only app pages wait for the saved session to be checked; public pages render immediately.
  if (loading) {
    return (
      <div className="flex justify-center items-center min-h-screen bg-surface" aria-label="Loading">
        <div className="w-8 h-8 border-4 border-orange-200 border-t-orange-500 rounded-full animate-spin" />
      </div>
    );
  }

  if (!isAuthenticated) {
    // Remember where the user was headed so Login can send them back.
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }

  // If route requires onboarding and user hasn't completed it, redirect
  if (requiresOnboarding) {
    const hasCompletedOnboarding = localStorage.getItem('onboarding_completed');
    if (!hasCompletedOnboarding) {
      return <Navigate to="/onboarding" replace />;
    }
  }

  if (kitchen) {
    return (
      <div className="min-h-screen bg-surface">
        <KitchenBar />
        <main className="w-full pb-8">{children}</main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-surface">
      <Navbar />
      <main className="w-full px-2 sm:px-6 py-4 sm:py-6">
        {children}
      </main>
    </div>
  );
}

const KITCHEN_ROUTES = [
  { path: '/kitchen', element: <KitchenHome /> },
  { path: '/kitchen/prep', element: <MakeToday /> },
  { path: '/kitchen/waste', element: <ThrownAway /> },
  { path: '/kitchen/sales', element: <SalesCount /> },
];

function AppRoutes() {
  const { isAuthenticated } = useAuth();

  return (
    <>
    <ScrollToTop />
    <Routes>
      {/* Public Routes */}
      <Route path="/" element={<LandingPage />} />
      <Route path="/in" element={<Navigate to="/" replace />} />
      <Route path="/signup" element={<Signup />} />
      <Route path="/login" element={<Login />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />
      <Route path="/reset-password" element={<ResetPassword />} />
      <Route path="/accept-invite" element={<AcceptInvite />} />
      <Route path="/verify-email" element={<VerifyEmail />} />
      <Route path="/about" element={<About />} />
      <Route path="/privacy" element={<KeepBusinessName><Privacy /></KeepBusinessName>} />
      <Route path="/terms" element={<KeepBusinessName><Terms /></KeepBusinessName>} />
      <Route path="/cookies" element={<KeepBusinessName><Cookies /></KeepBusinessName>} />

      {/* Protected Routes */}
      {/* Onboarding - requires auth but no onboarding check */}
      <Route
        path="/onboarding"
        element={
          isAuthenticated ? (
            <ProtectedRoute isAuthenticated={isAuthenticated} requiresOnboarding={false}>
              <Onboarding />
            </ProtectedRoute>
          ) : (
            <Navigate to="/login" />
          )
        }
      />

      {/* Kitchen mode: picture buttons for kitchen staff, no onboarding step */}
      {KITCHEN_ROUTES.map(({ path, element }) => (
        <Route key={path} path={path} element={
          isAuthenticated ? (
            <ProtectedRoute isAuthenticated={isAuthenticated} kitchen>{element}</ProtectedRoute>
          ) : (
            <Navigate to="/login" state={{ from: path }} />
          )
        } />
      ))}
      {/* Protected Routes - require onboarding completion */}
      {[
        { path: '/quick-entry',     element: <QuickEntry /> },
        { path: '/analytics',       element: <Analytics /> },
        { path: '/feedback',        element: <Feedback /> },
        { path: '/import',          element: <ImportWizard /> },
        { path: '/waste',           element: <WasteTracking /> },
        { path: '/roi',             element: <ROIDashboard /> },
        { path: '/forecast',        element: <Forecast /> },
        { path: '/sales-overview',  element: <SalesOverview /> },
        { path: '/prep',            element: <KitchenPrep /> },
        { path: '/recipes',         element: <Recipes /> },
        { path: '/hq',              element: <HQDashboard /> },
        { path: '/store',           element: <StoreDashboard /> },
        { path: '/events',          element: <LocalEvents /> },
        { path: '/settings',        element: <Settings /> },
      ].map(({ path, element }) => (
        <Route
          key={path}
          path={path}
          element={
            isAuthenticated ? (
              <ProtectedRoute isAuthenticated={isAuthenticated} requiresOnboarding={true}>
                {element}
              </ProtectedRoute>
            ) : (
              <Navigate to="/login" />
            )
          }
        />
      ))}

      {/* Retired pages: old links and bookmarks go to the pages that replaced them */}
      <Route path="/dashboard" element={<Navigate to="/store" replace />} />
      <Route path="/predictions" element={<Navigate to="/forecast" replace />} />

      <Route path="*" element={<Navigate to="/" />} />
    </Routes>
    </>
  );
}

function App() {
  return (
    <ErrorBoundary>
      <BrowserRouter>
        <AuthProvider>
          <LanguageProvider>
            <AppRoutes />
            <CookieBanner />
          </LanguageProvider>
        </AuthProvider>
      </BrowserRouter>
    </ErrorBoundary>
  );
}

export default App;
