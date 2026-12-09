import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Logo } from '@/components/brand/Logo';
import { Button } from '@/components/ui/Button';
import { api, session } from '@/lib/api';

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
  const [f, setF] = useState({ name: '', email: '', password: '' });
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  const signup = mode === 'signup';

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setErr(''); setBusy(true);
    try {
      const res = signup ? await api.register(f) : await api.login({ email: f.email, password: f.password });
      session.set(res.token, res.user, res.refresh_token);
      nav(signup ? '/onboarding' : '/app');
    } catch (x) { setErr(x instanceof Error ? x.message : 'Something went wrong.'); }
    finally { setBusy(false); }
  }

  return (
    <div className="relative flex min-h-screen flex-col overflow-x-clip bg-paper px-5 py-6 text-ink sm:px-8">
      {/* soft sage blobs, same as the landing hero */}
      <span aria-hidden="true" className="pointer-events-none absolute -left-24 -top-24 h-[360px] w-[360px] rounded-[58%_42%_55%_45%/48%_56%_44%_52%] bg-sky" />
      <span aria-hidden="true" className="pointer-events-none absolute -bottom-32 -right-24 h-[420px] w-[420px] rounded-[42%_58%_44%_56%/56%_42%_58%_44%] bg-sky opacity-70" />

      <header className="relative z-10 flex items-center justify-between">
        <Logo />
        <Link to="/" className="rounded-pill border-2 border-ink-2 px-5 py-2.5 text-label-m font-bold text-ink-2 transition-colors hover:bg-ink-2 hover:text-paper">← Home</Link>
      </header>

      <form onSubmit={submit} className="relative z-10 mx-auto my-auto flex w-full max-w-[440px] flex-col gap-5 py-10">
        <span className="inline-block w-fit rotate-[-3deg] rounded-pill border-2 border-ink bg-volt px-3.5 py-1.5 text-[13px] font-bold shadow-sticker">
          {signup ? 'Free to start ✦' : 'Good to see you ✦'}
        </span>
        <h1 className="font-display text-m-display font-extrabold leading-[1.02] tracking-[-0.035em] text-ink-2 sm:text-[64px]">
          {signup ? 'Start your ' : 'Welcome '}
          <span className="font-serif font-normal italic text-iris">{signup ? 'journey.' : 'back.'}</span>
        </h1>
        <p className="text-body-l text-muted">Guidance, not guarantees. Neev is not an admission authority.</p>

        <div className="flex flex-col gap-4 rounded-[28px] border-[1.5px] border-white/85 bg-white/60 p-6 shadow-[0_14px_40px_rgba(20,38,28,0.12)] backdrop-blur-md">
          {signup && <Field label="Your name" required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} autoComplete="name" />}
          <Field label="Email" type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} autoComplete="email" />
          <Field label="Password" type="password" required minLength={signup ? 8 : 1} value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} autoComplete={signup ? 'new-password' : 'current-password'} />
          {signup && (
            <p className="text-body-s text-muted">
              At least 8 characters with letters and numbers. By creating an account you agree to Neev&apos;s
              Privacy Policy and Terms, and consent to us storing your academic profile to personalise guidance.
              You can export or delete your data at any time.
            </p>
          )}
          {err && <p role="alert" className="rounded-18 bg-coral-light p-3 text-body-s text-ink">{err}</p>}
          <Button type="submit" variant="dark" full loading={busy} arrow>{signup ? 'Create account' : 'Log in'}</Button>
        </div>

        <p className="text-center text-body-s text-muted">
          {signup ? 'Already have an account? ' : 'New here? '}
          <Link to={signup ? '/login' : '/signup'} className="font-bold text-ink-2 underline decoration-volt decoration-2 underline-offset-4">{signup ? 'Log in' : 'Create an account'}</Link>
        </p>
        <Link to="/onboarding" className="text-center text-label-s text-muted underline">Continue without account (enter score directly)</Link>
      </form>
    </div>
  );
}
