import { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Logo } from '@/components/brand/Logo';
import { Button } from '@/components/ui/Button';
import { safeNext } from '@/lib/access';
import { GoogleButton } from '@/components/app/GoogleButton';
import { api, ApiError, session } from '@/lib/api';
import { useAppConfig } from '@/lib/appConfig';
import { LanguageSwitcher, useLanguage } from '@/lib/i18n';
import { useStudent } from '@/lib/StudentContext';

function Field({ label, ...p }: { label: string } & React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <label className="flex flex-col gap-2 text-label-m font-semibold text-ink-2">
      {label}
      <input {...p} className="h-[54px] rounded-pill border-2 border-ink-2/15 bg-white px-5 text-body-m font-normal text-ink outline-none transition-colors placeholder:text-muted/50 focus:border-ink-2" />
    </label>
  );
}

export default function Auth({ mode }: { mode: 'login' | 'signup' }) {
  const nav = useNavigate();
  const [params] = useSearchParams();
  const { t } = useLanguage();
  const { refreshProfile } = useStudent();
  const [f, setF] = useState({ name: '', email: '', password: '' });
  // Referral code from an invite link (?ref=ADMIRO…), remembered in case the visitor browses first.
  const [refCode, setRefCode] = useState(() => {
    const fromUrl = (params.get('ref') || '').trim().toUpperCase().slice(0, 24);
    try {
      if (fromUrl) localStorage.setItem('admiro_ref_code', fromUrl);
      return fromUrl || localStorage.getItem('admiro_ref_code') || '';
    } catch {
      return fromUrl;
    }
  });
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  const signup = mode === 'signup';
  const { config } = useAppConfig();
  const google = config?.google;
  // Google sign-in for an email that already has a password account: confirm that password once.
  const [linkToken, setLinkToken] = useState<string | null>(null);
  const [linkPassword, setLinkPassword] = useState('');

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setErr(''); setBusy(true);
    try {
      const res = signup
        ? await api.register({ ...f, ...(refCode.trim() ? { referral_code: refCode.trim() } : {}) })
        : await api.login({ email: f.email, password: f.password });
      await finish(res, signup);
    } catch (x) { setErr(x instanceof Error ? x.message : t('auth.failed')); }
    finally { setBusy(false); }
  }

  async function googleSignIn(idToken: string, password?: string) {
    setErr(''); setBusy(true);
    try {
      const res = await api.googleLogin({
        id_token: idToken, consent: true, ...(password ? { password } : {}),
        ...(refCode.trim() ? { referral_code: refCode.trim() } : {}),
      });
      setLinkToken(null);
      await finish(res, Boolean(res.created));
    } catch (x) {
      if (x instanceof ApiError && x.code === 'google_link_required') {
        setLinkToken(idToken);
      } else {
        setErr(x instanceof Error ? x.message : t('auth.failed'));
      }
    } finally { setBusy(false); }
  }

  async function finish(res: Awaited<ReturnType<typeof api.login>>, isNew: boolean) {
    {
      if (isNew) try { localStorage.removeItem('admiro_ref_code'); } catch { /* private mode */ }
      session.set(res.token, res.user, res.refresh_token, res.subscription ?? null);
      if (!res.subscription) await api.subscriptionStatus().catch(() => null);
      const next = safeNext(params.get('next'), isNew ? '/onboarding' : '/app');
      if (!session.hasAccess && !next.startsWith('/family')) {
        // Workspace is locked until a plan is active: the paywall is the next step.
        nav(`/pricing?next=${encodeURIComponent(next)}`, { replace: true });
        return;
      }
      if (session.hasAccess) await refreshProfile();
      nav(next, { replace: true });
    }
  }

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-clip bg-paper px-5 py-6 text-ink sm:px-8">
      {/* soft sage blobs, same as the landing hero */}
      <span aria-hidden="true" className="pointer-events-none absolute -left-24 -top-24 h-[360px] w-[360px] rounded-[58%_42%_55%_45%/48%_56%_44%_52%] bg-sky" />
      <span aria-hidden="true" className="pointer-events-none absolute -bottom-32 -right-24 h-[420px] w-[420px] rounded-[42%_58%_44%_56%/56%_42%_58%_44%] bg-sky opacity-70" />

      <header className="relative z-10 flex items-center justify-between">
        <Logo />
        <div className="flex items-center gap-3">
        <LanguageSwitcher />
        <Link to="/" className="rounded-pill border-2 border-ink-2 px-5 py-2.5 text-label-m font-bold text-ink-2 transition-colors hover:bg-ink-2 hover:text-paper">←</Link>
        </div>
      </header>

      <form onSubmit={submit} className="relative z-10 mx-auto my-auto flex w-full max-w-[440px] flex-col gap-5 py-10">
        <span className="inline-block w-fit rotate-[-3deg] rounded-pill border-2 border-ink bg-volt px-3.5 py-1.5 text-[13px] font-bold shadow-sticker">
          {t('landing.eyebrow')} ✦
        </span>
        <h1 className="font-display text-m-h1 font-extrabold leading-[1.06] tracking-[-0.03em] text-ink-2 sm:text-[56px]">
          {signup ? t('auth.create') : t('auth.welcome')}
        </h1>
        <p className="text-body-l text-muted">{t('auth.sub')}</p>

        <div className="flex flex-col gap-4 rounded-[28px] border-[1.5px] border-white/85 bg-white/60 p-6 shadow-[0_14px_40px_rgba(20,38,28,0.12)] backdrop-blur-md">
          {google?.enabled && google.web_client_id && !linkToken && (
            <>
              <GoogleButton clientId={google.web_client_id} onToken={(tok) => googleSignIn(tok)} />
              <p className="text-center text-body-xs text-muted">{t('auth.googleConsent')}</p>
              <div className="flex items-center gap-3 text-label-s text-muted" aria-hidden="true">
                <span className="h-px flex-1 bg-ink-2/15" />{t('auth.or')}<span className="h-px flex-1 bg-ink-2/15" />
              </div>
            </>
          )}
          {linkToken && (
            <div className="flex flex-col gap-3 rounded-18 border-2 border-volt bg-volt/15 p-4">
              <p className="text-body-s text-ink">{t('auth.linkGoogle')}</p>
              <Field label={t('auth.password')} type="password" value={linkPassword} autoComplete="current-password"
                onChange={(e) => setLinkPassword(e.target.value)} />
              <Button type="button" variant="dark" full loading={busy} disabled={!linkPassword}
                onClick={() => googleSignIn(linkToken, linkPassword)}>{t('auth.linkButton')}</Button>
            </div>
          )}
          {signup && <Field label={t('auth.name')} required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} autoComplete="name" />}
          <Field label={t('auth.email')} type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} autoComplete="email" />
          <Field label={t('auth.password')} type="password" required minLength={signup ? 8 : 1} value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} autoComplete={signup ? 'new-password' : 'current-password'} />
          {signup && (
            <Field label={t('ref.field')} value={refCode} maxLength={24} autoComplete="off" onChange={(e) => setRefCode(e.target.value.toUpperCase())} />
          )}
          {signup && (
            <p className="text-body-s text-muted">
              At least 8 characters with letters and numbers. By creating an account you agree to Admiro&apos;s
              Privacy Policy and Terms, and consent to us storing your academic profile to personalise guidance.
              You can export or delete your data at any time.
            </p>
          )}
          {err && <p role="alert" className="rounded-18 bg-coral-light p-3 text-body-s text-ink">{err}</p>}
          <Button type="submit" variant="dark" full loading={busy} arrow>{signup ? t('auth.signup') : t('auth.login')}</Button>
        </div>

        <p className="text-center text-body-s text-muted">
          <Link to={`${signup ? '/login' : '/signup'}${params.get('next') ? `?next=${encodeURIComponent(params.get('next') as string)}` : ''}`} className="font-bold text-ink-2 underline decoration-volt decoration-2 underline-offset-4">{signup ? t('auth.login') : t('auth.signup')}</Link>
        </p>
        <Link to="/pricing" className="text-center text-label-s text-muted underline">{t('common.viewPlans')}</Link>
      </form>
    </div>
  );
}
