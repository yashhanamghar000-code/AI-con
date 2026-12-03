import { AnimatePresence, motion } from 'framer-motion';
import { useEffect, useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { CollegeCard } from '@/components/app/CollegeCard';
import { Page } from '@/components/app/Shell';
import { IconButton, Segmented } from '@/components/ui/atoms';
import { Icon } from '@/components/ui/Icon';
import { colleges as sample, tierCounts, type College, type Tier } from '@/data/sample';
import { api } from '@/lib/api';

type Filter = 'all' | Tier;

/** Map one row coming from /api/colleges/search into the UI card shape. Field names are read defensively. */
function fromApi(r: Record<string, unknown>, pct: number, i: number): College {
  const s = (k: string[]) => { for (const x of k) if (r[x] != null) return String(r[x]); return ''; };
  const n = (k: string[]) => { for (const x of k) if (typeof r[x] === 'number') return r[x] as number; return null; };
  const last = n(['cutoff', 'percentile', 'closing_percentile', 'last_cutoff']);
  const tier: Tier = last == null ? 'match' : last > pct + 1 ? 'reach' : last < pct - 3 ? 'safe' : 'match';
  return {
    id: s(['institute_code', 'college_code', 'id']) || `api-${i}`,
    name: s(['institute_name', 'college_name', 'name']) || 'College',
    city: s(['city', 'district', 'location']) || 'Maharashtra',
    area: s(['area', 'branch']) || '',
    branch: s(['branch', 'course_name', 'course']) || 'Engineering',
    tier, lastClosing: last, userPercentile: pct,
    context: `${s(['year']) || 'Latest'} · CAP ${s(['round']) || 'round'} · ${s(['category']) || 'GOPENS'} · historical`,
    reason: last == null ? 'No verified cutoff available for this branch.' : 'Based on official CAP cutoff data.',
    isSample: false,
  };
}

export default function Colleges() {
  const [params, setParams] = useSearchParams();
  const nav = useNavigate();
  const filter = (params.get('tier') as Filter) || 'all';
  const [items, setItems] = useState<College[]>(sample);
  const [loading, setLoading] = useState(true);
  const [live, setLive] = useState(false);
  const pct = 92.4;

  useEffect(() => {
    let off = false;
    api.searchColleges({ branch: 'Computer', category: 'GOPENS', min_percentile: pct - 6, max_percentile: pct + 6, limit: 12 })
      .then((res) => { if (!off && res.results.length) { setItems(res.results.map((r, i) => fromApi(r, pct, i))); setLive(true); } })
      .catch(() => { /* backend offline → keep sample data */ })
      .finally(() => !off && setLoading(false));
    return () => { off = true; };
  }, []);

  const shown = useMemo(() => (filter === 'all' ? items : items.filter((c) => c.tier === filter)), [items, filter]);
  const count = (t: Tier) => items.filter((c) => c.tier === t).length || (live ? 0 : tierCounts[t]);

  return (
    <Page>
      <header className="flex items-start justify-between pt-3">
        <div>
          <h1 className="font-display text-m-h2">Your shortlist</h1>
          <p className="text-body-s text-muted">{live ? items.length : tierCounts.total} colleges · Computer & IT · around Pune</p>
        </div>
        <IconButton icon="sliders" label="Filters" />
      </header>

      <Segmented id="tier" value={filter} onChange={(v) => setParams(v === 'all' ? {} : { tier: v })}
        options={[{ value: 'all', label: `All ${live ? items.length : tierCounts.total}` }, { value: 'reach', label: `Reach ${count('reach')}` }, { value: 'match', label: `Match ${count('match')}` }, { value: 'safe', label: `Safe ${count('safe')}` }]} />

      <div className="flex gap-2 rounded-md bg-sky-light p-3 text-body-xs">
        <Icon name="info" size={16} className="mt-0.5 shrink-0" />
        {live ? 'Live data from the Neev backend. Cutoffs are historical reference points, not predictions.'
          : 'Sample data. Cutoffs are 2025 CAP Round 1 closing percentiles (GOPENH) — a reference point, not a prediction.'}
      </div>

      {loading ? (
        [0, 1].map((i) => <div key={i} className="skeleton h-[380px] rounded-lg" />)
      ) : (
        <AnimatePresence mode="popLayout">
          {shown.length === 0 && <p className="py-10 text-center text-body-s text-muted">No {filter} options yet — widen locations or branches.</p>}
          {shown.map((c, i) => (
            <motion.div key={c.id} layout initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ delay: i * 0.04 }}>
              <CollegeCard c={c} onCompare={() => nav(`/app/compare?ids=${c.id}`)} />
            </motion.div>
          ))}
        </AnimatePresence>
      )}
    </Page>
  );
}
