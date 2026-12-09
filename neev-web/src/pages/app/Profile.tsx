import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Page } from '@/components/app/Shell';
import { Button } from '@/components/ui/Button';
import { Chip, ProgressBar } from '@/components/ui/atoms';
import { Icon } from '@/components/ui/Icon';
import { useStudent } from '@/lib/StudentContext';
import { api, session } from '@/lib/api';

const CATEGORIES = ['OPEN', 'OBC', 'SC', 'ST', 'EWS', 'TFWS', 'SEBC', 'VJ/DT-NT(A)', 'NT(B)', 'NT(C)'];
const BRANCHES = [
  'Computer Engineering',
  'Information Technology',
  'Artificial Intelligence and Data Science',
  'Electronics and Telecommunication Engg',
  'Mechanical Engineering',
  'Civil Engineering',
];
const LOCATIONS = ['Pune', 'Mumbai', 'Nagpur', 'Nashik', 'Aurangabad', 'Anywhere in Maharashtra'];

export default function Profile() {
  const nav = useNavigate();
  const user = session.user;
  const { profile, completion, updateProfile, refreshProfile } = useStudent();

  const [name, setName] = useState(profile.name || user?.name || '');
  const [percentile, setPercentile] = useState(profile.percentile != null ? String(profile.percentile) : '');
  const [category, setCategory] = useState(profile.category || 'OPEN');
  const [branches, setBranches] = useState<string[]>(profile.branches);
  const [locations, setLocations] = useState<string[]>(profile.locations);
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState('');

  const initials = (name || 'ST')
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((s) => s[0].toUpperCase())
    .join('');

  const toggleItem = (list: string[], setList: (v: string[]) => void, val: string) => {
    const next = list.includes(val) ? list.filter((x) => x !== val) : [...list, val];
    if (next.length > 0) setList(next);
  };

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setSavedMsg('');
    const numPct = percentile.trim() === '' ? null : Number(percentile);
    try {
      await updateProfile({
        user_id: session.userId,
        name: name.trim() || 'Student',
        percentile: numPct != null && !Number.isNaN(numPct) ? numPct : null,
        category,
        branches,
        locations,
        district: locations[0] === 'Anywhere in Maharashtra' ? 'Maharashtra' : locations[0] || 'Pune',
        is_confirmed: true,
      });
      setSavedMsg('Profile saved & synced.');
    } finally {
      setSaving(false);
    }
  }

  return (
    <Page className="gap-5">
      <header className="flex flex-wrap items-center gap-4 pt-2">
        <span className="flex h-16 w-16 items-center justify-center rounded-full bg-volt font-display text-h3 text-ink">
          {initials}
        </span>
        <div className="flex flex-1 flex-col gap-1.5">
          <h1 className="text-h3">{name || 'Your Student Profile'}</h1>
          <ProgressBar value={completion} className="max-w-xs" />
          <p className="text-body-xs text-muted">
            Profile {Math.round(completion * 100)}% complete · {user?.email || 'Local workspace'}
          </p>
        </div>
      </header>

      <form onSubmit={save} className="grid gap-5 lg:grid-cols-12">
        <section className="flex flex-col gap-4 rounded-lg border border-line bg-white p-5 lg:col-span-6">
          <p className="font-mono text-mono-s uppercase text-iris">Academic &amp; Eligibility</p>
          <label className="flex flex-col gap-1 text-label-m">
            Full Name
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Enter your name"
              className="h-11 rounded-12 border border-line px-3.5 text-body-m outline-none focus:border-iris"
            />
          </label>
          <label className="flex flex-col gap-1 text-label-m">
            {profile.exam} Percentile
            <input
              type="number"
              step="0.01"
              min="0"
              max="100"
              value={percentile}
              onChange={(e) => setPercentile(e.target.value)}
              placeholder="e.g. 94.50"
              className="h-11 rounded-12 border border-line px-3.5 text-body-m outline-none focus:border-iris"
            />
          </label>
          <label className="flex flex-col gap-1 text-label-m">
            CAP Category / Seat Quota
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="h-11 rounded-12 border border-line bg-white px-3.5 text-body-m outline-none focus:border-iris"
            >
              {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
            </select>
          </label>
        </section>

        <section className="flex flex-col gap-5 rounded-lg border border-line bg-white p-5 lg:col-span-6">
          <div className="flex flex-col gap-2">
            <h2 className="font-mono text-mono-s uppercase text-iris">Preferred Branches</h2>
            <div className="flex flex-wrap gap-2">
              {BRANCHES.map((b) => (
                <Chip key={b} tone="filter" selected={branches.includes(b)} onClick={() => toggleItem(branches, setBranches, b)}>
                  {b}
                </Chip>
              ))}
            </div>
          </div>

          <div className="flex flex-col gap-2">
            <h2 className="font-mono text-mono-s uppercase text-iris">Preferred Locations</h2>
            <div className="flex flex-wrap gap-2">
              {LOCATIONS.map((l) => (
                <Chip key={l} tone="filter" selected={locations.includes(l)} onClick={() => toggleItem(locations, setLocations, l)}>
                  {l}
                </Chip>
              ))}
            </div>
          </div>

          <div className="mt-auto flex flex-col gap-2 pt-2">
            {savedMsg && (
              <p className="rounded-12 bg-mint-light px-3 py-2 text-body-s font-medium text-ink">
                {savedMsg}
              </p>
            )}
            <Button type="submit" variant="dark" full loading={saving}>
              Save Profile Changes
            </Button>
          </div>
        </section>
      </form>

      <p className="flex items-center gap-2 rounded-md bg-paper-2 p-3 text-body-xs">
        <Icon name="shield" size={18} />
        Your details are stored securely and used only to filter cutoffs, MahaDBT concessions, and CAP document checklists.
      </p>
      <div className="flex flex-wrap gap-3">
        <Button
          variant="outline"
          onClick={async () => {
            await api.logout(); // revoke server-side tokens before wiping local data
            session.resetAll();
            await refreshProfile();
            setName('');
            setPercentile('');
            setCategory('OPEN');
            setBranches([]);
            setLocations([]);
            setSavedMsg('Cleared cached profile & local data.');
          }}
        >
          Clear Cached Data &amp; Reset
        </Button>
        {user && (
          <Button
            variant="outline"
            onClick={() => {
              session.clear();
              nav('/');
            }}
          >
            Log out
          </Button>
        )}
      </div>
    </Page>
  );
}
