import { AnimatePresence, motion } from 'framer-motion';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { CollegeCard } from '@/components/app/CollegeCard';
import { Page } from '@/components/app/Shell';
import { Button } from '@/components/ui/Button';
import { Segmented } from '@/components/ui/atoms';
import { Icon } from '@/components/ui/Icon';
import { useStudent } from '@/lib/StudentContext';
import { api, normalizeCollegeItem, type CollegeItem, type Tier } from '@/lib/api';

type Filter = 'all' | Tier;

const BRANCHES = [
  'Computer Engineering',
  'Information Technology',
  'Artificial Intelligence and Data Science',
  'Electronics and Telecommunication Engg',
  'Mechanical Engineering',
  'Civil Engineering',
  'Electrical Engineering',
];
const LOCATIONS = ['Pune', 'Mumbai', 'Nagpur', 'Nashik', 'Aurangabad', 'Anywhere in Maharashtra'];
const CATEGORIES = ['OPEN', 'OBC', 'SC', 'ST', 'EWS', 'TFWS', 'SEBC'];

export default function Colleges() {
  const [params, setParams] = useSearchParams();
  const nav = useNavigate();
  const { profile } = useStudent();
  const filter = (params.get('tier') as Filter) || 'all';

  const [branch, setBranch] = useState(profile.branches[0] || 'Computer Engineering');
  const [location, setLocation] = useState(profile.locations[0] || 'Pune');
  const [category, setCategory] = useState(profile.category || 'OPEN');
  const [pctInput, setPctInput] = useState(profile.percentile != null ? String(profile.percentile) : '');
  const [searchText, setSearchText] = useState('');

  const [items, setItems] = useState<CollegeItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const effectivePct = useMemo(() => {
    const num = Number(pctInput);
    return pctInput.trim() !== '' && !Number.isNaN(num) ? num : profile.percentile;
  }, [pctInput, profile.percentile]);

  const fetchColleges = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.searchColleges({
        branch,
        category,
        location,
        percentile: effectivePct,
        limit: 30,
      });
      setItems(res.results.map((r, i) => normalizeCollegeItem(r, effectivePct, i)));
    } catch (e) {
      setItems([]);
      setError(e instanceof Error ? e.message : 'Unable to reach Admiro college API.');
    } finally {
      setLoading(false);
    }
  }, [branch, category, location, effectivePct]);

  useEffect(() => {
    fetchColleges();
  }, [fetchColleges]);

  const searched = useMemo(() => {
    const q = searchText.trim().toLowerCase();
    if (!q) return items;
    return items.filter(
      (c) =>
        c.institute_name.toLowerCase().includes(q) ||
        c.institute_code.toLowerCase().includes(q) ||
        c.branch.toLowerCase().includes(q),
    );
  }, [items, searchText]);

  const shown = useMemo(
    () => (filter === 'all' ? searched : searched.filter((c) => c.tier === filter)),
    [searched, filter],
  );
  const count = (t: Tier) => searched.filter((c) => c.tier === t).length;

  return (
    <Page>
      <header className="flex flex-wrap items-end justify-between gap-3 pt-2">
        <div>
          <h1 className="font-display text-m-h2 lg:text-h2">College Explorer</h1>
          <p className="text-body-s text-muted">
            {searched.length} verified colleges · {branch} · {location} · {category}
          </p>
        </div>
        {effectivePct == null && (
          <Button variant="outline" size="M" to="/onboarding">
            Add Your Percentile for Tiering
          </Button>
        )}
      </header>

      {/* Filter Bar */}
      <section className="grid gap-2.5 rounded-lg border border-line bg-white p-4 sm:grid-cols-2 lg:grid-cols-5">
        <label className="flex flex-col gap-1 text-label-s text-muted">
          Search name or code
          <input
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
            placeholder="e.g. COEP, 06271…"
            className="h-10 rounded-12 border border-line bg-paper/50 px-3 text-body-s text-ink outline-none focus:border-iris"
          />
        </label>
        <label className="flex flex-col gap-1 text-label-s text-muted">
          Branch
          <select
            value={branch}
            onChange={(e) => setBranch(e.target.value)}
            className="h-10 rounded-12 border border-line bg-paper/50 px-3 text-body-s text-ink outline-none focus:border-iris"
          >
            {BRANCHES.map((b) => <option key={b}>{b}</option>)}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-label-s text-muted">
          City / Scope
          <select
            value={location}
            onChange={(e) => setLocation(e.target.value)}
            className="h-10 rounded-12 border border-line bg-paper/50 px-3 text-body-s text-ink outline-none focus:border-iris"
          >
            {LOCATIONS.map((l) => <option key={l}>{l}</option>)}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-label-s text-muted">
          Category
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="h-10 rounded-12 border border-line bg-paper/50 px-3 text-body-s text-ink outline-none focus:border-iris"
          >
            {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-label-s text-muted">
          Percentile
          <input
            type="number"
            step="0.01"
            min="0"
            max="100"
            placeholder="e.g. 94.5"
            value={pctInput}
            onChange={(e) => setPctInput(e.target.value)}
            className="h-10 rounded-12 border border-line bg-paper/50 px-3 text-body-s text-ink outline-none focus:border-iris"
          />
        </label>
      </section>

      <Segmented
        id="tier"
        value={filter}
        onChange={(v) => setParams(v === 'all' ? {} : { tier: v })}
        options={[
          { value: 'all', label: `All ${searched.length}` },
          { value: 'reach', label: `Reach ${count('reach')}` },
          { value: 'match', label: `Match ${count('match')}` },
          { value: 'safe', label: `Safe ${count('safe')}` },
          { value: 'unavailable', label: `No prediction ${count('unavailable')}` },
        ]}
      />

      <div className="flex items-center gap-2 rounded-md bg-sky-light p-3 text-body-xs">
        <Icon name="info" size={16} className="shrink-0" />
        <span>
          Grounded live data from official Maharashtra CET Cell CAP cutoffs, FRA fee orders &amp; NIRF disclosures. Cutoffs are historical benchmarks, not guarantees.
        </span>
      </div>

      {error ? (
        <div className="flex flex-col items-center gap-3 rounded-lg border border-coral bg-coral-light/50 p-6 text-center">
          <p className="text-h5 text-ink">Backend Offline</p>
          <p className="text-body-s text-muted">{error}</p>
          <Button variant="dark" size="M" onClick={fetchColleges}>
            Retry
          </Button>
        </div>
      ) : loading ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {[0, 1, 2, 3, 4, 5].map((i) => <div key={i} className="skeleton h-[340px] rounded-lg" />)}
        </div>
      ) : (
        <AnimatePresence mode="popLayout">
          {shown.length === 0 ? (
            <div className="rounded-lg border border-line bg-white p-10 text-center">
              <p className="text-h5 text-ink">No colleges matched this filter</p>
              <p className="mt-1 text-body-s text-muted">
                Try switching location to Anywhere in Maharashtra or selecting a broader branch.
              </p>
              <div className="mt-4 flex justify-center gap-3">
                <Button variant="outline" size="M" onClick={() => setLocation('Anywhere in Maharashtra')}>
                  All Maharashtra
                </Button>
                <Link to="/app/chat" className="rounded-pill bg-volt px-5 py-2.5 text-label-m font-medium text-ink">
                  Ask Admiro
                </Link>
              </div>
            </div>
          ) : (
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {shown.map((c, i) => (
                <motion.div
                  key={`${c.institute_code}-${c.branch}`}
                  className="min-w-0"
                  layout
                  initial={{ opacity: 0, y: 12 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0 }}
                  transition={{ delay: Math.min(i, 12) * 0.03 }}
                >
                  <CollegeCard
                    c={c}
                    onCompare={() => {
                      const second = shown.find((x) => x.institute_code !== c.institute_code)?.institute_code;
                      nav(`/app/compare?codes=${second ? `${c.institute_code},${second}` : c.institute_code}`);
                    }}
                  />
                </motion.div>
              ))}
            </div>
          )}
        </AnimatePresence>
      )}
    </Page>
  );
}
