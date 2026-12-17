import { Link } from 'react-router-dom';
import { Icon } from '@/components/ui/Icon';
import type { ChatTool } from '@/lib/api';
import { cn } from '@/lib/cn';
import { useLanguage } from '@/lib/i18n';

const rupees = (n?: number | null) => (n == null ? '—' : `₹${Math.round(n).toLocaleString('en-IN')}`);

/** The answer card shown in chat when the reply came from a planner tool (same numbers as the Tools pages). */
export function ChatToolCard({ tool }: { tool: ChatTool }) {
  const { t } = useLanguage();
  const needLink =
    tool.needs === 'login'
      ? { to: `/login?next=${encodeURIComponent('/app/chat')}`, label: t('auth.login') }
      : tool.needs === 'subscription'
        ? { to: '/pricing', label: t('common.viewPlans') }
        : tool.needs === 'option_form'
          ? { to: '/app/tools/option-form', label: t('sim.openForm') }
          : null;

  return (
    <div className="mt-3 flex flex-col gap-2.5" data-testid={`tool-card-${tool.type}`}>
      {tool.type === 'simulator' && tool.data && <SimBody data={tool.data} />}
      {tool.type === 'cost' && tool.data && <CostBody data={tool.data} />}
      {tool.type === 'allotment' && tool.data && <AllotBody advice={tool.data.advice} />}
      <div className="flex flex-wrap gap-2">
        {needLink && (
          <Link to={needLink.to} className="inline-flex items-center gap-1.5 rounded-pill bg-ink px-3.5 py-2 text-label-m text-paper" data-testid="tool-need">
            {needLink.label}
            <Icon name="arrow-right" size={14} />
          </Link>
        )}
        {(tool.needs == null || !needLink) && (
          <Link
            to={tool.link}
            className="inline-flex items-center gap-1.5 rounded-pill border border-ink px-3.5 py-2 text-label-m text-ink hover:bg-paper"
            data-testid="tool-open"
          >
            {t('chat.openTool')}
            <Icon name="arrow-right" size={14} />
          </Link>
        )}
      </div>
    </div>
  );
}

function SimBody({ data }: { data: NonNullable<Extract<ChatTool, { type: 'simulator' }>['data']> }) {
  const { t } = useLanguage();
  const rounds = data.simulation.rounds;
  const final = data.simulation.final;
  const warns = data.lines.filter((l) => l.kind === 'warn');
  return (
    <>
      <ol className="overflow-hidden rounded-16 border border-line bg-paper">
        {rounds.map((r, i) => {
          const has = r.preference_no != null;
          const movedUp = has && r.upgraded && i > 0 && rounds[i - 1].preference_no != null;
          return (
            <li key={r.round} className="flex items-start gap-3 border-b border-line/70 bg-white px-3.5 py-2.5 last:border-0" data-testid="tool-round">
              <span className={cn('mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full font-mono text-label-s', has ? 'bg-volt text-ink' : 'bg-line text-muted')}>
                {r.round}
              </span>
              <div className="min-w-0 flex-1">
                {has ? (
                  <>
                    <p className="text-label-strong text-ink">
                      #{r.preference_no} · {r.institute_name || r.institute_code}
                    </p>
                    <p className="text-body-xs text-muted">
                      {r.branch}
                      {r.closing_percentile != null && r.margin != null && ` · ${t('sim.closing', { c: r.closing_percentile.toFixed(2), m: r.margin.toFixed(2) })}`}
                    </p>
                  </>
                ) : (
                  <p className="text-body-s text-muted">{t('sim.noSeat')}</p>
                )}
              </div>
              {movedUp && <span className="shrink-0 rounded-pill bg-iris-light px-2 py-0.5 text-label-s text-iris">{t('sim.upgraded')}</span>}
            </li>
          );
        })}
      </ol>
      {final && (
        <div className="rounded-12 border border-iris/40 bg-iris-light px-3.5 py-2.5">
          <p className="font-mono text-mono-s uppercase text-iris">{t('chat.toolFinal')} · {data.simulation.year}</p>
          <p className="text-label-strong text-ink">
            #{final.preference_no} · {final.institute_name || final.institute_code}
          </p>
          <p className="text-body-xs text-muted">{final.branch}</p>
        </div>
      )}
      {warns.map((w) => (
        <p key={w.text} className="rounded-12 border border-volt bg-[#FFF6D9] px-3.5 py-2 text-body-s text-ink">
          {w.text}
        </p>
      ))}
    </>
  );
}

function CostBody({ data }: { data: NonNullable<Extract<ChatTool, { type: 'cost' }>['data']> }) {
  const { t } = useLanguage();
  return (
    <div className="overflow-hidden rounded-16 border border-line bg-paper">
      {data.colleges.map((c) => (
        <div key={c.institute_code} className="border-b border-line/70 bg-white px-3.5 py-3 last:border-0" data-testid="tool-cost-row">
          <div className="flex items-start justify-between gap-3">
            <p className="min-w-0 text-label-strong text-ink">{c.institute_name || c.institute_code}</p>
            {c.cheapest && <span className="shrink-0 rounded-pill bg-mint-light px-2 py-0.5 text-label-s text-ink">{t('cost.cheapest')}</span>}
          </div>
          {c.fee_available ? (
            <>
              <div className="mt-1.5 flex flex-wrap items-baseline gap-x-4 gap-y-1">
                <span>
                  <span className="text-body-xs text-muted">{t('cost.total4')} </span>
                  <span className="font-display text-h5 text-ink">{rupees(c.total_4_years)}</span>
                </span>
                <span className="text-body-xs text-muted">
                  {t('cost.pay')}: <b className="text-ink">{rupees(c.fees_you_pay_per_year)}</b>
                </span>
              </div>
              {c.scheme && !!c.saving_4_years && (
                <p className="mt-1 text-body-xs font-semibold text-ink">
                  {c.scheme.name} · {t('cost.saved4', { amt: rupees(c.saving_4_years) })}
                </p>
              )}
              {c.fee_year && c.fee_source && <p className="mt-1 font-mono text-mono-s text-muted">{t('cost.source', { year: c.fee_year, src: c.fee_source })}</p>}
            </>
          ) : (
            <p className="mt-1 text-body-xs text-muted">{c.note}</p>
          )}
        </div>
      ))}
    </div>
  );
}

function AllotBody({ advice }: { advice: NonNullable<Extract<ChatTool, { type: 'allotment' }>['data']>['advice'] }) {
  return (
    <div className="rounded-16 border border-line bg-white px-3.5 py-3">
      <p className="text-body-s text-ink">{advice.explanation}</p>
      {advice.steps.length > 0 && (
        <ol className="mt-2 flex flex-col gap-1.5">
          {advice.steps.map((s, i) => (
            <li key={i} className="flex gap-2 text-body-s text-ink">
              <span className="font-mono text-mono-s text-muted">{i + 1}.</span>
              <span>{s}</span>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
