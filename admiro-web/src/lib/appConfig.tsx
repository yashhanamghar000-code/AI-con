/**
 * Live app settings from the admin panel (GET /api/config): maintenance mode, feature switches,
 * announcements and the Google sign-in client ID. Re-read every minute, when the tab regains focus,
 * and right away when the server answers "maintenance" or "feature switched off".
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { useLocation } from 'react-router-dom';
import { Logo } from '@/components/brand/Logo';
import { api, type AppConfig, type I18nText } from '@/lib/api';
import { LanguageSwitcher, useLanguage } from '@/lib/i18n';
import type { Lang } from '@/lib/strings';

type Ctx = {
  config: AppConfig | null;
  /** Unknown features and the time before the first load count as on: the server still enforces switches. */
  feature: (key: string) => boolean;
  reload: () => void;
};

const AppConfigContext = createContext<Ctx>({ config: null, feature: () => true, reload: () => {} });
const POLL_MS = 60_000;

export function pickText(text: I18nText | undefined, lang: Lang): string {
  if (!text) return '';
  return text[lang] || text.en || '';
}

export function AppConfigProvider({ children }: { children: ReactNode }) {
  const [config, setConfig] = useState<AppConfig | null>(null);
  const reload = useCallback(() => {
    api.config().then(setConfig).catch(() => { /* keep the last known settings */ });
  }, []);

  useEffect(() => {
    reload();
    const timer = window.setInterval(reload, POLL_MS);
    const onFocus = () => reload();
    window.addEventListener('focus', onFocus);
    window.addEventListener('admiro:config-stale', onFocus);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener('focus', onFocus);
      window.removeEventListener('admiro:config-stale', onFocus);
    };
  }, [reload]);

  const value = useMemo<Ctx>(() => ({
    config,
    feature: (key: string) => config?.features?.[key] ?? true,
    reload,
  }), [config, reload]);
  return <AppConfigContext.Provider value={value}>{children}</AppConfigContext.Provider>;
}

export function useAppConfig(): Ctx {
  return useContext(AppConfigContext);
}

/** Full-page notice while the super admin has the app stopped. The admin panel stays reachable. */
export function MaintenanceGate({ children }: { children: ReactNode }) {
  const { config, reload } = useAppConfig();
  const { pathname } = useLocation();
  const { lang, t } = useLanguage();
  if (!config?.maintenance?.enabled || pathname.startsWith('/admin')) return <>{children}</>;
  return (
    <div className="flex min-h-screen flex-col bg-paper px-6 py-6 text-ink">
      <header className="flex items-center justify-between">
        <Logo />
        <LanguageSwitcher />
      </header>
      <main className="mx-auto my-auto flex max-w-[520px] flex-col items-center gap-5 text-center">
        <span className="text-[56px]" aria-hidden="true">🛠️</span>
        <h1 className="font-display text-m-h1 font-extrabold text-ink-2">{t('app.maintenanceTitle')}</h1>
        <p className="text-body-l text-muted">{pickText(config.maintenance.message, lang)}</p>
        <button type="button" onClick={reload} className="rounded-pill bg-ink px-6 py-3 text-label-m font-bold text-paper">
          {t('common.retry')}
        </button>
      </main>
    </div>
  );
}

const DISMISS_KEY = 'admiro_dismissed_notices';

function readDismissed(): string[] {
  try { return JSON.parse(localStorage.getItem(DISMISS_KEY) || '[]'); } catch { return []; }
}

/** Announcements from the admin panel, shown at the top of the student workspace. */
export function AnnouncementBar() {
  const { config } = useAppConfig();
  const { lang, t } = useLanguage();
  const [dismissed, setDismissed] = useState<string[]>(readDismissed);
  const items = (config?.announcements || []).filter((a) => !dismissed.includes(a.id));
  if (!items.length) return null;
  const tone = { info: 'bg-sky-light border-sky', warning: 'bg-coral-light border-coral', success: 'bg-mint-light border-mint' };
  return (
    <div className="flex flex-col gap-2 px-4 pt-3 sm:px-6 lg:px-8">
      {items.map((a) => (
        <div key={a.id} role="status" className={`flex items-start gap-3 rounded-18 border-2 p-3.5 ${tone[a.level] || tone.info}`}>
          <div className="flex-1">
            <p className="text-label-m font-bold text-ink">{pickText(a.title, lang)}</p>
            <p className="text-body-s text-ink-2">{pickText(a.body, lang)}</p>
          </div>
          <button
            type="button"
            aria-label={t('app.dismiss')}
            className="rounded-pill px-2 text-label-m text-ink-2 hover:bg-white/60"
            onClick={() => {
              const next = [...dismissed, a.id].slice(-50);
              setDismissed(next);
              try { localStorage.setItem(DISMISS_KEY, JSON.stringify(next)); } catch { /* private mode */ }
            }}
          >
            ✕
          </button>
        </div>
      ))}
    </div>
  );
}

/** Shown in place of a page or widget the admin has switched off. */
export function FeatureOff() {
  const { t } = useLanguage();
  return (
    <div role="status" className="m-4 rounded-18 border-2 border-line bg-white p-5 text-center text-body-m text-muted">
      {t('app.featureOff')}
    </div>
  );
}
