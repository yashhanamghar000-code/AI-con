import { motion } from 'framer-motion';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { Logo } from '@/components/brand/Logo';
import { Icon, type IconName } from '@/components/ui/Icon';
import { IconButton } from '@/components/ui/atoms';
import { useStudent } from '@/lib/StudentContext';
import { api, session } from '@/lib/api';
import { cn } from '@/lib/cn';
import { ease } from '@/lib/motion';
import { LanguageSwitcher, useLanguage, type StringKey } from '@/lib/i18n';
import type { ReactNode } from 'react';
import { AnnouncementBar } from '@/lib/appConfig';

const tabs: { to: string; label: StringKey; icon: IconName; end?: boolean }[] = [
  { to: '/app', label: 'tab.home', icon: 'home', end: true },
  { to: '/app/chat', label: 'tab.chat', icon: 'sparkle' },
  { to: '/app/colleges', label: 'tab.colleges', icon: 'building' },
  { to: '/app/tools', label: 'tab.tools', icon: 'target' },
  { to: '/app/journey', label: 'tab.journey', icon: 'route' },
  { to: '/app/profile', label: 'tab.profile', icon: 'user' },
];

/** Persistent Downside Dashboard Dock — visible across ALL app screens (including Chat on phone & web). */
export function TabBar() {
  const { pathname } = useLocation();
  const { t } = useLanguage();
  const active = tabs.find((t) => (t.end ? pathname === t.to : pathname.startsWith(t.to)))?.to;
  return (
    <nav
      aria-label="App Downside Dashboard"
      className="fixed inset-x-3 z-40 mx-auto flex h-[62px] max-w-[460px] items-center justify-between rounded-2xl border border-ink-3/70 bg-ink/95 p-2 shadow-float backdrop-blur-md lg:max-w-[560px]"
      style={{ bottom: 'calc(12px + env(safe-area-inset-bottom))' }}
    >
      {tabs.map((tab) => {
        const on = active === tab.to;
        const label = t(tab.label);
        return (
          <NavLink
            key={tab.to}
            to={tab.to}
            end={tab.end}
            aria-label={label}
            className="relative flex h-11 items-center justify-center rounded-pill transition-colors"
            style={{ minWidth: 48 }}
          >
            {on && (
              <motion.span
                layoutId="tab-pill"
                className="absolute inset-0 rounded-pill bg-volt"
                transition={{ type: 'spring', stiffness: 420, damping: 30 }}
              />
            )}
            <span className={cn('relative z-10 flex items-center gap-1.5 px-3', on ? 'text-ink' : 'text-muted-dark hover:text-paper')}>
              <Icon name={tab.icon} />
              <span className={cn('whitespace-nowrap text-label-s', on ? 'font-semibold' : 'hidden sm:inline')}>{label}</span>
            </span>
          </NavLink>
        );
      })}
    </nav>
  );
}

/** Dedicated Website Top Header for Desktop/Tablet Web UI */
function WebAppHeader() {
  const { profile } = useStudent();
  const nav = useNavigate();
  const { t } = useLanguage();
  const user = session.user;
  return (
    <header className="sticky top-0 z-30 hidden border-b border-line bg-paper/90 backdrop-blur-md lg:block">
      <div className="mx-auto flex h-16 max-w-[1240px] items-center justify-between px-8">
        <div className="flex items-center gap-4">
          <Logo />
          <span className="rounded-pill border border-line bg-white px-2.5 py-1 font-mono text-mono-s uppercase text-iris">
            Web Workspace
          </span>
        </div>

        <div className="flex items-center gap-3">
          <LanguageSwitcher />
          <Link
            to="/app/profile"
            className="flex items-center gap-2 rounded-pill border border-line bg-white px-3.5 py-1.5 text-label-s text-ink hover:border-ink"
          >
            <span className="h-2 w-2 rounded-full bg-mint" />
            <span>{profile.percentile != null ? `${profile.percentile.toFixed(2)} %ile` : t('home.setupScore')}</span>
            <span className="text-muted">·</span>
            <span>{profile.category}</span>
            {(profile.locations[0] || profile.district) && (
              <>
                <span className="text-muted">·</span>
                <span>{profile.locations[0] || profile.district}</span>
              </>
            )}
          </Link>
          {user ? (
            <button
              type="button"
              onClick={async () => {
                await api.logout();
                nav('/');
              }}
              className="rounded-pill border border-line bg-white px-3.5 py-1.5 text-label-s text-ink hover:bg-ink hover:text-paper"
            >
              {t('common.signOut')}
            </button>
          ) : (
            <Link to="/login" className="rounded-pill bg-ink px-4 py-1.5 text-label-s text-paper">
              {t('common.signIn')}
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}

export function TopBar({ title, action }: { title: string; action?: ReactNode }) {
  const nav = useNavigate();
  return (
    <header className="flex h-14 items-center gap-3 border-b border-line/60 bg-paper/80 px-4 backdrop-blur-sm lg:px-8">
      <IconButton icon="chevron-left" label="Back" onClick={() => nav(-1)} />
      <h1 className="flex-1 text-center text-h5 lg:text-left">{title}</h1>
      {action ?? <span className="w-10" />}
    </header>
  );
}

export function AppShell() {
  const { pathname } = useLocation();
  const isChat = pathname.startsWith('/app/chat');

  return (
    <div className="min-h-screen bg-paper text-ink">
      <WebAppHeader />
      <div className="mx-auto w-full max-w-[1240px]">
        <motion.div
          key={pathname}
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.24, ease: ease.out }}
          className={isChat ? 'pb-[86px]' : 'pb-[104px]'}
        >
          {!isChat && <AnnouncementBar />}
          <Outlet />
        </motion.div>
      </div>
      {/* Downside Dashboard remains persistently mounted across ALL routes including Chat */}
      <TabBar />
    </div>
  );
}

export const Page = ({ children, className }: { children: ReactNode; className?: string }) => (
  <div className={cn('flex flex-col gap-4 px-4 pb-6 pt-3 sm:px-6 lg:px-8 lg:pt-6', className)}>{children}</div>
);
