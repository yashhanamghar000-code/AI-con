import { useEffect, useState, type ReactNode } from 'react';
import { Button } from '@/components/ui/Button';
import { Icon } from '@/components/ui/Icon';
import { api, ApiError, type ChanceBand, type CollegeExtras, type ReferralSummary, type WhatsAppStatus } from '@/lib/api';
import { cn } from '@/lib/cn';
import { useLanguage } from '@/lib/i18n';

export const errText = (e: unknown) => (e instanceof ApiError || e instanceof Error ? e.message : 'Something went wrong.');

export function ErrorNote({ msg }: { msg: string | null }) {
  if (!msg) return null;
  return (
    <p role="alert" className="rounded-12 border border-coral bg-coral-light px-3 py-2 text-body-s text-ink">
      {msg}
    </p>
  );
}

export function Card({ children, className }: { children: ReactNode; className?: string }) {
  return <section className={cn('rounded-20 border border-line bg-white p-5', className)}>{children}</section>;
}

const BAND_STYLE: Record<ChanceBand, string> = {
  safe: 'bg-volt text-ink',
  target: 'bg-iris-light text-iris',
  dream: 'bg-coral-light text-ink',
  unknown: 'bg-paper-2 text-muted',
};

/** "Your chance: 78%" pill. Shows nothing when the model has no estimate. */
export function ChanceBadge({ chance, band, compact }: { chance?: number | null; band?: ChanceBand; compact?: boolean }) {
  const { t } = useLanguage();
  if (chance == null) return null;
  const b: ChanceBand = band && band !== 'unknown' ? band : chance >= 80 ? 'safe' : chance >= 40 ? 'target' : 'dream';
  return (
    <span
      title={t('chance.note')}
      className={cn('inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded-pill px-2.5 py-0.5 text-label-s', BAND_STYLE[b])}
    >
      {compact ? `${chance}%` : t('chance.label', { n: chance })}{' '}
      <span className="opacity-70">· {t(`chance.${b}` as const)}</span>
    </span>
  );
}

/** Website, phone, official hostel pages and straight-line distance from home. Never invents data. */
export function CollegeExtrasCard({ code, district }: { code: string; district?: string }) {
  const { t } = useLanguage();
  const [x, setX] = useState<CollegeExtras | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    api.collegeExtras(code, district).then((r) => live && setX(r)).catch((e) => live && setErr(errText(e)));
    return () => {
      live = false;
    };
  }, [code, district]);
  if (err) return <ErrorNote msg={err} />;
  if (!x) return null;
  const row = (label: string, value: ReactNode) => (
    <div className="flex items-start justify-between gap-3 border-b border-line/60 py-2 last:border-0">
      <span className="text-body-s text-muted">{label}</span>
      <span className="text-right text-body-s text-ink">{value}</span>
    </div>
  );
  const site = x.website && /^https?:\/\//i.test(x.website) ? x.website : x.website ? `https://${x.website}` : null;
  return (
    <Card className="flex flex-col gap-2" >
      <p className="font-mono text-mono-s uppercase text-muted">{t('cx.title')}</p>
      <div>
        {row(t('cx.website'), site ? <a className="text-iris underline break-all" href={site} target="_blank" rel="noopener noreferrer">{x.website}</a> : '—')}
        {row(t('cx.phone'), x.phone ? <a className="underline" href={`tel:${x.phone.replace(/[^\d+]/g, '')}`}>{x.phone}</a> : '—')}
        {row(t('cx.email'), x.email ? <a className="underline break-all" href={`mailto:${x.email}`}>{x.email}</a> : '—')}
        {row(
          t('cx.hostel'),
          x.hostel_documents.length ? (
            <span className="flex flex-col items-end gap-1">
              {x.hostel_documents.slice(0, 4).map((d) => (
                <a key={d.url} className="text-iris underline" href={d.url} target="_blank" rel="noopener noreferrer">
                  {d.title || d.url}
                </a>
              ))}
            </span>
          ) : (
            <span className="text-muted">{t('cx.hostelNone')}</span>
          ),
        )}
      </div>
      {x.distance_km != null && x.home_district ? (
        <p className="flex items-center gap-2 text-body-s text-ink">
          <Icon name="map-pin" size={16} /> {t('cx.distance', { km: x.distance_km, home: x.home_district })}
        </p>
      ) : (
        <p className="text-body-xs text-muted">{t('cx.setHome')}</p>
      )}
      {x.distance_km != null && <p className="text-body-xs text-muted">{t('cx.distanceNote')}</p>}
    </Card>
  );
}

export function AddToFormButton({ c }: { c: { institute_code: string; institute_name?: string; branch: string; choice_code?: string | null; district?: string | null } }) {
  const { t, lang } = useLanguage();
  const [state, setState] = useState<'idle' | 'busy' | 'added' | 'already'>('idle');
  const [err, setErr] = useState<string | null>(null);
  return (
    <div className="flex flex-col gap-1">
      <Button
        variant="outline"
        size="M"
        loading={state === 'busy'}
        disabled={state !== 'idle'}
        onClick={async () => {
          setState('busy');
          setErr(null);
          try {
            setState(await api.addToOptionForm({ ...c, choice_code: c.choice_code || null }, lang));
          } catch (e) {
            setErr(errText(e));
            setState('idle');
          }
        }}
      >
        {state === 'added' ? t('of.added') : state === 'already' ? t('of.already') : t('of.addToForm')}
      </Button>
      <ErrorNote msg={err} />
    </div>
  );
}

async function share(text: string, url: string): Promise<boolean> {
  const nav = navigator as Navigator & { share?: (d: ShareData) => Promise<void> };
  if (nav.share) {
    try {
      await nav.share({ text, url });
      return true;
    } catch {
      /* user cancelled: fall back to copying */
    }
  }
  try {
    await navigator.clipboard.writeText(`${text}`);
    return true;
  } catch {
    return false;
  }
}

export function FamilyInviteCard() {
  const { t } = useLanguage();
  const [inv, setInv] = useState<{ code: string; expires_at: string; link: string } | null>(null);
  const [parents, setParents] = useState<{ parent_id: string; name: string; email: string }[]>([]);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const loadParents = () => api.familyParents().then(setParents).catch(() => {});
  useEffect(() => {
    loadParents();
  }, []);
  return (
    <Card className="flex flex-col gap-3">
      <div className="flex items-center gap-3">
        <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-12 bg-sky text-ink"><Icon name="users" /></span>
        <span>
          <span className="block text-label-strong text-ink">{t('fam.title')}</span>
          <span className="block text-body-xs text-muted">{t('fam.inviteSub')}</span>
        </span>
      </div>
      {inv ? (
        <div className="flex flex-col gap-2 rounded-14 bg-paper-2 p-3">
          <span className="font-mono text-h5 tracking-[0.2em] text-ink" data-testid="family-code">{inv.code}</span>
          <span className="text-body-xs text-muted">{t('fam.expires', { date: new Date(inv.expires_at).toLocaleString() })}</span>
          <Button
            variant="outline"
            size="M"
            onClick={async () => {
              setCopied(await share(`${t('fam.code', { code: inv.code })} — ${inv.link}`, inv.link));
            }}
          >
            {copied ? t('fam.copied') : t('fam.copy')}
          </Button>
        </div>
      ) : (
        <Button
          variant="dark"
          size="M"
          loading={busy}
          onClick={async () => {
            setBusy(true);
            setErr(null);
            try {
              setInv(await api.familyInvite());
            } catch (e) {
              setErr(errText(e));
            } finally {
              setBusy(false);
            }
          }}
        >
          {t('fam.makeCode')}
        </Button>
      )}
      {parents.length > 0 && (
        <div className="flex flex-col gap-1">
          <p className="text-label-s text-muted">{t('fam.linked')}</p>
          {parents.map((p) => (
            <div key={p.parent_id} className="flex items-center justify-between gap-2 text-body-s">
              <span>{p.name} · <span className="text-muted">{p.email}</span></span>
              <button type="button" className="text-label-s text-coral underline" onClick={() => api.familyUnlink(p.parent_id).then(loadParents)}>
                {t('fam.unlink')}
              </button>
            </div>
          ))}
        </div>
      )}
      <ErrorNote msg={err} />
    </Card>
  );
}

export function ReferralCard() {
  const { t } = useLanguage();
  const [r, setR] = useState<ReferralSummary | null>(null);
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    api.referrals().then(setR).catch(() => {});
  }, []);
  if (!r) return null;
  return (
    <Card className="flex flex-col gap-3">
      <div className="flex items-center gap-3">
        <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-12 bg-volt text-ink"><Icon name="sparkle" /></span>
        <span>
          <span className="block text-label-strong text-ink">{t('ref.title')}</span>
          <span className="block text-body-xs text-muted">{t('ref.sub', { days: r.reward_days })}</span>
        </span>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-14 bg-paper-2 p-3">
        <span>
          <span className="block text-label-s text-muted">{t('ref.code')}</span>
          <span className="font-mono text-h5 tracking-[0.12em]" data-testid="referral-code">{r.code}</span>
        </span>
        <Button variant="outline" size="M" onClick={async () => setCopied(await share(t('ref.shareText', { code: r.code, link: r.link }), r.link))}>
          {copied ? t('fam.copied') : t('ref.share')}
        </Button>
      </div>
      <p className="text-body-xs text-muted">{t('ref.stats', { n: r.invited, r: r.rewarded })}</p>
    </Card>
  );
}

export function WhatsAppCard() {
  const { t } = useLanguage();
  const [st, setSt] = useState<WhatsAppStatus | null>(null);
  const [code, setCode] = useState<{ message: string; display_number: string | null } | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const load = () => api.whatsappStatus().then(setSt).catch(() => {});
  useEffect(() => {
    load();
  }, []);
  if (!st) return null;
  const number = code?.display_number || st.display_number;
  const waLink = number && code ? `https://wa.me/${number.replace(/\D/g, '')}?text=${encodeURIComponent(code.message)}` : null;
  return (
    <Card className="flex flex-col gap-3">
      <div className="flex items-center gap-3">
        <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-12 bg-sky-light text-ink"><Icon name="chat" /></span>
        <span>
          <span className="block text-label-strong text-ink">{t('wa.title')}</span>
          <span className="block text-body-xs text-muted">{t('wa.sub')}</span>
        </span>
      </div>
      {!st.enabled ? (
        <p className="text-body-s text-muted">{t('wa.off')}</p>
      ) : st.linked ? (
        <div className="flex items-center justify-between gap-2">
          <span className="text-body-s">{t('wa.linked', { phone: st.phone || '' })}</span>
          <Button variant="outline" size="M" onClick={() => api.whatsappUnlink().then(load)}>{t('wa.unlink')}</Button>
        </div>
      ) : code ? (
        <div className="flex flex-col gap-2 rounded-14 bg-paper-2 p-3">
          <p className="text-body-s">{t('wa.instr', { msg: code.message, number: number || 'Admiro' })}</p>
          <div className="flex flex-wrap gap-2">
            {waLink && <Button variant="dark" size="M" href={waLink}>{t('wa.open')}</Button>}
            <Button variant="outline" size="M" onClick={load}>{t('common.retry')}</Button>
          </div>
        </div>
      ) : (
        <Button
          variant="dark"
          size="M"
          loading={busy}
          onClick={async () => {
            setBusy(true);
            setErr(null);
            try {
              setCode(await api.whatsappLinkCode());
            } catch (e) {
              setErr(errText(e));
            } finally {
              setBusy(false);
            }
          }}
        >
          {t('wa.getCode')}
        </Button>
      )}
      <ErrorNote msg={err} />
    </Card>
  );
}
