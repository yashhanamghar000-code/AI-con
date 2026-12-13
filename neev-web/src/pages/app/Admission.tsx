import { useCallback, useEffect, useMemo, useState } from 'react';
import { Page, TopBar } from '@/components/app/Shell';
import { Card, ChanceBadge, ErrorNote, errText } from '@/components/app/AdmissionWidgets';
import { Button } from '@/components/ui/Button';
import { Icon } from '@/components/ui/Icon';
import {
  api,
  session,
  type AllotmentAdvice,
  type AllotmentInput,
  type AllotmentRecord,
  type AppNotification,
  type Check,
  type Insights,
  type OptionAudit,
  type OptionChoice,
  type StaffStudent,
  type StudentSummary,
} from '@/lib/api';
import { cn } from '@/lib/cn';
import { useLanguage } from '@/lib/i18n';

const inputCls = 'h-11 w-full rounded-12 border border-line bg-white px-3 text-body-s outline-none focus:border-ink';

const STATUS_STYLE: Record<Check['status'], string> = {
  ok: 'border-iris/40 bg-iris-light',
  warn: 'border-volt bg-[#FFF6D9]',
  fail: 'border-coral bg-coral-light',
};
const STATUS_ICON: Record<Check['status'], string> = { ok: '✓', warn: '!', fail: '✕' };

export function AuditView({ audit }: { audit: OptionAudit }) {
  const { t } = useLanguage();
  const head = audit.overall === 'ok' ? t('dc.ok') : audit.overall === 'warn' ? t('dc.warn') : t('dc.fail');
  return (
    <Card className="flex flex-col gap-3" >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-label-strong text-ink" data-testid="audit-overall">{head}</p>
        <p className="text-body-xs text-muted">
          {t('of.bands', { d: audit.bands.dream || 0, t: audit.bands.target || 0, s: audit.bands.safe || 0 })}
        </p>
      </div>
      <ul className="flex flex-col gap-2">
        {audit.checks.map((c) => (
          <li key={c.id} className={cn('flex gap-2 rounded-12 border px-3 py-2 text-body-s text-ink', STATUS_STYLE[c.status])}>
            <span aria-hidden="true" className="font-bold">{STATUS_ICON[c.status]}</span>
            <span>{c.message}</span>
          </li>
        ))}
      </ul>
      <p className="text-body-xs text-muted">{audit.disclaimer}</p>
    </Card>
  );
}

/* ================================================================ Option form */

export function OptionFormPage() {
  const { t, lang } = useLanguage();
  const [choices, setChoices] = useState<OptionChoice[]>([]);
  const [audit, setAudit] = useState<OptionAudit | null>(null);
  const [dirty, setDirty] = useState(false);
  const [draft, setDraft] = useState(false);
  const [busy, setBusy] = useState<'' | 'load' | 'build' | 'check' | 'save'>('load');
  const [err, setErr] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [add, setAdd] = useState({ institute_code: '', branch: '', choice_code: '' });

  const chanceOf = useMemo(() => {
    const m = new Map<string, OptionChoice>();
    (audit?.choices || []).forEach((c) => m.set(`${c.institute_code}|${c.branch.toLowerCase()}`, c));
    return (c: OptionChoice) => m.get(`${c.institute_code}|${c.branch.toLowerCase()}`);
  }, [audit]);

  useEffect(() => {
    let live = true;
    api
      .optionForm(lang)
      .then((f) => {
        if (!live) return;
        setChoices(f.choices);
        setAudit(f.audit);
      })
      .catch((e) => live && setErr(errText(e)))
      .finally(() => live && setBusy(''));
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const change = (next: OptionChoice[]) => {
    setChoices(next);
    setDirty(true);
    setSaved(false);
  };
  const move = (i: number, d: -1 | 1) => {
    const j = i + d;
    if (j < 0 || j >= choices.length) return;
    const next = [...choices];
    [next[i], next[j]] = [next[j], next[i]];
    change(next);
  };
  const run = useCallback(
    async (kind: 'build' | 'check' | 'save') => {
      setBusy(kind);
      setErr(null);
      try {
        if (kind === 'build') {
          const f = await api.buildOptionForm(lang);
          setChoices(f.choices);
          setAudit(f.audit);
          setDirty(true);
          setDraft(true);
          setSaved(false);
        } else if (kind === 'check') {
          setAudit(await api.checkOptionForm(choices, lang));
        } else {
          const f = await api.saveOptionForm(choices, lang);
          setAudit(f.audit);
          setDirty(false);
          setDraft(false);
          setSaved(true);
        }
      } catch (e) {
        setErr(errText(e));
      } finally {
        setBusy('');
      }
    },
    [choices, lang],
  );

  return (
    <>
      <TopBar title={t('of.title')} />
      <Page>
        <p className="text-body-s text-muted">{t('of.sub')}</p>
        <div className="flex flex-wrap gap-2">
          <Button variant="primary" size="M" loading={busy === 'build'} disabled={!!busy} onClick={() => run('build')}>
            {busy === 'build' ? t('of.building') : t('of.build')}
          </Button>
          <Button variant="outline" size="M" loading={busy === 'check'} disabled={!!busy || !choices.length} onClick={() => run('check')}>
            {t('of.check')}
          </Button>
          {dirty || !saved ? (
            <Button variant="dark" size="M" loading={busy === 'save'} disabled={!!busy || !dirty} onClick={() => run('save')}>
              {t('of.save')}
            </Button>
          ) : (
            <span className="inline-flex h-11 items-center gap-1 px-2 text-label-m text-iris" role="status">
              <Icon name="check" size={16} /> {t('of.saved')}
            </span>
          )}
          <Button variant="outline" size="M" disabled={!!busy || dirty || !choices.length} onClick={() => api.downloadOptionFormCsv().catch((e) => setErr(errText(e)))}>
            {t('of.export')}
          </Button>
        </div>
        {draft && <p className="rounded-12 bg-sky-light px-3 py-2 text-body-s text-ink">{t('of.draft')}</p>}
        {dirty && !draft && <p className="text-body-xs text-muted">{t('of.unsaved')}</p>}
        <ErrorNote msg={err} />
        {audit && audit.choices.length > 0 && <AuditView audit={audit} />}

        <Card className="flex flex-col gap-2">
          <p className="font-mono text-mono-s uppercase text-muted">{t('of.count', { n: choices.length })}</p>
          {busy === 'load' ? (
            <p className="text-body-s text-muted">{t('common.loading')}</p>
          ) : choices.length === 0 ? (
            <p className="text-body-s text-muted">{t('of.empty')}</p>
          ) : (
            <ol className="flex flex-col gap-2" data-testid="option-list">
              {choices.map((c, i) => {
                const ev = chanceOf(c);
                return (
                  <li key={`${c.institute_code}-${c.branch}-${i}`} className="flex items-center gap-2 rounded-14 border border-line p-3">
                    <span className="w-7 shrink-0 text-center font-mono text-label-m text-muted">{i + 1}</span>
                    <span className="min-w-0 flex-1">
                      <span className="line-clamp-2 block text-label-strong text-ink">{c.institute_name || c.institute_code}</span>
                      <span className="line-clamp-2 block text-body-xs text-muted">
                        {c.branch}
                        {c.choice_code ? ` · ${c.choice_code}` : ''}
                      </span>
                    </span>
                    <span className="flex shrink-0 flex-col items-end gap-1.5 sm:flex-row sm:items-center">
                    <ChanceBadge chance={ev?.chance ?? c.chance} band={ev?.band ?? c.band} compact />
                    <span className="flex shrink-0 gap-1">
                      <button type="button" aria-label={t('of.up')} disabled={i === 0} onClick={() => move(i, -1)} className="h-8 w-8 rounded-10 border border-line disabled:opacity-30">↑</button>
                      <button type="button" aria-label={t('of.down')} disabled={i === choices.length - 1} onClick={() => move(i, 1)} className="h-8 w-8 rounded-10 border border-line disabled:opacity-30">↓</button>
                      <button type="button" aria-label={t('common.remove')} onClick={() => change(choices.filter((_, k) => k !== i))} className="h-8 w-8 rounded-10 border border-line text-coral">
                        <Icon name="x" size={14} className="mx-auto" />
                      </button>
                    </span>
                    </span>
                  </li>
                );
              })}
            </ol>
          )}
          <form
            className="mt-2 grid gap-2 sm:grid-cols-[1fr_2fr_1.3fr_auto]"
            onSubmit={(e) => {
              e.preventDefault();
              if (!add.institute_code.trim() || !add.branch.trim()) return;
              change([...choices, { institute_code: add.institute_code.trim(), branch: add.branch.trim(), choice_code: add.choice_code.trim() || null }]);
              setAdd({ institute_code: '', branch: '', choice_code: '' });
            }}
          >
            <input className={inputCls} placeholder={t('of.instCode')} aria-label={t('of.instCode')} value={add.institute_code} maxLength={12} onChange={(e) => setAdd({ ...add, institute_code: e.target.value })} />
            <input className={inputCls} placeholder={t('of.branch')} aria-label={t('of.branch')} value={add.branch} maxLength={120} onChange={(e) => setAdd({ ...add, branch: e.target.value })} />
            <input className={inputCls} placeholder={t('of.choiceCode')} aria-label={t('of.choiceCode')} value={add.choice_code} maxLength={12} onChange={(e) => setAdd({ ...add, choice_code: e.target.value })} />
            <Button type="submit" variant="outline" size="M">{t('of.add')}</Button>
          </form>
        </Card>
      </Page>
    </>
  );
}

/* ================================================================ Allotment */

const DECISION_STYLE: Record<AllotmentAdvice['decision'], string> = {
  AUTO_FREEZE: 'bg-volt',
  FREEZE: 'bg-volt',
  FLOAT: 'bg-iris-light',
  SLIDE: 'bg-sky',
  NOT_ALLOTTED: 'bg-coral-light',
};

export function AllotmentPage() {
  const { t, lang } = useLanguage();
  const [f, setF] = useState<AllotmentInput>({ cap_round: 1, allotted: true, institute_name: '', institute_code: '', branch: '', preference_no: null, last_round: false });
  const [advice, setAdvice] = useState<AllotmentAdvice | null>(null);
  const [history, setHistory] = useState<AllotmentRecord[]>([]);
  const [prefilled, setPrefilled] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(
    (applyPrefill: boolean) =>
      api
        .allotments()
        .then((r) => {
          setHistory(r.history);
          if (applyPrefill && r.prefill && (r.prefill.institute_name || r.prefill.institute_code)) {
            setF((x) => ({ ...x, ...Object.fromEntries(Object.entries(r.prefill || {}).filter(([, v]) => v != null && v !== '')) }));
            setPrefilled(true);
          }
        })
        .catch((e) => setErr(errText(e))),
    [],
  );
  useEffect(() => {
    load(true);
  }, [load]);

  return (
    <>
      <TopBar title={t('al.title')} />
      <Page>
        <p className="text-body-s text-muted">{t('al.sub')}</p>
        <Card>
          <form
            className="flex flex-col gap-3"
            onSubmit={async (e) => {
              e.preventDefault();
              setBusy(true);
              setErr(null);
              try {
                const r = await api.recordAllotment({ ...f, preference_no: f.preference_no || null, language: lang });
                setAdvice(r.advice);
                load(false);
              } catch (x) {
                setErr(errText(x));
              } finally {
                setBusy(false);
              }
            }}
          >
            {prefilled && <p className="rounded-12 bg-sky-light px-3 py-2 text-body-s">{t('al.prefilled')}</p>}
            <label className="flex flex-col gap-1 text-label-s text-muted">
              {t('al.round')}
              <select className={inputCls} value={f.cap_round} onChange={(e) => setF({ ...f, cap_round: Number(e.target.value) })}>
                {[1, 2, 3, 4].map((n) => (
                  <option key={n} value={n}>{n}</option>
                ))}
              </select>
            </label>
            <div className="flex gap-2" role="group">
              {([true, false] as const).map((v) => (
                <button
                  key={String(v)}
                  type="button"
                  aria-pressed={f.allotted === v}
                  onClick={() => setF({ ...f, allotted: v })}
                  className={cn('flex-1 rounded-12 border px-3 py-2 text-label-m', f.allotted === v ? 'border-ink bg-ink text-paper' : 'border-line bg-white')}
                >
                  {v ? t('al.gotSeat') : t('al.noSeat')}
                </button>
              ))}
            </div>
            {f.allotted && (
              <>
                <input className={inputCls} required={!f.institute_code} placeholder={t('al.college')} aria-label={t('al.college')} value={f.institute_name || ''} maxLength={200} onChange={(e) => setF({ ...f, institute_name: e.target.value })} />
                <div className="grid gap-2 sm:grid-cols-3">
                  <input className={inputCls} placeholder={t('al.instCode')} aria-label={t('al.instCode')} value={f.institute_code || ''} maxLength={12} onChange={(e) => setF({ ...f, institute_code: e.target.value })} />
                  <input className={inputCls} placeholder={t('of.branch')} aria-label={t('of.branch')} value={f.branch || ''} maxLength={120} onChange={(e) => setF({ ...f, branch: e.target.value })} />
                  <input className={inputCls} type="number" min={1} max={300} placeholder={t('al.pref')} aria-label={t('al.pref')} value={f.preference_no ?? ''} onChange={(e) => setF({ ...f, preference_no: e.target.value ? Number(e.target.value) : null })} />
                </div>
                <label className="flex items-center gap-2 text-body-s">
                  <input type="checkbox" checked={!!f.last_round} onChange={(e) => setF({ ...f, last_round: e.target.checked })} />
                  {t('al.lastRound')}
                </label>
              </>
            )}
            <Button type="submit" variant="dark" size="M" loading={busy}>{t('al.submit')}</Button>
            <p className="text-body-xs text-muted">{t('al.noForm')}</p>
          </form>
        </Card>
        <ErrorNote msg={err} />
        {advice && (
          <Card className="flex flex-col gap-3" >
            <span className={cn('w-fit rounded-pill px-3 py-1 text-label-strong text-ink', DECISION_STYLE[advice.decision])} data-testid="allot-decision">
              {advice.title}
            </span>
            <p className="text-body-m text-ink">{advice.explanation}</p>
            {advice.higher_choices.length > 0 && (
              <div>
                <p className="text-label-s text-muted">{t('al.higher')}</p>
                <ul className="mt-1 flex flex-col gap-1">
                  {advice.higher_choices.map((h) => (
                    <li key={h.preference_no} className="flex items-center justify-between gap-2 text-body-s">
                      <span className="min-w-0 truncate">{h.preference_no}. {h.institute_name} · {h.branch}</span>
                      <ChanceBadge chance={h.chance} compact />
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <div>
              <p className="text-label-s text-muted">{t('al.steps')}</p>
              <ol className="mt-1 list-decimal pl-5 text-body-s">
                {advice.steps.map((s) => <li key={s}>{s}</li>)}
              </ol>
            </div>
            <p className="text-body-xs text-muted">{advice.disclaimer}</p>
          </Card>
        )}
        {history.length > 0 && (
          <Card>
            <p className="font-mono text-mono-s uppercase text-muted">{t('al.history')}</p>
            <ul className="mt-2 flex flex-col gap-1">
              {history.map((h) => (
                <li key={h.id} className="flex justify-between gap-2 text-body-s">
                  <span className="min-w-0 truncate">
                    {t('al.round')} {h.cap_round}: {h.allotment.allotted ? `${h.allotment.institute_name || h.allotment.institute_code} · ${h.allotment.branch || ''}` : t('al.noSeat')}
                  </span>
                  <span className="shrink-0 font-mono text-label-s">{h.decision}</span>
                </li>
              ))}
            </ul>
          </Card>
        )}
      </Page>
    </>
  );
}

/* ================================================================ Notifications */

export function NotificationsPage() {
  const { t } = useLanguage();
  const [items, setItems] = useState<AppNotification[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    api.notifications().then(setItems).catch((e) => setErr(errText(e)));
  }, []);
  return (
    <>
      <TopBar title={t('nt.title')} />
      <Page>
        <ErrorNote msg={err} />
        {items == null ? (
          !err && <p className="text-body-s text-muted">{t('common.loading')}</p>
        ) : items.length === 0 ? (
          <p className="text-body-s text-muted">{t('nt.empty')}</p>
        ) : (
          <ul className="flex flex-col gap-2">
            {items.map((n) => (
              <li key={n.id} className={cn('flex items-start gap-3 rounded-14 border p-3', n.read_at ? 'border-line bg-white' : 'border-ink bg-sky-light')}>
                <Icon name={n.kind === 'counsellor_note' ? 'user' : 'bell'} className="mt-0.5 shrink-0" />
                <span className="min-w-0 flex-1">
                  <span className="block text-body-s text-ink">{n.message}</span>
                  <span className="block text-body-xs text-muted">{new Date(n.created_at).toLocaleString()}</span>
                </span>
                {!n.read_at && (
                  <button
                    type="button"
                    className="shrink-0 text-label-s text-iris underline"
                    onClick={() =>
                      api.markNotificationRead(n.id).then(() => setItems((xs) => (xs || []).map((x) => (x.id === n.id ? { ...x, read_at: new Date().toISOString() } : x))))
                    }
                  >
                    {t('nt.markRead')}
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </Page>
    </>
  );
}

/* ================================================================ Student summary (parent + counsellor) */

export function StudentSummaryView({ s }: { s: StudentSummary }) {
  const { t } = useLanguage();
  const notes = s.notes || s.counsellor_notes || [];
  const tile = (label: string, value: string | number | null | undefined) => (
    <div className="rounded-14 bg-paper-2 p-3">
      <p className="text-label-s text-muted">{label}</p>
      <p className="text-label-strong text-ink">{value ?? '—'}</p>
    </div>
  );
  const none = <p className="text-body-s text-muted">{t('fam.none')}</p>;
  return (
    <div className="flex flex-col gap-3">
      <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
        {tile(t('fam.percentile'), s.profile.percentile)}
        {tile(t('fam.category'), s.profile.category)}
        {tile(t('fam.choices'), s.option_form.count)}
        {tile(t('fam.checklist'), `${s.checklist.done}/${s.checklist.total}`)}
      </div>
      <p className="text-body-xs text-muted">{t('fam.lastActive')}: {s.last_login_at ? new Date(s.last_login_at).toLocaleString() : '—'}</p>
      <Card>
        <p className="font-mono text-mono-s uppercase text-muted">{t('fam.choices')}</p>
        {s.option_form.top.length ? (
          <ol className="mt-2 list-decimal pl-5 text-body-s">
            {s.option_form.top.map((c, i) => <li key={i}>{c.institute_name} · {c.branch}</li>)}
          </ol>
        ) : none}
      </Card>
      <div className="grid gap-3 md:grid-cols-2">
        <Card>
          <p className="font-mono text-mono-s uppercase text-muted">{t('fam.aptitude')}</p>
          {s.aptitude.top_branches.length ? (
            <ul className="mt-2 text-body-s">{s.aptitude.top_branches.map((b) => <li key={b.name}>{b.name}{b.fit != null ? ` · ${b.fit}%` : ''}</li>)}</ul>
          ) : none}
        </Card>
        <Card>
          <p className="font-mono text-mono-s uppercase text-muted">{t('fam.practice')}</p>
          {s.practice.length ? (
            <ul className="mt-2 text-body-s">{s.practice.map((p, i) => <li key={i}>{p.score}/{p.max_score} · {new Date(p.taken_at).toLocaleDateString()}</li>)}</ul>
          ) : none}
        </Card>
      </div>
      <Card>
        <p className="font-mono text-mono-s uppercase text-muted">{t('fam.allotments')}</p>
        {s.allotments.length ? (
          <ul className="mt-2 text-body-s">{s.allotments.map((a, i) => <li key={i}>{t('al.round')} {a.cap_round}: {a.institute_name || '—'} {a.branch ? `· ${a.branch}` : ''} {a.decision ? `· ${a.decision}` : ''}</li>)}</ul>
        ) : none}
      </Card>
      <Card>
        <p className="font-mono text-mono-s uppercase text-muted">{t('fam.notes')}</p>
        {notes.length ? (
          <ul className="mt-2 flex flex-col gap-2">
            {notes.map((n) => (
              <li key={n.id} className="rounded-12 bg-paper-2 p-2 text-body-s">
                {n.note}
                <span className="block text-body-xs text-muted">
                  {n.author ? `${n.author} · ` : ''}{new Date(n.created_at).toLocaleDateString()}{!n.shared ? ` · ${t('cs.private')}` : ''}
                </span>
              </li>
            ))}
          </ul>
        ) : none}
      </Card>
    </div>
  );
}

/* ================================================================ Counsellor / admin dashboard */

export function CounsellorPage() {
  const { t } = useLanguage();
  const [q, setQ] = useState('');
  const [list, setList] = useState<{ students: StaffStudent[]; total: number } | null>(null);
  const [sel, setSel] = useState<StudentSummary | null>(null);
  const [ins, setIns] = useState<Insights | null>(null);
  const [note, setNote] = useState('');
  const [shared, setShared] = useState(true);
  const [err, setErr] = useState<string | null>(null);
  const isStaff = ['counselor', 'admin'].includes(String(session.user?.role || ''));

  useEffect(() => {
    if (!isStaff) return;
    api.staffInsights(30).then(setIns).catch((e) => setErr(errText(e)));
  }, [isStaff]);
  useEffect(() => {
    if (!isStaff) return;
    const h = setTimeout(() => api.staffStudents(q).then(setList).catch((e) => setErr(errText(e))), 250);
    return () => clearTimeout(h);
  }, [q, isStaff]);
  const open = (id: string) => api.staffStudent(id).then(setSel).catch((e) => setErr(errText(e)));

  if (!isStaff) {
    return (
      <>
        <TopBar title={t('cs.title')} />
        <Page><ErrorNote msg="You do not have permission to perform this action." /></Page>
      </>
    );
  }
  return (
    <>
      <TopBar title={t('cs.title')} />
      <Page>
        <ErrorNote msg={err} />
        {ins && (
          <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
            {[
              [t('cs.totalUsers'), ins.total_users],
              [t('cs.activeSubs'), ins.active_subscriptions],
              [t('cs.signups', { d: ins.days }), ins.signups],
              [t('cs.questions'), ins.questions_asked],
            ].map(([l, v]) => (
              <div key={String(l)} className="rounded-14 border border-line bg-white p-3">
                <p className="text-label-s text-muted">{l}</p>
                <p className="font-display text-h4 text-ink">{v}</p>
              </div>
            ))}
          </div>
        )}
        {ins?.payments && (
          <Card>
            <p className="font-mono text-mono-s uppercase text-muted">{t('cs.payments')}</p>
            <p className="mt-1 text-body-m">
              {ins.payments.orders} · ₹{(ins.payments.amount_paise / 100).toLocaleString('en-IN')}
              {ins.payments.includes_test_payments && <span className="ml-2 text-body-xs text-muted">({t('cs.testPayments')})</span>}
            </p>
            <ul className="mt-1 text-body-s text-muted">
              {Object.entries(ins.payments.by_plan).map(([plan, b]) => <li key={plan}>{plan}: {b.orders} · ₹{(b.amount_paise / 100).toLocaleString('en-IN')}</li>)}
            </ul>
          </Card>
        )}
        <div className="grid gap-3 lg:grid-cols-[1fr_1.4fr]">
          <Card className="flex flex-col gap-2">
            <input className={inputCls} placeholder={t('cs.search')} aria-label={t('cs.search')} value={q} onChange={(e) => setQ(e.target.value)} />
            <p className="text-label-s text-muted">{t('cs.students', { n: list?.total ?? 0 })}</p>
            <ul className="flex max-h-[520px] flex-col gap-1 overflow-y-auto">
              {(list?.students || []).map((s) => (
                <li key={s.student_id}>
                  <button type="button" onClick={() => open(s.student_id)} className={cn('flex w-full items-center justify-between gap-2 rounded-12 border px-3 py-2 text-left', sel?.student_id === s.student_id ? 'border-ink' : 'border-line')}>
                    <span className="min-w-0">
                      <span className="block truncate text-label-m text-ink">{s.name}</span>
                      <span className="block truncate text-body-xs text-muted">{s.email}{s.percentile != null ? ` · ${s.percentile}` : ''}</span>
                    </span>
                    <span className={cn('shrink-0 rounded-pill px-2 py-0.5 text-label-s', s.plan_active ? 'bg-volt' : 'bg-paper-2 text-muted')}>
                      {s.plan_active ? t('cs.planActive') : t('cs.noPlan')}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </Card>
          <div className="flex flex-col gap-3">
            {!sel ? (
              <Card><p className="text-body-s text-muted">{t('cs.select')}</p></Card>
            ) : (
              <>
                <Card>
                  <p className="text-h5 text-ink">{sel.name}</p>
                  <p className="text-body-s text-muted">{sel.email}</p>
                </Card>
                <Card className="flex flex-col gap-2">
                  <p className="text-label-strong">{t('cs.addNote')}</p>
                  <textarea className="min-h-[80px] rounded-12 border border-line p-3 text-body-s outline-none focus:border-ink" maxLength={2000} value={note} onChange={(e) => setNote(e.target.value)} />
                  <label className="flex items-center gap-2 text-body-s">
                    <input type="checkbox" checked={shared} onChange={(e) => setShared(e.target.checked)} />
                    {t('cs.shared')}
                  </label>
                  <Button
                    variant="dark"
                    size="M"
                    disabled={note.trim().length < 2}
                    onClick={async () => {
                      try {
                        await api.staffAddNote(sel.student_id, note.trim(), shared);
                        setNote('');
                        open(sel.student_id);
                      } catch (e) {
                        setErr(errText(e));
                      }
                    }}
                  >
                    {t('cs.saveNote')}
                  </Button>
                </Card>
                <StudentSummaryView s={sel} />
                {sel.recent_chat && sel.recent_chat.length > 0 && (
                  <Card>
                    <p className="font-mono text-mono-s uppercase text-muted">{t('cs.recentChat')}</p>
                    <ul className="mt-2 flex flex-col gap-1 text-body-s">
                      {sel.recent_chat.filter((m) => m.role === 'user').slice(0, 10).map((m, i) => <li key={i}>• {m.content}</li>)}
                    </ul>
                  </Card>
                )}
              </>
            )}
          </div>
        </div>
        {ins && ins.popular_questions.length > 0 && (
          <Card>
            <p className="font-mono text-mono-s uppercase text-muted">{t('cs.popular')}</p>
            <ol className="mt-2 flex flex-col gap-1 text-body-s">
              {ins.popular_questions.map((p) => (
                <li key={p.question} className="flex justify-between gap-3"><span className="min-w-0">{p.question}</span><span className="shrink-0 font-mono">{p.count}</span></li>
              ))}
            </ol>
          </Card>
        )}
      </Page>
    </>
  );
}
