import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api, hydrateSession, onAccessChange, session, type SubscriptionStatus } from '@/lib/api';

type Access = {
  /** Session restored from storage (and subscription re-checked once, if online). */
  ready: boolean;
  signedIn: boolean;
  subscribed: boolean;
  subscription: SubscriptionStatus | null;
  /** Re-fetch subscription status from the backend. */
  refresh: () => Promise<SubscriptionStatus | null>;
};

const AccessContext = createContext<Access | null>(null);

function snapshot() {
  return {
    signedIn: Boolean(session.token),
    subscribed: session.hasAccess,
    subscription: session.subscription,
  };
}

/**
 * Tracks "signed in" and "has an active plan". The backend enforces both (401 / 402) —
 * this only decides which screen to show, so a cached flag can never unlock data.
 */
export function AccessProvider({ children }: { children: React.ReactNode }) {
  const [ready, setReady] = useState(false);
  const [state, setState] = useState(snapshot);

  useEffect(() => onAccessChange(() => setState(snapshot())), []);

  useEffect(() => {
    let off = false;
    (async () => {
      await hydrateSession();
      if (off) return;
      setState(snapshot());
      setReady(true);
      if (session.token) {
        // Re-validate the cached plan in the background (expiry, cancellation, revoked token).
        api.subscriptionStatus().catch(() => {});
      }
    })();
    return () => {
      off = true;
    };
  }, []);

  const refresh = useCallback(async () => {
    const s = await api.subscriptionStatus();
    setState(snapshot());
    return s;
  }, []);

  return <AccessContext.Provider value={{ ready, ...state, refresh }}>{children}</AccessContext.Provider>;
}

export function useAccess(): Access {
  const ctx = useContext(AccessContext);
  if (!ctx) throw new Error('useAccess must be inside AccessProvider');
  return ctx;
}
