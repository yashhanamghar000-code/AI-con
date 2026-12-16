import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { api, onAccessChange, session, type SubscriptionStatus } from '@/lib/api';

type Access = {
  signedIn: boolean;
  subscribed: boolean;
  subscription: SubscriptionStatus | null;
  refresh: () => Promise<SubscriptionStatus | null>;
};

const AccessContext = createContext<Access | null>(null);

const snapshot = () => ({ signedIn: Boolean(session.token), subscribed: session.hasAccess, subscription: session.subscription });

export function AccessProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState(snapshot);

  useEffect(() => onAccessChange(() => setState(snapshot())), []);
  useEffect(() => {
    // Re-validate the cached plan once per load (expiry / cancellation / revoked token).
    if (session.token) api.subscriptionStatus().catch(() => {});
  }, []);

  const refresh = useCallback(async () => {
    const s = await api.subscriptionStatus();
    setState(snapshot());
    return s;
  }, []);

  return <AccessContext.Provider value={{ ...state, refresh }}>{children}</AccessContext.Provider>;
}

export function useAccess(): Access {
  const ctx = useContext(AccessContext);
  if (!ctx) throw new Error('useAccess must be inside AccessProvider');
  return ctx;
}

/**
 * Auth + active-subscription guard for /app/* and /onboarding. Nothing protected renders
 * without both, so deep links can't bypass the paywall (the API also answers 401/402).
 */
export function RequireAccess({ children }: { children: ReactNode }) {
  const { signedIn, subscribed } = useAccess();
  const location = useLocation();
  const next = encodeURIComponent(location.pathname + location.search);
  if (!signedIn) return <Navigate to={`/login?next=${next}`} replace />;
  if (!subscribed) return <Navigate to={`/pricing?next=${next}`} replace />;
  return <>{children}</>;
}

/** Only allow same-site relative redirects. */
export function safeNext(raw: string | null | undefined, fallback = '/app'): string {
  if (!raw) return fallback;
  try {
    const v = decodeURIComponent(raw);
    return v.startsWith('/') && !v.startsWith('//') ? v : fallback;
  } catch {
    return fallback;
  }
}
