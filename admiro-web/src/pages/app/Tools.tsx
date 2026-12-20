import { motion } from 'framer-motion';
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Page, TopBar } from '@/components/app/Shell';
import { Button } from '@/components/ui/Button';
import { Icon, type IconName } from '@/components/ui/Icon';
import { ProgressBar } from '@/components/ui/atoms';
import {
  api,
  ApiError,
  session,
  type AptitudeQuestions,
  type AptitudeResult,
  type Branch,
  type DocCheck,
  type PracticeAttempt,
  type PracticeMeta,
  type PracticeResult,
  type PracticeTest,
} from '@/lib/api';
import { cn } from '@/lib/cn';
import { FamilyInviteCard, ReferralCard, WhatsAppCard } from '@/components/app/AdmissionWidgets';
import { useAppConfig } from '@/lib/appConfig';
import { useLanguage, type StringKey } from '@/lib/i18n';

const errText = (e: unknown) => (e instanceof ApiError || e instanceof Error ? e.message : 'Something went wrong.');

function ErrorNote({ msg }: { msg: string | null }) {
  if (!msg) return null;
  return (
    <p role="alert" className="rounded-12 border border-coral bg-coral-light px-3 py-2 text-body-s text-ink">
      {msg}
    </p>
  );
}

function Card({ children, className }: { children: ReactNode; className?: string }) {
  return <section className={cn('rounded-20 border border-line bg-white p-5', className)}>{children}</section>;
}

/* ================================================================ Hub */

/** Downloads the student's college report PDF in the current language. */
export function ReportButton({ variant = 'dark' as 'dark' | 'outline' | 'primary', label }: { variant?: 'dark' | 'outline' | 'primary'; label?: string }) {
  const { t, lang } = useLanguage();
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  return (
    <div className="flex flex-col gap-2">
      <Button
        variant={variant}
        size="M"
        loading={busy}
        disabled={busy}
        onClick={async () => {
          setBusy(true);
          setErr(null);
          try {
            await api.downloadReport(lang);
          } catch (e) {
            setErr(errText(e));
          } finally {
            setBusy(false);
          }
        }}
      >
        {busy ? t('tools.downloading') : label || t('chat.downloadReport')}
      </Button>
      <ErrorNote msg={err} />
    </div>
  );
}

const ADMISSION_CARDS: { to: string; icon: IconName; title: StringKey; sub: StringKey; feature?: string }[] = [
  { to: '/app/tools/option-form', icon: 'layers', title: 'tools.optionForm', sub: 'tools.optionFormSub', feature: 'option_form' },
  { to: '/app/tools/simulator', icon: 'route', title: 'tools.simulator', sub: 'tools.simulatorSub', feature: 'simulator' },
  { to: '/app/tools/allotment', icon: 'check', title: 'tools.allotment', sub: 'tools.allotmentSub', feature: 'allotment_advisor' },
  { to: '/app/tools/costs', icon: 'rupee', title: 'tools.costs', sub: 'tools.costsSub', feature: 'cost_calculator' },
  { to: '/app/notifications', icon: 'bell', title: 'tools.notifications', sub: 'tools.notificationsSub' },
];

const TOOL_CARDS: { to: string; icon: IconName; title: StringKey; sub: StringKey }[] = [
  { to: '/app/tools/aptitude', icon: 'target', title: 'tools.aptitude', sub: 'tools.aptitudeSub' },
  { to: '/app/tools/branches', icon: 'compare', title: 'tools.branches', sub: 'tools.branchesSub' },
  { to: '/app/tools/practice', icon: 'list', title: 'tools.practice', sub: 'tools.practiceSub' },
  { to: '/app/journey/documents#check', icon: 'file-check', title: 'tools.docCheck', sub: 'tools.docCheckSub' },
];

function ToolLinks({ cards }: { cards: { to: string; icon: IconName; title: StringKey; sub: StringKey; feature?: string }[] }) {
  const { t } = useLanguage();
  const { feature } = useAppConfig();
  return (
    <div className="grid gap-3 md:grid-cols-2">
      {cards.filter((c) => !c.feature || feature(c.feature)).map((c, i) => (
        <motion.div key={c.to} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.04 }}>
          <Link to={c.to} className="flex items-center gap-3 rounded-18 border border-line bg-white p-4 transition-colors hover:border-ink">
            <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-12 bg-volt text-ink">
              <Icon name={c.icon} />
            </span>
            <span className="flex-1">
              <span className="block text-label-strong text-ink">{t(c.title)}</span>
              <span className="block text-body-xs text-muted">{t(c.sub)}</span>
            </span>
            <Icon name="chevron-right" className="text-muted" />
          </Link>
        </motion.div>
      ))}
    </div>
  );
}

export function Tools() {
  const { t } = useLanguage();
  const staff = ['counselor', 'admin'].includes(String(session.user?.role || ''));
  return (
    <>
      <TopBar title={t('tools.title')} />
      <Page>
        <h2 className="text-h5 text-ink">{t('tools.admission')}</h2>
        <ToolLinks cards={staff ? [...ADMISSION_CARDS, { to: '/app/counsellor', icon: 'users', title: 'tools.counsellor', sub: 'tools.counsellorSub' }] : ADMISSION_CARDS} />
        <h2 className="text-h5 text-ink">{t('tools.title')}</h2>
        <p className="text-body-s text-muted">{t('tools.sub')}</p>
        <ToolLinks cards={TOOL_CARDS} />
        <Card className="flex flex-col gap-3">
          <div className="flex items-center gap-3">
            <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-12 bg-iris-light text-iris">
              <Icon name="file-check" />
            </span>
            <span>
              <span className="block text-label-strong text-ink">{t('tools.report')}</span>
              <span className="block text-body-xs text-muted">{t('tools.reportSub')}</span>
            </span>
          </div>
          <ReportButton />
        </Card>
        <h2 className="text-h5 text-ink">{t('tools.share')}</h2>
        <div className="grid gap-3 md:grid-cols-2">
          <FamilyInviteCard />
          <ReferralCard />
          <WhatsAppCard />
        </div>
      </Page>
    </>
  );
}

/* ================================================================ Aptitude */

function AptitudeResultView({ result, onRetake }: { result: AptitudeResult; onRetake: () => void }) {
  const { t } = useLanguage();
  const nav = useNavigate();
  return (
    <div className="flex flex-col gap-4">
      <Card>
        <p className="font-mono text-mono-s uppercase text-muted">{t('apt.resultTitle')}</p>
        <ol className="mt-3 flex flex-col gap-3">
          {result.branches.slice(0, 5).map((b, i) => (
            <li key={b.branch_id} className="flex flex-col gap-1.5 rounded-14 border border-line p-3">
              <div className="flex items-center justify-between gap-2">
                <span className="text-label-strong text-ink">
                  {i + 1}. {b.name}
                </span>
                <span className={cn('shrink-0 whitespace-nowrap rounded-pill px-2.5 py-0.5 text-label-s', i === 0 ? 'bg-volt text-ink' : 'bg-paper-2 text-ink')}>
                  {t('apt.fit', { n: b.fit })}
                </span>
              </div>
              <ProgressBar value={b.fit / 100} />
              {b.reasons.length > 0 && <p className="text-body-xs text-muted">{b.reasons.join(' · ')}</p>}
              {i < 3 && (
                <button
                  type="button"
                  className="self-start text-label-s text-iris underline"
                  onClick={() => nav('/app/chat', { state: { prompt: t('apt.askChat', { branch: b.name }) } })}
                >
                  {t('apt.askChat', { branch: b.name })}
                </button>
              )}
            </li>
          ))}
        </ol>
      </Card>
      <div className="grid gap-3 md:grid-cols-2">
        {([['apt.abilities', result.ability], ['apt.interests', result.interest]] as const).map(([title, rows]) => (
          <Card key={title}>
            <p className="font-mono text-mono-s uppercase text-muted">{t(title)}</p>
            <ul className="mt-3 flex flex-col gap-2.5">
              {rows.map((r) => (
                <li key={r.id} className="flex flex-col gap-1">
                  <span className="flex justify-between text-body-s">
                    <span>{r.label}</span>
                    <span className="font-mono">{r.percent}%</span>
                  </span>
                  <ProgressBar value={r.percent / 100} />
                </li>
              ))}
            </ul>
          </Card>
        ))}
      </div>
      {result.disclaimer && <p className="text-body-xs text-muted">{result.disclaimer}</p>}
      <div className="flex flex-wrap gap-2">
        <Button variant="outline" size="M" onClick={onRetake}>
          {t('apt.retake')}
        </Button>
        <Button variant="dark" size="M" to="/app/tools/branches">
          {t('tools.branches')}
        </Button>
      </div>
    </div>
  );
}

export function Aptitude() {
  const { t, lang } = useLanguage();
  const [bank, setBank] = useState<AptitudeQuestions | null>(null);
  const [latest, setLatest] = useState<AptitudeResult | null>(null);
  const [mode, setMode] = useState<'intro' | 'test' | 'result'>('intro');
  const [idx, setIdx] = useState(0);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    setErr(null);
    Promise.all([api.aptitudeQuestions(lang), api.latestAptitude(lang)])
      .then(([q, l]) => {
        if (!live) return;
        setBank(q);
        setLatest(l.result);
      })
      .catch((e) => live && setErr(errText(e)));
    return () => {
      live = false;
    };
  }, [lang]);

  const questions = bank?.questions ?? [];
  const q = questions[idx];
  const unanswered = questions.filter((x) => answers[x.id] === undefined).length;

  const submit = async () => {
    setBusy(true);
    setErr(null);
    try {
      const r = await api.submitAptitude(answers, lang);
      setLatest(r.result);
      setMode('result');
      window.scrollTo(0, 0);
    } catch (e) {
      setErr(errText(e));
    } finally {
      setBusy(false);
    }
  };

  const choose = (value: number) => {
    if (!q) return;
    setAnswers((a) => ({ ...a, [q.id]: value }));
    if (idx < questions.length - 1) setTimeout(() => setIdx((i) => Math.min(i + 1, questions.length - 1)), 160);
  };

  return (
    <>
      <TopBar title={t('apt.title')} />
      <Page className="max-w-[760px]">
        <ErrorNote msg={err} />
        {mode === 'intro' && (
          <>
            <Card className="flex flex-col gap-3">
              <p className="text-body-m text-ink">{t('apt.intro')}</p>
              <p className="text-body-xs text-muted">{t('tools.aptitudeSub')}</p>
              <Button
                variant="primary"
                size="M"
                disabled={!bank}
                onClick={() => {
                  setAnswers({});
                  setIdx(0);
                  setMode('test');
                }}
              >
                {t('apt.start')}
              </Button>
            </Card>
            {latest && (
              <>
                <p className="font-mono text-mono-s uppercase text-muted">{t('apt.lastResult')}</p>
                <AptitudeResultView result={latest} onRetake={() => { setAnswers({}); setIdx(0); setMode('test'); }} />
              </>
            )}
          </>
        )}

        {mode === 'test' && q && (
          <Card className="flex flex-col gap-4">
            <div className="flex items-center justify-between text-body-xs text-muted">
              <span>{t('apt.question', { n: idx + 1, total: questions.length })}</span>
              <span>{unanswered > 0 ? t('apt.unanswered', { n: unanswered }) : ''}</span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-pill bg-paper-2">
              <div className="h-full rounded-pill bg-volt transition-all" style={{ width: `${((idx + 1) / questions.length) * 100}%` }} />
            </div>
            {q.kind === 'ability' && bank && <p className="font-mono text-mono-s uppercase text-iris">{bank.dimensions[q.dimension || ''] || ''}</p>}
            <p className="whitespace-pre-line text-h5 text-ink">{q.text}</p>
            <div className="flex flex-col gap-2" role="radiogroup">
              {(q.kind === 'ability' ? (q.options || []).map((o, i) => ({ value: i, label: o })) : bank?.likert || []).map((o) => {
                const on = answers[q.id] === o.value;
                return (
                  <button
                    key={o.value}
                    type="button"
                    role="radio"
                    aria-checked={on}
                    onClick={() => choose(o.value)}
                    className={cn(
                      'tap rounded-14 border px-4 py-3 text-left text-body-m transition-colors',
                      on ? 'border-ink bg-ink text-paper' : 'border-line bg-white text-ink hover:border-ink',
                    )}
                  >
                    {o.label}
                  </button>
                );
              })}
            </div>
            <div className="flex items-center justify-between gap-2">
              <Button variant="outline" size="M" disabled={idx === 0} onClick={() => setIdx((i) => Math.max(0, i - 1))}>
                {t('pr.prev')}
              </Button>
              {idx < questions.length - 1 ? (
                <Button variant="dark" size="M" onClick={() => setIdx((i) => i + 1)}>
                  {t('common.next')}
                </Button>
              ) : (
                <Button variant="primary" size="M" loading={busy} disabled={busy} onClick={submit}>
                  {busy ? t('apt.submitting') : t('apt.finish')}
                </Button>
              )}
            </div>
          </Card>
        )}

        {mode === 'result' && latest && (
          <AptitudeResultView result={latest} onRetake={() => { setAnswers({}); setIdx(0); setMode('test'); }} />
        )}
      </Page>
    </>
  );
}

/* ================================================================ Branches */

function Dots({ n, label }: { n: number; label: string }) {
  return (
    <span className="flex items-center gap-0.5" aria-label={`${label}: ${n}/5`}>
      {[1, 2, 3, 4, 5].map((i) => (
        <span key={i} className={cn('h-2 w-2 rounded-full', i <= n ? 'bg-ink' : 'bg-paper-2')} />
      ))}
    </span>
  );
}

export function Branches() {
  const { t, lang } = useLanguage();
  const [all, setAll] = useState<Branch[]>([]);
  const [note, setNote] = useState('');
  const [picked, setPicked] = useState<string[]>(['computer', 'entc', 'mechanical']);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    api
      .branches(lang)
      .then((r) => {
        setAll(r.branches);
        setNote(r.note || '');
      })
      .catch((e) => setErr(errText(e)));
  }, [lang]);

  const toggle = (id: string) =>
    setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : p.length >= 3 ? [...p.slice(1), id] : [...p, id]));
  const chosen = picked.map((id) => all.find((b) => b.id === id)).filter(Boolean) as Branch[];

  const ratingRows: { key: StringKey; get: (b: Branch) => number }[] = [
    { key: 'br.difficulty', get: (b) => b.difficulty },
    { key: 'br.maths', get: (b) => b.maths_intensity },
    { key: 'br.coding', get: (b) => b.coding_intensity },
    { key: 'br.lab', get: (b) => b.lab_field_work },
    { key: 'br.demand', get: (b) => b.future_demand ?? 0 },
  ];
  const listRows: { key: StringKey; get: (b: Branch) => string[] | undefined }[] = [
    { key: 'br.subjects', get: (b) => b.core_subjects },
    { key: 'br.jobs', get: (b) => b.job_roles },
    { key: 'br.skills', get: (b) => b.skills },
    { key: 'br.higher', get: (b) => b.higher_study },
    { key: 'br.govt', get: (b) => b.government_jobs },
  ];

  return (
    <>
      <TopBar title={t('br.title')} />
      <Page>
        <ErrorNote msg={err} />
        <p className="text-body-s text-muted">{t('br.pick')}</p>
        <div className="flex flex-wrap gap-2">
          {all.map((b) => (
            <button
              key={b.id}
              type="button"
              aria-pressed={picked.includes(b.id)}
              onClick={() => toggle(b.id)}
              className={cn(
                'tap rounded-pill border px-3 py-1.5 text-label-s',
                picked.includes(b.id) ? 'border-ink bg-ink text-paper' : 'border-line bg-white text-ink hover:border-ink',
              )}
            >
              {b.name}
            </button>
          ))}
        </div>
        {chosen.length > 0 && (
          <div className={cn('grid gap-3', chosen.length === 1 ? 'md:grid-cols-1' : chosen.length === 2 ? 'md:grid-cols-2' : 'md:grid-cols-3')}>
            {chosen.map((b) => (
              <Card key={b.id} className="flex flex-col gap-3">
                <div>
                  <h2 className="text-h5 text-ink">{b.name}</h2>
                  <p className="mt-1 text-body-s text-muted">{b.summary}</p>
                </div>
                <div className="rounded-14 bg-paper p-3">
                  <p className="font-mono text-mono-s uppercase text-muted">{t('br.salary')}</p>
                  <p className="mt-1 text-label-strong text-ink">
                    {t('br.salaryRange', { min: b.salary_lpa.min, max: b.salary_lpa.max, typical: b.salary_lpa.typical })}
                  </p>
                </div>
                <ul className="flex flex-col gap-1.5">
                  {ratingRows.map((r) => (
                    <li key={r.key} className="flex items-center justify-between text-body-s">
                      <span>{t(r.key)}</span>
                      <Dots n={r.get(b)} label={t(r.key)} />
                    </li>
                  ))}
                </ul>
                {b.demand_note && <p className="text-body-xs text-muted">{b.demand_note}</p>}
                {listRows.map((r) => {
                  const items = r.get(b);
                  if (!items?.length) return null;
                  return (
                    <div key={r.key}>
                      <p className="font-mono text-mono-s uppercase text-muted">{t(r.key)}</p>
                      <ul className="mt-1 list-disc pl-5 text-body-s text-ink">
                        {items.map((x) => (
                          <li key={x}>{x}</li>
                        ))}
                      </ul>
                    </div>
                  );
                })}
              </Card>
            ))}
          </div>
        )}
        {note && <p className="text-body-xs text-muted">{note}</p>}
      </Page>
    </>
  );
}

/* ================================================================ Practice */

const fmtClock = (s: number) => `${Math.floor(Math.max(0, s) / 60)}:${String(Math.max(0, s) % 60).padStart(2, '0')}`;

function PracticeRunner({ test, onDone }: { test: PracticeTest; onDone: (r: PracticeResult, timedOut: boolean) => void }) {
  const { t, lang } = useLanguage();
  const [idx, setIdx] = useState(0);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [left, setLeft] = useState(test.minutes * 60);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const started = useRef(Date.now());
  const sent = useRef(false);
  const answersRef = useRef(answers);
  answersRef.current = answers;

  const submit = useCallback(
    async (timedOut: boolean) => {
      if (sent.current) return;
      sent.current = true;
      setBusy(true);
      setErr(null);
      try {
        const secs = Math.round((Date.now() - started.current) / 1000);
        const r = await api.submitPractice(test.test_id, answersRef.current, secs, lang);
        onDone(r.result, timedOut);
      } catch (e) {
        sent.current = false;
        setErr(errText(e));
      } finally {
        setBusy(false);
      }
    },
    [lang, onDone, test.test_id],
  );

  useEffect(() => {
    const id = setInterval(() => {
      const remaining = test.minutes * 60 - Math.round((Date.now() - started.current) / 1000);
      setLeft(remaining);
      if (remaining <= 0) {
        clearInterval(id);
        void submit(true);
      }
    }, 1000);
    return () => clearInterval(id);
  }, [submit, test.minutes]);

  const q = test.questions[idx];
  const unanswered = test.questions.filter((x) => answers[x.id] === undefined).length;

  return (
    <div className="flex flex-col gap-3">
      <div className="sticky top-0 z-10 flex items-center justify-between rounded-14 border border-line bg-white/95 px-4 py-2 backdrop-blur lg:top-16">
        <span className="text-body-s text-muted">{t('apt.question', { n: idx + 1, total: test.questions.length })}</span>
        <span className={cn('font-mono text-label-strong', left < 60 ? 'text-coral' : 'text-ink')} aria-live="off">
          <Icon name="clock" size={14} className="mr-1 inline" />
          {t('pr.timeLeft')} {fmtClock(left)}
        </span>
      </div>
      <ErrorNote msg={err} />
      <Card className="flex flex-col gap-3">
        <p className="font-mono text-mono-s uppercase text-iris">
          {q.topic_label || q.topic} · {t('pr.marks', { n: q.marks })}
        </p>
        <p className="whitespace-pre-line text-body-l text-ink">{q.text}</p>
        <div className="flex flex-col gap-2" role="radiogroup">
          {q.options.map((o, i) => {
            const on = answers[q.id] === i;
            return (
              <button
                key={i}
                type="button"
                role="radio"
                aria-checked={on}
                onClick={() => setAnswers((a) => ({ ...a, [q.id]: i }))}
                className={cn(
                  'tap flex items-start gap-3 rounded-14 border px-4 py-3 text-left text-body-m transition-colors',
                  on ? 'border-ink bg-ink text-paper' : 'border-line bg-white text-ink hover:border-ink',
                )}
              >
                <span className="font-mono">{String.fromCharCode(65 + i)}.</span>
                <span>{o}</span>
              </button>
            );
          })}
        </div>
        <div className="flex items-center justify-between gap-2">
          <Button variant="outline" size="M" disabled={idx === 0} onClick={() => setIdx((i) => i - 1)}>
            {t('pr.prev')}
          </Button>
          {idx < test.questions.length - 1 ? (
            <Button variant="dark" size="M" onClick={() => setIdx((i) => i + 1)}>
              {t('common.next')}
            </Button>
          ) : null}
        </div>
      </Card>
      <div className="flex flex-wrap gap-1.5" aria-label="Question palette">
        {test.questions.map((x, i) => (
          <button
            key={x.id}
            type="button"
            onClick={() => setIdx(i)}
            aria-label={`${i + 1}`}
            className={cn(
              'h-8 w-8 rounded-sm border text-label-s',
              i === idx ? 'border-ink' : 'border-line',
              answers[x.id] !== undefined ? 'bg-volt text-ink' : 'bg-white text-muted',
            )}
          >
            {i + 1}
          </button>
        ))}
      </div>
      <Button
        variant="primary"
        size="M"
        loading={busy}
        disabled={busy}
        onClick={() => {
          if (unanswered > 0 && !window.confirm(t('pr.confirmSubmit', { n: unanswered }))) return;
          void submit(false);
        }}
      >
        {t('pr.submit')}
      </Button>
    </div>
  );
}

function PracticeResultView({ result, timedOut, onAgain }: { result: PracticeResult; timedOut: boolean; onAgain: () => void }) {
  const { t } = useLanguage();
  const [showReview, setShowReview] = useState(false);
  return (
    <div className="flex flex-col gap-3">
      {timedOut && <p className="rounded-12 bg-sky-light px-3 py-2 text-body-s">{t('pr.timeUp')}</p>}
      <Card>
        <p className="font-mono text-mono-s uppercase text-muted">{t('pr.score')}</p>
        <p className="font-display text-m-h1">
          {result.score} / {result.max_score} <span className="text-h5 text-muted">({result.percent}%)</span>
        </p>
        <div className="mt-2 flex flex-wrap gap-2 text-label-s">
          <span className="rounded-pill bg-mint-light px-2.5 py-1">{t('pr.correct')}: {result.correct}</span>
          <span className="rounded-pill bg-coral-light px-2.5 py-1">{t('pr.wrong')}: {result.wrong}</span>
          <span className="rounded-pill bg-paper-2 px-2.5 py-1">{t('pr.skipped')}: {result.skipped}</span>
        </div>
      </Card>
      <div className="grid gap-3 md:grid-cols-2">
        <Card>
          <p className="font-mono text-mono-s uppercase text-muted">{t('pr.bySubject')}</p>
          <ul className="mt-2 flex flex-col gap-2">
            {result.subjects.map((s) => (
              <li key={s.id} className="flex flex-col gap-1">
                <span className="flex justify-between text-body-s">
                  <span>{s.label}</span>
                  <span className="font-mono">
                    {s.score}/{s.max_score}
                  </span>
                </span>
                <ProgressBar value={s.max_score ? s.score / s.max_score : 0} />
              </li>
            ))}
          </ul>
        </Card>
        <Card>
          <p className="font-mono text-mono-s uppercase text-muted">{t('pr.weakTopics')}</p>
          {result.weak_topics.length ? (
            <ul className="mt-2 flex flex-col gap-1.5 text-body-s">
              {result.weak_topics.map((w) => (
                <li key={w.topic} className="flex justify-between">
                  <span>{w.label}</span>
                  <span className="font-mono text-coral">
                    {w.correct}/{w.total}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-2 text-body-s text-muted">—</p>
          )}
        </Card>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button variant="outline" size="M" onClick={() => setShowReview((v) => !v)}>
          {t('pr.review')}
        </Button>
        <Button variant="dark" size="M" onClick={onAgain}>
          {t('pr.again')}
        </Button>
      </div>
      {showReview && (
        <ol className="flex flex-col gap-3">
          {result.review.map((r, i) => (
            <li key={r.id} className={cn('rounded-18 border bg-white p-4', r.is_correct ? 'border-mint' : 'border-coral')}>
              <p className="text-body-xs text-muted">
                {i + 1}. {r.topic_label}
              </p>
              <p className="mt-1 whitespace-pre-line text-body-m text-ink">{r.text}</p>
              <ul className="mt-2 flex flex-col gap-1 text-body-s">
                {r.options.map((o, j) => (
                  <li
                    key={j}
                    className={cn(
                      'rounded-sm px-2 py-1',
                      j === r.correct_answer && 'bg-mint-light font-semibold',
                      j === r.your_answer && j !== r.correct_answer && 'bg-coral-light line-through',
                    )}
                  >
                    {String.fromCharCode(65 + j)}. {o}
                  </li>
                ))}
              </ul>
              <p className="mt-2 text-body-xs text-muted">
                {t('pr.yourAnswer')}: {r.your_answer == null ? t('pr.notAnswered') : String.fromCharCode(65 + r.your_answer)}
              </p>
              {r.explanation && (
                <p className="mt-1 text-body-s text-ink">
                  <span className="font-semibold">{t('pr.explanation')}: </span>
                  {r.explanation}
                </p>
              )}
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

export function Practice() {
  const { t, lang } = useLanguage();
  const [meta, setMeta] = useState<PracticeMeta | null>(null);
  const [history, setHistory] = useState<PracticeAttempt[]>([]);
  const [weakFirst, setWeakFirst] = useState(false);
  const [test, setTest] = useState<PracticeTest | null>(null);
  const [result, setResult] = useState<{ r: PracticeResult; timedOut: boolean } | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(() => {
    Promise.all([api.practiceMeta(lang), api.practiceHistory()])
      .then(([m, h]) => {
        setMeta(m);
        setHistory(h.attempts);
      })
      .catch((e) => setErr(errText(e)));
  }, [lang]);
  useEffect(load, [load]);

  const subjectLabel = useMemo(() => Object.fromEntries((meta?.subjects || []).map((s) => [s.id, s.label])), [meta]);
  const presetTitle = (id: string, subject: string) =>
    id === 'quick' ? t('pr.quick') : id === 'full' ? t('pr.full') : t('pr.subjectTest', { subject: subjectLabel[subject] || subject });

  const start = async (presetId: string, subject: string, count: number) => {
    setBusy(presetId);
    setErr(null);
    try {
      const r = await api.startPractice(subject, count, weakFirst);
      setResult(null);
      setTest(r);
      window.scrollTo(0, 0);
    } catch (e) {
      setErr(errText(e));
    } finally {
      setBusy(null);
    }
  };

  const onDone = useCallback(
    (r: PracticeResult, timedOut: boolean) => {
      setTest(null);
      setResult({ r, timedOut });
      window.scrollTo(0, 0);
      load();
    },
    [load],
  );

  return (
    <>
      <TopBar title={t('pr.title')} />
      <Page className="max-w-[860px]">
        <ErrorNote msg={err} />
        {test ? (
          <PracticeRunner test={test} onDone={onDone} />
        ) : result ? (
          <PracticeResultView result={result.r} timedOut={result.timedOut} onAgain={() => setResult(null)} />
        ) : (
          <>
            <p className="text-body-s text-muted">{t('pr.sub')}</p>
            {lang !== 'en' && <p className="text-body-xs text-iris">{t('pr.questionLang')}</p>}
            <label className="flex items-center gap-2 text-body-s">
              <input type="checkbox" className="h-4 w-4" checked={weakFirst} onChange={(e) => setWeakFirst(e.target.checked)} />
              {t('pr.weakFirst')}
            </label>
            <div className="grid gap-3 md:grid-cols-2">
              {(meta?.presets || []).map((p) => (
                <button
                  key={p.id}
                  type="button"
                  disabled={!!busy}
                  onClick={() => start(p.id, p.subject, p.count)}
                  className="flex items-center gap-3 rounded-18 border border-line bg-white p-4 text-left transition-colors hover:border-ink disabled:opacity-60"
                >
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-12 bg-paper">
                    <Icon name={busy === p.id ? 'clock' : 'list'} />
                  </span>
                  <span className="flex-1">
                    <span className="block text-label-strong text-ink">{presetTitle(p.id, p.subject)}</span>
                    <span className="block text-body-xs text-muted">{t('pr.meta', { count: p.count, minutes: p.minutes })}</span>
                  </span>
                  <Icon name="chevron-right" className="text-muted" />
                </button>
              ))}
            </div>
            <Card>
              <p className="font-mono text-mono-s uppercase text-muted">{t('pr.history')}</p>
              {history.length ? (
                <ul className="mt-2 flex flex-col divide-y divide-line">
                  {history.map((a) => (
                    <li key={a.id} className="flex items-center justify-between py-2 text-body-s">
                      <span>{new Date(a.taken_at).toLocaleString(lang === 'en' ? 'en-IN' : `${lang}-IN`, { dateStyle: 'medium', timeStyle: 'short' })}</span>
                      <span className="font-mono">
                        {a.score}/{a.max_score} · {a.percent}%
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-2 text-body-s text-muted">{t('pr.noHistory')}</p>
              )}
            </Card>
          </>
        )}
      </Page>
    </>
  );
}

/* ================================================================ Document checker */

const STATUS_STYLE: Record<DocCheck['overall'], { bg: string; icon: IconName; key: StringKey }> = {
  ok: { bg: 'bg-mint-light', icon: 'check', key: 'dc.ok' },
  warn: { bg: 'bg-sky-light', icon: 'info', key: 'dc.warn' },
  fail: { bg: 'bg-coral-light', icon: 'x', key: 'dc.fail' },
};

export function DocumentChecker() {
  const { t, lang } = useLanguage();
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [check, setCheck] = useState<DocCheck | null>(null);
  const [fileName, setFileName] = useState('');
  const input = useRef<HTMLInputElement>(null);
  const box = useRef<HTMLElement>(null);
  useEffect(() => {
    if (window.location.hash === '#check') setTimeout(() => box.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 300);
  }, []);

  const onFile = async (f: File | undefined) => {
    if (!f) return;
    if (!/\.(pdf|jpe?g|png|webp)$/i.test(f.name)) {
      setErr(t('chat.pdfOrPhoto'));
      return;
    }
    setBusy(true);
    setErr(null);
    setCheck(null);
    setFileName(f.name);
    try {
      const r = await api.checkDocument(f, lang);
      setCheck(r.check);
    } catch (e) {
      setErr(errText(e));
    } finally {
      setBusy(false);
      if (input.current) input.current.value = '';
    }
  };

  const s = check ? STATUS_STYLE[check.overall] : null;
  return (
    <section ref={box} id="check" className="flex flex-col gap-3 rounded-20 border border-line bg-white p-5">
      <div>
        <h2 className="text-h5 text-ink">{t('dc.title')}</h2>
        <p className="mt-1 text-body-s text-muted">{t('dc.sub')}</p>
      </div>
      <input ref={input} type="file" accept="application/pdf,image/jpeg,image/png,image/webp" className="hidden" onChange={(e) => onFile(e.target.files?.[0])} />
      <Button variant="dark" size="M" loading={busy} disabled={busy} onClick={() => input.current?.click()}>
        {busy ? t('dc.checking') : t('dc.upload')}
      </Button>
      <ErrorNote msg={err} />
      {check && s && (
        <div className="flex flex-col gap-2">
          <div className={cn('flex items-center gap-2 rounded-14 px-3 py-2', s.bg)}>
            <Icon name={s.icon} />
            <span className="text-label-strong">{t(s.key)}</span>
            <span className="text-body-s text-muted">· {check.doc_type_label}</span>
            <span className="ml-auto truncate text-body-xs text-muted">{fileName}</span>
          </div>
          <ul className="flex flex-col gap-1.5">
            {check.checks.map((c) => (
              <li key={c.id} className="flex items-start gap-2 text-body-s">
                <span className={cn('mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full', STATUS_STYLE[c.status].bg)}>
                  <Icon name={STATUS_STYLE[c.status].icon} size={12} />
                </span>
                <span>{c.message}</span>
              </li>
            ))}
          </ul>
          {check.disclaimer && <p className="text-body-xs text-muted">{check.disclaimer}</p>}
        </div>
      )}
    </section>
  );
}
