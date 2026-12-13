import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { Page, TopBar } from '@/components/app/Shell';
import { Button } from '@/components/ui/Button';
import { Icon } from '@/components/ui/Icon';
import { IconButton, TierBadge } from '@/components/ui/atoms';
import { AddToFormButton, ChanceBadge, CollegeExtrasCard } from '@/components/app/AdmissionWidgets';
import { useStudent } from '@/lib/StudentContext';
import { api, mapRawTier, type Tier } from '@/lib/api';

type DetailBranch = {
  branch: string;
  choice_code?: string;
  category: string;
  closing_percentile: number | null;
  closing_rank: number | null;
  round: number;
  academic_year: string;
  tier: string;
  prediction?: import('@/lib/api').Prediction | null;
};

type CollegeDetailData = {
  institute_code: string;
  institute_name: string;
  academic_year?: string;
  autonomy_type?: string;
  naac_grade?: string;
  district?: string;
  category_applied?: string;
  branches: DetailBranch[];
  historical_trend: { academic_year: string; category: string; closing_percentile: number | null; closing_rank: number | null; round: number }[];
  fee_data?: { total_annual_fee?: number; annual_tuition_fee?: number };
  concession_data?: { category: string; effective_annual_fee: number; waiver_percentage: number; total_4yr_savings: number };
  placement_data?: { median_package?: number; average_package?: number; highest_package?: number };
  source_citation?: string;
};

function fmtMoney(v?: number | null) {
  if (!v || v <= 0) return 'Not published';
  if (v >= 100000) return `Rs. ${(v / 100000).toFixed(2)}L`;
  return `Rs. ${Math.round(v).toLocaleString('en-IN')}`;
}

export function CollegeDetails() {
  const { id } = useParams();
  const nav = useNavigate();
  const { profile, shortlistedCodes, bookmarkedCodes, toggleShortlist, toggleBookmark } = useStudent();

  const [detail, setDetail] = useState<CollegeDetailData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const code = id || '';
  const saved = bookmarkedCodes.includes(code);
  const listed = shortlistedCodes.includes(code);

  useEffect(() => {
    let off = false;
    if (!code) return;
    setLoading(true);
    setError(null);
    api
      .getCollegeDetail(code, profile.category, profile.percentile)
      .then((res) => {
        if (!off) setDetail(res.college as unknown as CollegeDetailData);
      })
      .catch((e) => {
        if (!off) setError(e instanceof Error ? e.message : 'Unable to load institute details.');
      })
      .finally(() => {
        if (!off) setLoading(false);
      });
    return () => {
      off = true;
    };
  }, [code, profile.category, profile.percentile]);

  if (loading) {
    return (
      <>
        <TopBar title="College Details" />
        <Page>
          <div className="skeleton h-[220px] rounded-28" />
          <div className="skeleton h-[300px] rounded-lg" />
        </Page>
      </>
    );
  }

  if (error || !detail) {
    return (
      <>
        <TopBar title="College Details" />
        <Page>
          <div className="rounded-lg border border-line bg-white p-6 text-center">
            <p className="text-h4 text-ink">Institute details unavailable</p>
            <p className="mt-1 text-body-s text-muted">{error || `Code ${code} was not found.`}</p>
            <Button variant="dark" size="M" className="mt-4" to="/app/colleges">
              Back to Explorer
            </Button>
          </div>
        </Page>
      </>
    );
  }

  const topBranch = detail.branches[0];
  const topTier: Tier = mapRawTier(topBranch?.tier, topBranch?.closing_percentile ?? null, profile.percentile);
  const baseFee = detail.fee_data?.total_annual_fee ?? detail.fee_data?.annual_tuition_fee;
  const medPkg = detail.placement_data?.median_package ?? detail.placement_data?.average_package;

  return (
    <>
      <TopBar
        title={detail.institute_name}
        action={
          <IconButton
            icon="bookmark"
            label={saved ? 'Remove bookmark' : 'Bookmark'}
            onClick={() => toggleBookmark(detail.institute_code)}
          />
        }
      />
      <Page>
        <div className="grid gap-5 lg:grid-cols-12">
          {/* Overview Card */}
          <section className="flex flex-col gap-3 rounded-28 bg-ink p-6 text-paper lg:col-span-7">
            <div className="flex flex-wrap items-center gap-2">
              <TierBadge tier={topTier} />
              <span className="rounded-pill bg-ink-3 px-2.5 py-1 font-mono text-mono-s uppercase text-paper">
                Code {detail.institute_code}
              </span>
              {detail.naac_grade && (
                <span className="rounded-pill bg-ink-3 px-2.5 py-1 font-mono text-mono-s uppercase text-volt">
                  NAAC {detail.naac_grade}
                </span>
              )}
            </div>
            <h2 className="font-display text-m-h2 lg:text-h3">{detail.institute_name}</h2>
            <p className="flex items-center gap-1.5 text-body-s text-muted-dark">
              <Icon name="map-pin" size={16} />
              {detail.district || 'Maharashtra'} · {detail.autonomy_type || 'Affiliated'}
            </p>
            <div className="grid grid-cols-3 gap-2.5 pt-2">
              <div className="rounded-14 bg-ink-2 p-3">
                <p className="font-mono text-mono-s uppercase text-muted-dark">ANNUAL FEE</p>
                <p className="mt-1 text-label-strong">{fmtMoney(baseFee)}</p>
              </div>
              <div className="rounded-14 bg-ink-2 p-3">
                <p className="font-mono text-mono-s uppercase text-muted-dark">MEDIAN CTC</p>
                <p className="mt-1 text-label-strong">{fmtMoney(medPkg)}</p>
              </div>
              <div className="rounded-14 bg-ink-2 p-3">
                <p className="font-mono text-mono-s uppercase text-muted-dark">YOUR %ILE</p>
                <p className="mt-1 text-label-strong">
                  {profile.percentile != null ? profile.percentile.toFixed(2) : 'Not set'}
                </p>
              </div>
            </div>
            {detail.concession_data && detail.concession_data.waiver_percentage > 0 && (
              <div className="rounded-14 bg-ink-2 p-3 text-body-xs text-volt">
                MahaDBT {detail.concession_data.category} Concession: Pay{' '}
                <strong>{fmtMoney(detail.concession_data.effective_annual_fee)}/yr</strong> (
                {detail.concession_data.waiver_percentage.toFixed(0)}% waiver, 4-Yr savings{' '}
                {fmtMoney(detail.concession_data.total_4yr_savings)})
              </div>
            )}
            <div className="flex gap-2.5 pt-2">
              <Button variant="light" full onClick={() => nav(`/app/compare?codes=${detail.institute_code}`)}>
                Compare
              </Button>
              <Button
                full
                variant={listed ? 'primary' : 'outline'}
                className={!listed ? 'border-paper text-paper hover:bg-paper hover:text-ink' : ''}
                onClick={() => toggleShortlist(detail.institute_code)}
              >
                {listed ? 'Shortlisted ✓' : 'Add to Shortlist'}
              </Button>
            </div>
          </section>

          {/* Historical Trend */}
          <section className="flex flex-col gap-3 rounded-lg border border-line bg-white p-5 lg:col-span-5">
            <h3 className="text-h5">Multi-Year Historical Cutoffs</h3>
            <p className="text-body-xs text-muted">
              {topBranch?.branch || 'Primary branch'} · Category {detail.category_applied || profile.category}
            </p>
            {detail.historical_trend.length === 0 ? (
              <p className="py-4 text-body-s text-muted">No multi-year trend records available.</p>
            ) : (
              <div className="flex flex-col divide-y divide-paper-2">
                {detail.historical_trend.map((h) => (
                  <div key={h.academic_year} className="flex items-center justify-between py-2.5 text-body-s">
                    <span className="font-medium text-ink">
                      {h.academic_year} (R{h.round} · {h.category})
                    </span>
                    <span className="font-semibold text-iris">
                      {h.closing_percentile != null ? `${h.closing_percentile.toFixed(2)}%` : 'N/A'}
                      {h.closing_rank != null ? ` (#${h.closing_rank.toLocaleString('en-IN')})` : ''}
                    </span>
                  </div>
                ))}
              </div>
            )}
            <p className="mt-auto text-body-xs text-muted">{detail.source_citation}</p>
          </section>
        </div>

        <CollegeExtrasCard code={detail.institute_code} district={detail.district} />

        {/* All Branches */}
        <section className="overflow-hidden rounded-lg border border-line bg-white">
          <div className="border-b border-paper-2 px-5 py-4">
            <h3 className="text-h5">Branches, DTE Choice Codes &amp; Cutoffs ({detail.academic_year || 'Latest'})</h3>
          </div>
          <div className="divide-y divide-paper-2">
            {detail.branches.map((b) => {
              const tier = mapRawTier(b.tier, b.closing_percentile, profile.percentile);
              return (
                <div key={`${b.branch}-${b.choice_code}`} className="flex flex-wrap items-center gap-3 px-5 py-3">
                  <div className="min-w-[200px] flex-1">
                    <p className="text-label-strong text-ink">{b.branch}</p>
                    <p className="font-mono text-mono-s text-muted">
                      DTE Choice: {b.choice_code || 'N/A'} · {b.category} · Round {b.round}
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="text-label-strong text-ink">
                      {b.closing_percentile != null ? `${b.closing_percentile.toFixed(2)}%` : 'N/A'}
                    </p>
                    <p className="text-body-xs text-muted">
                      {b.closing_rank != null ? `Rank #${b.closing_rank.toLocaleString('en-IN')}` : ''}
                    </p>
                  </div>
                  <div className="max-w-[220px] text-right">
                    <p className="text-label-strong text-ink">
                      {b.prediction?.status === 'ok' && b.prediction.predicted_cutoff != null
                        ? `Predicted ~${b.prediction.predicted_cutoff.toFixed(2)}%`
                        : 'Prediction unavailable'}
                    </p>
                    <p className="text-body-xs text-muted">
                      {b.prediction?.status === 'ok'
                        ? `Model ${b.prediction.model_version} · ${b.prediction.training_period}`
                        : b.prediction?.reason || ''}
                    </p>
                    <p className="text-body-xs italic text-muted">AI-CON Model Prediction — Not an Official CAP Cutoff</p>
                  </div>
                  <div className="flex flex-col items-end gap-2">
                    <TierBadge tier={tier} />
                    <ChanceBadge chance={b.prediction?.chance_percent} />
                    <AddToFormButton c={{ institute_code: detail.institute_code, institute_name: detail.institute_name, branch: b.branch, choice_code: b.choice_code || null, district: detail.district || null }} />
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      </Page>
    </>
  );
}

export function Compare() {
  const [params, setParams] = useSearchParams();
  const { profile, shortlistedCodes } = useStudent();
  const rawCodes = params.get('codes') || shortlistedCodes.slice(0, 2).join(',') || '06006,06271';
  const [codesInput, setCodesInput] = useState(rawCodes);
  const [items, setItems] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const codeList = rawCodes.split(',').map((c) => c.trim()).filter(Boolean);
    if (!codeList.length) {
      setItems([]);
      setLoading(false);
      return;
    }
    setLoading(true);
    api
      .compareColleges(codeList, profile.category, profile.branches[0] || 'Computer', profile.percentile)
      .then((res) => setItems(res.results))
      .catch(() => setItems([]))
      .finally(() => setLoading(false));
  }, [rawCodes, profile.category, profile.branches, profile.percentile]);

  return (
    <>
      <TopBar title={`Compare Colleges (${items.length})`} />
      <Page>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            setParams({ codes: codesInput });
          }}
          className="flex flex-wrap items-center gap-2 rounded-lg border border-line bg-white p-4"
        >
          <input
            value={codesInput}
            onChange={(e) => setCodesInput(e.target.value)}
            placeholder="Comma-separated DTE institute codes e.g. 06006,06271,06175"
            className="h-10 min-w-[240px] flex-1 rounded-12 border border-line px-3 text-body-s outline-none focus:border-iris"
          />
          <Button type="submit" variant="dark" size="M">
            Compare
          </Button>
          <Link to="/app/colleges" className="text-label-s text-iris underline">
            Pick from Explorer
          </Link>
        </form>

        {loading ? (
          <div className="skeleton h-[340px] rounded-20" />
        ) : items.length === 0 ? (
          <div className="rounded-lg border border-line bg-white p-8 text-center">
            <p className="text-h5">Enter 2 or more DTE institute codes to compare side-by-side.</p>
          </div>
        ) : (
          <div className="overflow-x-auto rounded-lg border border-line bg-white">
            <table className="w-full min-w-[640px] text-left text-body-s">
              <thead className="border-b border-line bg-paper">
                <tr>
                  <th className="p-4 font-mono text-mono-s uppercase text-muted">Metric</th>
                  {items.map((c) => (
                    <th key={String(c.institute_code)} className="p-4">
                      <span className="block font-mono text-mono-s text-muted">{String(c.institute_code)}</span>
                      <Link to={`/app/colleges/${c.institute_code}`} className="text-h5 text-ink hover:underline">
                        {String(c.institute_name)}
                      </Link>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-paper-2">
                {[
                  ['Branch', (c: Record<string, unknown>) => String(c.branch || 'N/A')],
                  ['DTE Choice Code', (c: Record<string, unknown>) => String(c.choice_code || 'N/A')],
                  [
                    'Closing Cutoff',
                    (c: Record<string, unknown>) =>
                      typeof c.closing_percentile === 'number'
                        ? `${c.closing_percentile.toFixed(2)}% (#${c.closing_rank ?? 'N/A'})`
                        : 'Unavailable',
                  ],
                  ['Your chance', (c: Record<string, unknown>) => (typeof c.chance_percent === 'number' ? `${c.chance_percent}%` : '—')],
                  ['Autonomy', (c: Record<string, unknown>) => String(c.autonomy_type || 'Affiliated')],
                  ['NAAC', (c: Record<string, unknown>) => String(c.naac_grade || 'Unpublished')],
                  ['Annual FRA Fee', (c: Record<string, unknown>) => fmtMoney(c.annual_fee as number | null)],
                  ['Median CTC', (c: Record<string, unknown>) => fmtMoney(c.median_package as number | null)],
                ].map(([label, getter]) => (
                  <tr key={String(label)}>
                    <td className="p-4 font-mono text-mono-s uppercase text-muted">{String(label)}</td>
                    {items.map((c) => (
                      <td key={String(c.institute_code)} className="p-4 font-medium text-ink">
                        {(getter as (x: Record<string, unknown>) => string)(c)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Page>
    </>
  );
}
