import { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Logo } from '@/components/brand/Logo';
import { Button } from '@/components/ui/Button';
import { safeNext, useAccess } from '@/lib/access';
import { api, session, type Checkout, type Plan } from '@/lib/api';
import { LanguageSwitcher, useLanguage } from '@/lib/i18n';
import { useStudent } from '@/lib/StudentContext';
import { cn } from '@/lib/cn';

type RazorpayResult = { razorpay_order_id: string; razorpay_payment_id: string; razorpay_signature: string };
type RazorpayCtor = new (opts: Record<string, unknown>) => { open: () => void };

function loadRazorpay(): Promise<RazorpayCtor> {
  const w = window as unknown as { Razorpay?: RazorpayCtor };
  if (w.Razorpay) return Promise.resolve(w.Razorpay);
  return new Promise((resolve, reject) => {
    const s = document.createElement('script');
    s.src = 'https://checkout.razorpay.com/v1/checkout.js';
    s.onload = () => (w.Razorpay ? resolve(w.Razorpay) : reject(new Error('Payment gateway failed to load.')));
    s.onerror = () => reject(new Error('Payment gateway failed to load.'));
    document.body.appendChild(s);
  });
}

async function payWithRazorpay(c: Checkout, email?: string): Promise<RazorpayResult> {
  const Razorpay = await loadRazorpay();
  return new Promise((resolve, reject) => {
    new Razorpay({
      key: c.key_id,
      order_id: c.order_id,
      amount: c.amount_paise,
      currency: c.currency,
      name: 'Neev AI',
      description: c.description,
      prefill: email ? { email } : undefined,
      theme: { color: '#14261C' },
      handler: (r: RazorpayResult) => resolve(r),
      modal: { ondismiss: () => reject(new Error('Payment cancelled.')) },
    }).open();
  });
}

/** Paywall: plan list + checkout. Public to view; choosing a plan requires sign-in. */
export default function Pricing() {
  const nav = useNavigate();
  const [params] = useSearchParams();
  const { t } = useLanguage();
  const { signedIn, subscribed, subscription, refresh } = useAccess();
  const { refreshProfile } = useStudent();
  const [plans, setPlans] = useState<Plan[]>([]);
  const [provider, setProvider] = useState('mock');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState('');
  const next = safeNext(params.get('next'), '/app');
  const preselect = params.get('plan');

  useEffect(() => {
    api
      .plans()
      .then((r) => {
        setPlans(r.plans);
        setProvider(r.payment_provider);
      })
      .catch((e) => setMsg(e instanceof Error ? e.message : String(e)))
      .finally(() => setLoading(false));
    if (session.token) refresh().catch(() => {});
  }, [refresh]);

  async function choose(plan: Plan) {
    setMsg('');
    if (!signedIn) {
      nav(`/signup?next=${encodeURIComponent(`/pricing?plan=${plan.id}&next=${encodeURIComponent(next)}`)}`);
      return;
    }
    setBusy(plan.id);
    try {
      const { checkout } = await api.checkout(plan.id);
      if (checkout.provider === 'mock') {
        await api.activate({ order_id: checkout.order_id });
      } else {
        const r = await payWithRazorpay(checkout, session.user?.email);
        await api.activate({ order_id: r.razorpay_order_id, payment_id: r.razorpay_payment_id, signature: r.razorpay_signature });
      }
      if (session.hasAccess) {
        await refreshProfile();
        nav(next, { replace: true });
      }
    } catch (e) {
      setMsg(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(null);
    }
  }

  const sub = subscription?.subscription;

  return (
    <div className="min-h-screen bg-paper px-5 py-6 text-ink sm:px-8">
      <header className="mx-auto flex max-w-[960px] items-center justify-between gap-3">
        <Logo />
        <div className="flex items-center gap-3">
          <LanguageSwitcher />
          {!signedIn && (
            <Link to={`/login?next=${encodeURIComponent(`/pricing?next=${encodeURIComponent(next)}`)}`} className="text-label-strong text-ink">
              {t('common.signIn')}
            </Link>
          )}
        </div>
      </header>

      <main className="mx-auto flex max-w-[960px] flex-col gap-6 py-10">
        {subscribed && sub ? (
          <section className="flex flex-col gap-3 rounded-28 bg-ink p-6 text-paper">
            <h1 className="font-display text-m-h2 font-extrabold">{t('pay.activeTitle')}</h1>
            <p className="text-body-m text-muted-dark">
              {t('pay.activeUntil', { plan: sub.plan_name, date: new Date(sub.expires_at).toLocaleDateString('en-IN') })} · {t('pay.daysLeft', { n: sub.days_left })}
            </p>
            <div>
              <Button to={next} arrow>{t('pay.continue')}</Button>
            </div>
          </section>
        ) : (
          <section className="flex max-w-[640px] flex-col gap-3">
            <h1 className="font-display text-m-h1 font-extrabold leading-[1.05] tracking-[-0.03em] sm:text-h1">{t('pay.title')}</h1>
            <p className="text-body-l text-muted">{t('pay.sub')}</p>
          </section>
        )}

        {loading ? (
          <p className="text-body-m text-muted">{t('common.loading')}</p>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {plans.map((p) => {
              const on = p.recommended || preselect === p.id;
              return (
                <article key={p.id} className={cn('flex flex-col gap-3 rounded-28 border p-6', on ? 'border-ink bg-ink text-paper' : 'border-line bg-white')}>
                  <div className="flex items-center justify-between gap-2">
                    <h2 className="text-h4 font-bold">{p.name}</h2>
                    {p.recommended && <span className="rounded-pill bg-volt px-3 py-1 text-label-s font-bold text-ink">{t('pay.recommended')}</span>}
                  </div>
                  <p className={cn('font-display text-[44px] font-extrabold leading-none', on && 'text-volt')}>{p.price_display}</p>
                  <p className={cn('text-body-s', on ? 'text-muted-dark' : 'text-muted')}>{t('pay.days', { n: p.duration_days })}</p>
                  <ul className="flex flex-col gap-2">
                    {p.features.map((f) => (
                      <li key={f} className="flex gap-2 text-body-s">
                        <span aria-hidden className={on ? 'text-volt' : 'text-iris'}>✓</span>
                        {f}
                      </li>
                    ))}
                  </ul>
                  <div className="mt-auto pt-2">
                    <Button variant={on ? 'primary' : 'dark'} full loading={busy === p.id} disabled={!!busy} onClick={() => choose(p)}>
                      {t('pay.choose', { plan: p.price_display })}
                    </Button>
                  </div>
                </article>
              );
            })}
          </div>
        )}

        <p className="text-center text-body-s text-muted">{provider === 'mock' ? t('pay.testMode') : t('pay.secure')}</p>
        {msg && <p role="alert" className="rounded-18 bg-coral-light p-3 text-center text-body-s text-ink">{msg}</p>}
        {signedIn && (
          <div className="flex flex-col items-center gap-1 text-body-s text-muted">
            {session.user?.email && <span>{t('pay.signedInAs', { email: session.user.email })}</span>}
            <button
              type="button"
              className="font-bold text-iris underline"
              onClick={async () => {
                await api.logout();
                nav('/', { replace: true });
              }}
            >
              {t('common.signOut')}
            </button>
          </div>
        )}
      </main>
    </div>
  );
}
