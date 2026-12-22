import { motion } from 'framer-motion';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/Button';
import { Icon } from '@/components/ui/Icon';
import { TierBadge } from '@/components/ui/atoms';
import { ChanceBadge } from '@/components/app/AdmissionWidgets';
import { useStudent } from '@/lib/StudentContext';
import type { CollegeItem } from '@/lib/api';
import { cn } from '@/lib/cn';
import { bouncy } from '@/lib/motion';

function formatMoney(val: number | null | undefined): string | null {
  if (val == null || val <= 0) return null;
  if (val >= 100000) return `Rs. ${(val / 100000).toFixed(2)}L`;
  return `Rs. ${Math.round(val).toLocaleString('en-IN')}`;
}

export function CollegeCard({
  c,
  onCompare,
  compact,
}: {
  c: CollegeItem;
  onCompare?: (code: string) => void;
  compact?: boolean;
}) {
  const { shortlistedCodes, bookmarkedCodes, toggleShortlist, toggleBookmark } = useStudent();
  const saved = bookmarkedCodes.includes(c.institute_code);
  const listed = shortlistedCodes.includes(c.institute_code);

  const userPct = c.closing_percentile != null ? null : null;
  void userPct;
  const cut = c.closing_percentile != null ? Math.min(100, Math.max(0, ((c.closing_percentile - 60) / 40) * 100)) : 0;

  const effFee = c.concession_data?.waiver_percentage
    ? formatMoney(c.concession_data.effective_annual_fee)
    : formatMoney(c.annual_fee);
  const medPkg = formatMoney(c.median_package);

  return (
    <motion.article
      whileHover={{ y: -3 }}
      transition={bouncy}
      className="flex h-full min-w-0 flex-col gap-3 rounded-lg border border-line bg-white p-5 shadow-card hover:shadow-float"
    >
      <div className="flex flex-wrap items-center gap-2">
        <TierBadge tier={c.tier} />
        <ChanceBadge chance={c.chance_percent} band={c.chance_band} compact />
        <span className="rounded-md border border-line px-2 py-0.5 font-mono text-mono-s text-muted">
          {c.institute_code}
        </span>
        {c.choice_code && (
          <span className="rounded-md bg-iris-light px-2 py-0.5 font-mono text-mono-s text-ink">
            CAP {c.choice_code}
          </span>
        )}
        <button
          type="button"
          aria-label={saved ? 'Remove bookmark' : 'Save college'}
          aria-pressed={saved}
          onClick={() => toggleBookmark(c.institute_code)}
          className="tap ml-auto text-ink"
        >
          <Icon name="bookmark" filled={saved} />
        </button>
      </div>

      <Link to={`/app/colleges/${c.institute_code}`} className="text-h4 leading-snug text-ink hover:underline">
        {c.institute_name}
      </Link>

      <p className="flex flex-wrap items-center gap-1.5 text-body-s text-muted">
        <Icon name="map-pin" size={15} />
        <span>{c.city}</span>
        <span>·</span>
        <span>{c.autonomy_type}</span>
        {c.naac_grade && (
          <>
            <span>·</span>
            <span className="font-medium text-iris">NAAC {c.naac_grade}</span>
          </>
        )}
      </p>

      <span className="w-fit rounded-pill bg-paper px-3 py-1 text-label-s text-ink">{c.branch}</span>

      <div className="flex flex-col gap-2 rounded-md bg-paper p-3.5">
        <div className="flex items-end justify-between">
          <div>
            <p className="font-mono text-mono-s uppercase text-muted">Historical Closing</p>
            <p className="font-display text-h3 text-ink">
              {c.closing_percentile != null ? `${c.closing_percentile.toFixed(2)}%` : 'Unavailable'}
            </p>
          </div>
          <div className="text-right">
            <p className="font-mono text-mono-s uppercase text-muted">Closing Rank</p>
            <p className="font-display text-h4 text-iris">
              {c.closing_rank != null ? `#${Math.round(c.closing_rank).toLocaleString('en-IN')}` : 'N/A'}
            </p>
          </div>
        </div>
        <div className="relative h-1.5 overflow-hidden rounded-pill bg-paper-2">
          <motion.div
            className="h-full rounded-pill bg-ink/85"
            initial={{ width: 0 }}
            whileInView={{ width: `${cut}%` }}
            viewport={{ once: true }}
            transition={{ duration: 0.7 }}
          />
        </div>
        <p className="text-body-xs text-muted">
          Historical (official): {c.academic_year || 'Latest'} · CAP Round {c.round || 1} · {c.category}
        </p>
      </div>

      <div className="flex flex-col gap-1 rounded-md border border-line p-3.5" data-testid="prediction-block">
        {c.prediction?.status === 'ok' && c.prediction.predicted_cutoff != null ? (
          <>
            <p className="font-mono text-mono-s uppercase text-muted">Predicted cutoff {c.prediction.target_cycle || ''}</p>
            <p className="font-display text-h3 text-ink">~{c.prediction.predicted_cutoff.toFixed(2)}%</p>
            {c.prediction.difference != null && (
              <p className="text-body-xs text-ink">
                Your percentile {c.prediction.candidate_percentile?.toFixed(2)} · difference {c.prediction.difference >= 0 ? '+' : ''}
                {c.prediction.difference.toFixed(2)}
              </p>
            )}
            <p className="text-body-xs text-muted">
              Model {c.prediction.model_version} · trained {c.prediction.training_period}
            </p>
          </>
        ) : (
          <>
            <p className="font-mono text-mono-s uppercase text-muted">Prediction unavailable</p>
            <p className="text-body-xs text-muted">{c.prediction?.reason || 'The model could not produce a reliable prediction.'}</p>
          </>
        )}
        <p className="text-body-xs italic text-muted">Admiro Model Prediction — Not an Official CAP Cutoff</p>
      </div>

      {!compact && (effFee || medPkg) && (
        <div className="grid grid-cols-2 gap-2 text-body-xs">
          <div className="rounded-12 bg-paper-2/70 px-3 py-2">
            <span className="block font-mono text-mono-s uppercase text-muted">
              {c.concession_data?.waiver_percentage ? `Net Fee (${c.concession_data.waiver_percentage}% off)` : 'Annual FRA Fee'}
            </span>
            <span className="font-semibold text-ink">{effFee || 'Not published'}</span>
          </div>
          <div className="rounded-12 bg-paper-2/70 px-3 py-2">
            <span className="block font-mono text-mono-s uppercase text-muted">Median CTC</span>
            <span className="font-semibold text-ink">{medPkg || 'Not published'}</span>
          </div>
        </div>
      )}

      <div className="mt-auto flex gap-2.5 pt-1">
        <Button variant="outline" size="M" full onClick={() => onCompare?.(c.institute_code)}>
          Compare
        </Button>
        <Button
          variant={listed ? 'primary' : 'dark'}
          size="M"
          full
          onClick={() => toggleShortlist(c.institute_code)}
        >
          {listed ? 'Shortlisted ✓' : 'Shortlist'}
        </Button>
      </div>
    </motion.article>
  );
}

export function CollegeCardMock() {
  return (
    <div className={cn('pointer-events-none rounded-lg border border-line bg-white p-5 shadow-card')}>
      <p className="font-mono text-mono-s uppercase text-iris">Sample Preview</p>
      <p className="mt-1 text-h4 text-ink">Official DTE CAP Match Card</p>
      <p className="mt-1 text-body-s text-muted">Live cutoffs, FRA fees &amp; placement data appear after onboarding.</p>
    </div>
  );
}
