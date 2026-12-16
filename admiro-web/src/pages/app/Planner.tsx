import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Page, TopBar } from '@/components/app/Shell';
import { Card, ErrorNote, errText } from '@/components/app/AdmissionWidgets';
import { Button } from '@/components/ui/Button';
import { ApiError, api, type CostInput, type CostResult, type IncomeBand, type SimResult, type SimRound } from '@/lib/api';
import { cn } from '@/lib/cn';
import { useLanguage } from '@/lib/i18n';

const inputCls = 'h-11 w-full rounded-12 border border-line bg-white px-3 text-body-s outline-none focus:border-ink';
const LINE_STYLE: Record<SimResult['lines'][number]['kind'], string> = {
  round: 'border-line bg-white',
  final: 'border-iris/40 bg-iris-light',
  warn: 'border-volt bg-[#FFF6D9]',
  info: 'border-line bg-paper',
};
export const rupees = (n?: number | null) => (n == null ? '—' : `₹${Math.round(n).toLocaleString('en-IN')}`);

function Toggle({ on, onChange, label, testId }: { on: boolean; onChange: (v: boolean) => void; label: string; testId?: string }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      data-testid={testId}
      onClick={() => onChange(!on)}
      className={cn('flex items-center gap-2 rounded-12 border px-3 py-2 text-label-m', on ? 'border-ink bg-ink text-paper' : 'border-line bg-white text-ink')}
    >
      <span aria-hidden="true" className={cn('h-3 w-3 rounded-full', on ? 'bg-volt' : 'bg-line')} />
      {label}
    </button>
  );
}

/* ================================================================ CAP round simulator */

function RoundRow({ r, prev }: { r: SimRound; prev: number | null }) {
  const { t } = useLanguage();
  const has = r.preference_no != null;
  return (
    <li className="flex gap-3" data-testid="sim-round">
      <div className="flex flex-col items-center">
        <span className={cn('flex h-9 w-9 shrink-0 items-center justify-center rounded-full font-mono text-label-strong', has ? 'bg-volt text-ink' : 'bg-line text-muted')}>
          {r.round}
        </span>
        <span className="w-px flex-1 bg-line" />
      </div>
      <div className="flex min-w-0 flex-1 flex-col gap-1 pb-4">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-label-s text-muted">{t('sim.round', { r: r.round })}</span>
          {has && !(r.upgraded && prev == null) && (
            <span className={cn('rounded-pill px-2 py-0.5 text-label-s', r.upgraded ? 'bg-iris-light text-iris' : 'bg-paper text-muted')}>
              {r.upgraded ? t('sim.upgraded') : t('sim.kept')}
            </span>
          )}
        </div>
        {has ? (
          <>
            <p className="text-label-strong text-ink">
              #{r.preference_no} · {r.institute_name || r.institute_code}
            </p>
            <p className="text-body-s text-muted">{r.branch}</p>
            {r.closing_percentile != null && r.margin != null && (
              <p className="font-mono text-mono-s text-muted" title={r.evidence_id ? t('sim.evidence', { id: r.evidence_id }) : undefined}>
                {t('sim.closing', { c: r.closing_percentile.toFixed(2), m: r.margin.toFixed(2) })} · {r.seat_category}
              </p>
            )}
          </>
        ) : (
          <p className="text-body-s text-muted">{t('sim.noSeat')}</p>
        )}
      </div>
    </li>
  );
}

export function SimulatorPage() {
  const { t, lang } = useLanguage();
  const [res, setRes] = useState<SimResult | null>(null);
  const [pct, setPct] = useState('');
  const [year, setYear] = useState('');
  const [female, setFemale] = useState(false);
  const [busy, setBusy] = useState(true);
  const [err, setErr] = useState<string | null>(null);
  const [needForm, setNeedForm] = useState<string | null>(null);

  const run = useCallback(
    async (body: { percentile?: number | null; year?: string | null; female?: boolean }) => {
      setBusy(true);
      setErr(null);
      try {
        const r = await api.simulate(body, lang);
        setRes(r);
        setNeedForm(null);
        setPct(String(r.percentile));
        setYear(r.year);
      } catch (e) {
        if (e instanceof ApiError && e.status === 400 && !res) setNeedForm(e.message);
        else setErr(errText(e));
      } finally {
        setBusy(false);
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [lang],
  );
  useEffect(() => {
    run({});
  }, [run]);

  const rounds = res?.simulation.rounds || [];
  return (
    <>
      <TopBar title={t('sim.title')} />
      <Page>
        <p className="text-body-s text-muted">{t('sim.sub')}</p>
        {needForm ? (
          <Card className="flex flex-col gap-3">
            <p className="text-body-m text-ink" data-testid="sim-need-form">{needForm}</p>
            <Link to="/app/tools/option-form" className="w-fit rounded-pill bg-ink px-4 py-2 text-label-m text-paper">
              {t('sim.openForm')}
            </Link>
          </Card>
        ) : (
          <Card>
            <form
              className="grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end"
              onSubmit={(e) => {
                e.preventDefault();
                const n = Number(pct);
                run({ percentile: pct && Number.isFinite(n) ? n : null, year: year || null, female });
              }}
            >
              <label className="flex flex-col gap-1 text-label-s text-muted">
                {t('sim.percentile')}
                <input className={inputCls} type="number" step="0.0001" min={0} max={100} value={pct} onChange={(e) => setPct(e.target.value)} data-testid="sim-pct" />
              </label>
              <label className="flex flex-col gap-1 text-label-s text-muted">
                {t('sim.year')}
                <select className={inputCls} value={year} onChange={(e) => setYear(e.target.value)} data-testid="sim-year">
                  {(res?.years || []).map((y) => (
                    <option key={y} value={y}>{y}</option>
                  ))}
                </select>
              </label>
              <Button type="submit" variant="dark" size="M" loading={busy}>{t('sim.run')}</Button>
              <div className="sm:col-span-3">
                <Toggle on={female} onChange={setFemale} label={t('sim.female')} testId="sim-female" />
              </div>
            </form>
          </Card>
        )}
        <ErrorNote msg={err} />
        {res && (
          <div className="grid gap-4 lg:grid-cols-[1.1fr_1fr]">
            <Card>
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <p className="font-mono text-mono-s uppercase text-muted">{t('sim.rounds')} · {res.year}</p>
                <p className="text-body-xs text-muted">{t('sim.choices', { n: res.choices_count })}</p>
              </div>
              <ol>
                {rounds.map((r, i) => (
                  <RoundRow key={r.round} r={r} prev={i > 0 ? rounds[i - 1].preference_no : null} />
                ))}
              </ol>
            </Card>
            <Card className="flex flex-col gap-2">
              <p className="font-mono text-mono-s uppercase text-muted">{t('sim.notes')}</p>
              <ul className="flex flex-col gap-2" data-testid="sim-lines">
                {res.lines.filter((l) => l.kind !== 'round').map((l, i) => (
                  <li key={i} className={cn('rounded-12 border px-3 py-2 text-body-s text-ink', LINE_STYLE[l.kind], l.kind === 'final' && 'text-label-strong')}>
                    {l.text}
                  </li>
                ))}
              </ul>
              <p className="text-body-xs text-muted">{res.disclaimer}</p>
            </Card>
          </div>
        )}
      </Page>
    </>
  );
}

/* ================================================================ 4-year cost */

const BANDS: IncomeBand[] = ['upto_2_5', 'upto_8', 'above_8'];

export function CostPage() {
  const { t, lang } = useLanguage();
  const [f, setF] = useState<CostInput>({ income_band: null, female: false, tfws_seat: false, hostel_mess: 0, travel: 0, books_other: 0 });
  const [res, setRes] = useState<CostResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const calc = useCallback(
    async (body: CostInput) => {
      setBusy(true);
      setErr(null);
      try {
        setRes(await api.costs(body, lang));
      } catch (e) {
        setErr(errText(e));
      } finally {
        setBusy(false);
      }
    },
    [lang],
  );
  useEffect(() => {
    calc({});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lang]);

  const num = (k: 'hostel_mess' | 'travel' | 'books_other', label: string) => (
    <label className="flex flex-col gap-1 text-label-s text-muted">
      {label}
      <input
        className={inputCls}
        type="number"
        min={0}
        max={1000000}
        step={1000}
        value={f[k] || ''}
        placeholder="0"
        data-testid={`cost-${k}`}
        onChange={(e) => setF({ ...f, [k]: Math.max(0, Math.min(1000000, Number(e.target.value) || 0)) })}
      />
    </label>
  );

  return (
    <>
      <TopBar title={t('cost.title')} />
      <Page>
        <p className="text-body-s text-muted">{t('cost.sub')}</p>
        <Card>
          <form
            className="flex flex-col gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              calc(f);
            }}
          >
            <p className="text-label-s text-muted">{t('cost.income')}</p>
            <div className="flex flex-wrap gap-2" role="radiogroup" aria-label={t('cost.income')}>
              {BANDS.map((b) => (
                <button
                  key={b}
                  type="button"
                  role="radio"
                  aria-checked={f.income_band === b}
                  data-testid={`cost-band-${b}`}
                  onClick={() => setF({ ...f, income_band: b })}
                  className={cn('rounded-pill border px-3 py-1.5 text-label-m', f.income_band === b ? 'border-ink bg-volt text-ink' : 'border-line bg-white text-ink')}
                >
                  {t(`cost.${b}`)}
                </button>
              ))}
            </div>
            <div className="flex flex-wrap gap-2">
              <Toggle on={!!f.female} onChange={(v) => setF({ ...f, female: v })} label={t('cost.female')} testId="cost-female" />
              <Toggle on={!!f.tfws_seat} onChange={(v) => setF({ ...f, tfws_seat: v })} label={t('cost.tfws')} />
            </div>
            <div className="grid gap-2 sm:grid-cols-3">
              {num('hostel_mess', t('cost.hostel'))}
              {num('travel', t('cost.travel'))}
              {num('books_other', t('cost.books'))}
            </div>
            <Button type="submit" variant="dark" size="M" loading={busy}>{t('cost.calc')}</Button>
          </form>
        </Card>
        <ErrorNote msg={err} />
        {res && (
          <>
            <p className="rounded-12 bg-iris-light px-4 py-3 text-label-strong text-ink" data-testid="cost-headline">{res.headline}</p>
            <div className="grid gap-3 md:grid-cols-2">
              {res.colleges.map((c) => (
                <Card key={c.institute_code} className={cn('flex flex-col gap-2', c.cheapest && 'border-ink')}>
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-label-strong text-ink">{c.institute_name || c.institute_code}</p>
                    {c.cheapest && <span className="shrink-0 rounded-pill bg-volt px-2 py-0.5 text-label-s text-ink">{t('cost.cheapest')}</span>}
                  </div>
                  {c.fee_available ? (
                    <>
                      <dl className="grid grid-cols-2 gap-x-3 gap-y-1 text-body-s" data-testid="cost-row">
                        <dt className="text-muted">{t('cost.full')}</dt>
                        <dd className="text-right font-mono">{rupees(c.fra_fee_per_year)}</dd>
                        {c.scheme && (
                          <>
                            <dt className="text-muted">{t('cost.saving')}</dt>
                            <dd className="text-right font-mono text-iris">−{rupees(c.scheme.saving_per_year)}</dd>
                          </>
                        )}
                        <dt className="text-muted">{t('cost.pay')}</dt>
                        <dd className="text-right font-mono">{rupees(c.fees_you_pay_per_year)}</dd>
                        <dt className="text-muted">{t('cost.living')}</dt>
                        <dd className="text-right font-mono">{rupees(c.living_per_year)}</dd>
                      </dl>
                      <div className="flex items-end justify-between rounded-12 bg-paper px-3 py-2">
                        <span className="text-label-s text-muted">{t('cost.total4')}</span>
                        <span className="font-mono text-h5 text-ink" data-testid="cost-total">{rupees(c.total_4_years)}</span>
                      </div>
                      {c.scheme && c.saving_4_years ? (
                        <p className="text-body-xs text-iris">{c.scheme.name} · {t('cost.saved4', { amt: rupees(c.saving_4_years) })}</p>
                      ) : null}
                      <p className="text-body-xs text-muted">{t('cost.source', { year: c.fee_year || '', src: c.fee_source || '' })}</p>
                    </>
                  ) : (
                    <p className="rounded-12 bg-paper px-3 py-2 text-body-s text-muted">{c.note}</p>
                  )}
                  {c.hostel_docs.length > 0 && (
                    <div>
                      <p className="text-label-s text-muted">{t('cost.hostelDocs')}</p>
                      <ul className="mt-1 flex flex-col gap-0.5">
                        {c.hostel_docs.map((d) => (
                          <li key={d.url}>
                            <a href={d.url} target="_blank" rel="noopener noreferrer" className="text-body-xs text-iris underline">{d.title || d.url}</a>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </Card>
              ))}
            </div>
            <Card className="flex flex-col gap-2">
              <p className="font-mono text-mono-s uppercase text-muted">{t('cost.schemes')}</p>
              {res.schemes.length ? (
                <ul className="flex flex-col gap-2">
                  {res.schemes.map((s) => (
                    <li key={s.id} className="rounded-12 border border-line px-3 py-2">
                      <p className="text-label-strong text-ink">{s.name}</p>
                      <p className="text-body-s text-muted">{s.rule}</p>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-body-s text-muted">{t('cost.noSchemes')}</p>
              )}
              <p className="text-body-xs text-muted">{res.disclaimer}</p>
            </Card>
          </>
        )}
      </Page>
    </>
  );
}
