/**
 * "Continue with Google" using Google Identity Services. Google's script is loaded only when the server
 * has a web client ID (GET /api/config) and the admin has not switched Google login off.
 * The button hands back an ID token; the backend checks it with Google's keys (POST /api/auth/google).
 */
import { useEffect, useRef, useState } from 'react';
import { useLanguage } from '@/lib/i18n';

type GoogleId = {
  initialize: (o: { client_id: string; callback: (r: { credential?: string }) => void; ux_mode?: string; auto_select?: boolean; cancel_on_tap_outside?: boolean }) => void;
  renderButton: (el: HTMLElement, o: Record<string, unknown>) => void;
};
declare global {
  interface Window { google?: { accounts?: { id?: GoogleId } } }
}

const SCRIPT_SRC = 'https://accounts.google.com/gsi/client';
let scriptPromise: Promise<void> | null = null;

function loadScript(): Promise<void> {
  if (window.google?.accounts?.id) return Promise.resolve();
  if (!scriptPromise) {
    scriptPromise = new Promise((resolve, reject) => {
      const el = document.createElement('script');
      el.src = SCRIPT_SRC;
      el.async = true;
      el.onload = () => resolve();
      el.onerror = () => { scriptPromise = null; reject(new Error('Google sign-in could not load.')); };
      document.head.appendChild(el);
    });
  }
  return scriptPromise;
}

export function GoogleButton({ clientId, onToken, onError }: {
  clientId: string;
  onToken: (idToken: string) => void;
  onError?: (message: string) => void;
}) {
  const box = useRef<HTMLDivElement>(null);
  const { lang } = useLanguage();
  const [failed, setFailed] = useState(false);
  const handler = useRef(onToken);
  handler.current = onToken;

  useEffect(() => {
    let cancelled = false;
    loadScript()
      .then(() => {
        const gid = window.google?.accounts?.id;
        if (cancelled || !gid || !box.current) return;
        gid.initialize({
          client_id: clientId,
          callback: (r) => { if (r.credential) handler.current(r.credential); },
          ux_mode: 'popup',
          cancel_on_tap_outside: true,
        });
        box.current.innerHTML = '';
        gid.renderButton(box.current, {
          type: 'standard', theme: 'outline', size: 'large', shape: 'pill', text: 'continue_with',
          width: Math.min(392, box.current.clientWidth || 360), locale: lang === 'en' ? 'en-IN' : `${lang}-IN`,
        });
      })
      .catch((e: Error) => { setFailed(true); onError?.(e.message); });
    return () => { cancelled = true; };
  }, [clientId, lang, onError]);

  if (failed) return null;
  return <div ref={box} className="flex min-h-[44px] w-full justify-center" data-testid="google-button" />;
}
