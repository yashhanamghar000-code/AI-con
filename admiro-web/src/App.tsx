import { Route, Routes, useLocation } from 'react-router-dom';
import { AnimatePresence, motion } from 'framer-motion';
import { lazy, Suspense, useEffect } from 'react';
import { AppShell } from '@/components/app/Shell';
import { AccessProvider, RequireAccess } from '@/lib/access';
import { AppConfigProvider, FeatureOff, MaintenanceGate, useAppConfig } from '@/lib/appConfig';
import { LanguageProvider } from '@/lib/i18n';
import { RouteSeo } from '@/lib/seo';
import { StudentProvider } from '@/lib/StudentContext';
import Pricing from '@/pages/Pricing';
import Landing from '@/pages/Landing';
import Parents from '@/pages/Parents';
import Auth from '@/pages/Auth';
import Onboarding from '@/pages/Onboarding';
import Dashboard from '@/pages/app/Dashboard';
import Chat from '@/pages/app/Chat';
import Colleges from '@/pages/app/Colleges';
import { CollegeDetails, Compare } from '@/pages/app/Details';
import { Documents, Journey } from '@/pages/app/Journey';
import Profile from '@/pages/app/Profile';
import { Aptitude, Branches, Practice, Tools } from '@/pages/app/Tools';
import { AllotmentPage, CounsellorPage, NotificationsPage, OptionFormPage } from '@/pages/app/Admission';
import { CostPage, SimulatorPage } from '@/pages/app/Planner';
import Family from '@/pages/Family';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/Button';

// The admin panel is a separate bundle: students never download it.
const AdminApp = lazy(() => import('@/admin/AdminApp'));

function NotFound() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-4 bg-ink px-6 text-center text-paper">
      <p className="font-mono text-mono-m uppercase text-volt">404</p>
      <h1 className="font-display text-m-h1">This step doesn’t exist.</h1>
      <Button to="/" arrow>Back home</Button>
      <Link to="/app" className="text-label-m text-muted-dark underline">Open workspace</Link>
    </div>
  );
}

/** A page the super admin has switched off shows a short notice instead (the API refuses it as well). */
function Gate({ feature, children }: { feature: string; children: React.ReactNode }) {
  const { feature: on } = useAppConfig();
  return on(feature) ? <>{children}</> : <FeatureOff />;
}

function ScrollTop() {
  const { pathname, hash } = useLocation();
  useEffect(() => { if (!hash) window.scrollTo(0, 0); }, [pathname, hash]);
  return null;
}

export default function App() {
  const location = useLocation();
  const group = location.pathname.startsWith('/app') ? 'app' : location.pathname.startsWith('/admin') ? 'admin' : location.pathname;
  return (
    <LanguageProvider>
    <AppConfigProvider>
    <MaintenanceGate>
    <AccessProvider>
    <StudentProvider>
      <ScrollTop />
      <RouteSeo />
      <AnimatePresence mode="wait" initial={false}>
        <motion.div key={group} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.25 }}>
          <Routes location={location}>
            <Route path="/" element={<Landing />} />
            <Route path="/parents" element={<Parents />} />
            <Route path="/login" element={<Auth mode="login" />} />
            <Route path="/signup" element={<Auth mode="signup" />} />
            <Route path="/pricing" element={<Pricing />} />
            <Route path="/family" element={<Family />} />
            <Route path="/subscribe" element={<Pricing />} />
            {/* Workspace: auth + active subscription required (deep links included) */}
            <Route path="/onboarding" element={<RequireAccess><Onboarding /></RequireAccess>} />
            <Route path="/app" element={<RequireAccess><AppShell /></RequireAccess>}>
              <Route index element={<Dashboard />} />
              <Route path="chat" element={<Gate feature="chat"><Chat /></Gate>} />
              <Route path="colleges" element={<Gate feature="colleges"><Colleges /></Gate>} />
              <Route path="colleges/:id" element={<CollegeDetails />} />
              <Route path="compare" element={<Compare />} />
              <Route path="journey" element={<Gate feature="journey"><Journey /></Gate>} />
              <Route path="journey/documents" element={<Documents />} />
              <Route path="profile" element={<Profile />} />
              <Route path="tools" element={<Tools />} />
              <Route path="tools/aptitude" element={<Aptitude />} />
              <Route path="tools/branches" element={<Branches />} />
              <Route path="tools/practice" element={<Practice />} />
              <Route path="tools/option-form" element={<Gate feature="option_form"><OptionFormPage /></Gate>} />
              <Route path="tools/allotment" element={<Gate feature="allotment_advisor"><AllotmentPage /></Gate>} />
              <Route path="tools/simulator" element={<Gate feature="simulator"><SimulatorPage /></Gate>} />
              <Route path="tools/costs" element={<Gate feature="cost_calculator"><CostPage /></Gate>} />
              <Route path="notifications" element={<NotificationsPage />} />
              <Route path="counsellor" element={<CounsellorPage />} />
            </Route>
            <Route path="/admin/*" element={<Suspense fallback={<div className="min-h-screen bg-ink" />}><AdminApp /></Suspense>} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </motion.div>
      </AnimatePresence>
    </StudentProvider>
    </AccessProvider>
    </MaintenanceGate>
    </AppConfigProvider>
    </LanguageProvider>
  );
}
