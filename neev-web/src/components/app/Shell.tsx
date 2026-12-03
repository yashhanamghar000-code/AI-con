import { motion } from 'framer-motion';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { Icon, type IconName } from '@/components/ui/Icon';
import { IconButton } from '@/components/ui/atoms';
import { cn } from '@/lib/cn';
import { ease } from '@/lib/motion';
import type { ReactNode } from 'react';

const tabs: { to: string; label: string; icon: IconName; end?: boolean }[] = [
  { to: '/app', label: 'Home', icon: 'home', end: true },
  { to: '/app/chat', label: 'Neev AI', icon: 'sparkle' },
  { to: '/app/colleges', label: 'Colleges', icon: 'building' },
  { to: '/app/journey', label: 'Journey', icon: 'route' },
  { to: '/app/profile', label: 'Profile', icon: 'user' },
];

export function TabBar() {
  const { pathname } = useLocation();
  const active = tabs.find((t) => (t.end ? pathname === t.to : pathname.startsWith(t.to)))?.to;
  return (
    <nav aria-label="App" className="fixed inset-x-4 z-40 mx-auto flex h-[60px] max-w-[398px] items-center justify-between rounded-xl bg-ink p-2 shadow-float" style={{ bottom: 'calc(16px + env(safe-area-inset-bottom))' }}>
      {tabs.map((t) => {
        const on = active === t.to;
        return (
          <NavLink key={t.to} to={t.to} end={t.end} aria-label={t.label} className="relative flex h-11 items-center justify-center" style={{ minWidth: 44 }}>
            {on && <motion.span layoutId="tab-pill" className="absolute inset-0 rounded-pill bg-volt" transition={{ type: 'spring', stiffness: 420, damping: 30 }} />}
            <span className={cn('relative z-10 flex items-center gap-1.5 px-3', on ? 'text-ink' : 'text-muted-dark')}>
              <Icon name={t.icon} />
              {on && <motion.span initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.08 }} className="text-label-s">{t.label}</motion.span>}
            </span>
          </NavLink>
        );
      })}
    </nav>
  );
}

export function TopBar({ title, action }: { title: string; action?: ReactNode }) {
  const nav = useNavigate();
  return (
    <header className="flex h-16 items-center gap-3 px-5">
      <IconButton icon="chevron-left" label="Back" onClick={() => nav(-1)} />
      <h1 className="flex-1 text-center text-h5">{title}</h1>
      {action ?? <span className="w-10" />}
    </header>
  );
}

export function AppShell() {
  const { pathname } = useLocation();
  const hideTabs = pathname.startsWith('/app/chat') || /^\/app\/(colleges\/.+|compare)/.test(pathname);
  return (
    <div className="min-h-screen bg-paper-2 lg:py-6">
      <div className="mx-auto min-h-screen max-w-app bg-paper lg:min-h-[calc(100vh-48px)] lg:rounded-[32px] lg:shadow-float">
        <motion.div key={pathname} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3, ease: ease.out }} className={hideTabs ? '' : 'pb-[110px]'}>
          <Outlet />
        </motion.div>
        {!hideTabs && <TabBar />}
      </div>
    </div>
  );
}

export const Page = ({ children, className }: { children: ReactNode; className?: string }) => (
  <div className={cn('flex flex-col gap-3.5 px-4 pb-6 pt-2', className)}>{children}</div>
);
