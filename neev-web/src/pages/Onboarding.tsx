import { AnimatePresence, motion } from 'framer-motion';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/Button';
import { Chip, IconButton } from '@/components/ui/atoms';
import { Icon } from '@/components/ui/Icon';
import { useStudent } from '@/lib/StudentContext';
import { session } from '@/lib/api';
import { cn } from '@/lib/cn';
import { ease } from '@/lib/motion';

const CATEGORIES = ['OPEN', 'OBC', 'SC', 'ST', 'VJ/DT-NT(A)', 'NT(B)', 'NT(C)', 'NT(D)', 'SEBC', 'EWS', 'TFWS'];
const BRANCH_LIST = [
  'Computer Engineering',
  'Information Technology',
  'Artificial Intelligence and Data Science',
  'Electronics and Telecommunication Engg',
  'Mechanical Engineering',
  'Civil Engineering',
  'Electrical Engineering',
];
const LOCATIONS = ['Pune', 'Mumbai', 'Nagpur', 'Nashik', 'Aurangabad', 'Kolhapur', 'Anywhere in Maharashtra'];

function SelectCard({ title, desc, selected, onClick }: { title: string; desc: string; selected: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={selected}
      className={cn(
        'flex h-[72px] items-center gap-3 rounded-18 border p-4 text-left transition-colors',
        selected ? 'border-ink bg-ink text-paper' : 'border-line bg-white hover:border-ink/60',
      )}
    >
      <span className="flex-1">
        <span className="block text-label-strong">{title}</span>
        <span className={cn('block text-body-xs', selected ? 'text-muted-dark' : 'text-muted')}>{desc}</span>
      </span>
      <span className={cn('flex h-6 w-6 items-center justify-center rounded-full border', selected ? 'border-volt bg-volt text-ink' : 'border-line')}>
        {selected && <Icon name="check" size={14} />}
      </span>
    </button>
  );
}

export default function Onboarding() {
  const nav = useNavigate();
  const { profile, updateProfile } = useStudent();
  const [step, setStep] = useState(1);
  const [saving, setSaving] = useState(false);
  const [d, setD] = useState({
    role: profile.role || 'student',
    exam: profile.exam || 'MHT-CET',
    percentile: profile.percentile != null ? String(profile.percentile) : '',
    category: profile.category || 'OPEN',
    branches: profile.branches.length ? profile.branches : ['Computer Engineering'],
    locations: profile.locations.length ? profile.locations : ['Pune'],
  });
  const [err, setErr] = useState('');
  const TOTAL = 5;

  const toggle = (k: 'branches' | 'locations', v: string) =>
    setD((s) => {
      const exists = s[k].includes(v);
      const next = exists ? s[k].filter((x) => x !== v) : [...s[k], v];
      return { ...s, [k]: next.length ? next : s[k] };
    });

  async function next() {
    setErr('');
    if (step === 3) {
      const p = Number(d.percentile);
      if (!d.percentile || Number.isNaN(p) || p <= 0 || p > 100) {
        return setErr('Enter a valid percentile between 0.01 and 100.');
      }
    }
    if (step < TOTAL) return setStep(step + 1);

    setSaving(true);
    try {
      await updateProfile({
        user_id: session.userId,
        name: profile.name || session.user?.name || 'Student',
        role: d.role,
        exam: d.exam,
        percentile: Number(d.percentile),
        category: d.category,
        district: d.locations[0] === 'Anywhere in Maharashtra' ? 'Maharashtra' : d.locations[0] || 'Pune',
        branches: d.branches,
        locations: d.locations,
        is_confirmed: true,
      });
    } finally {
      setSaving(false);
    }
    nav('/app');
  }

  const body = {
    1: (
      <>
        <h1 className="font-display text-m-h2">Who’s <span className="font-serif font-normal italic text-iris">planning</span> this?</h1>
        <p className="text-body-s text-muted">Parents get the same verified cutoffs, in plain language.</p>
        <SelectCard title="I’m a student" desc="Build and track my CAP option form" selected={d.role === 'student'} onClick={() => setD({ ...d, role: 'student' })} />
        <SelectCard title="I’m a parent" desc="Understand cutoffs, fees & risk together" selected={d.role === 'parent'} onClick={() => setD({ ...d, role: 'parent' })} />
      </>
    ),
    2: (
      <>
        <h1 className="font-display text-m-h2">Candidature</h1>
        <p className="text-body-s text-muted">Determines which CAP seat quotas apply to your merit rank.</p>
        <SelectCard title="Maharashtra State" desc="Domicile / state candidature (GOPENS, OBC, EWS, etc.)" selected onClick={() => {}} />
        <SelectCard title="All India (JEE Main)" desc="Use AI quota alongside MHT-CET score" selected={d.exam === 'JEE Main'} onClick={() => setD({ ...d, exam: 'JEE Main' })} />
      </>
    ),
    3: (
      <>
        <h1 className="font-display text-m-h2">How did your <span className="font-serif font-normal italic text-iris">exam</span> go?</h1>
        <p className="text-body-s text-muted">We evaluate historical DTE cutoffs against this exact score.</p>
        <div className="grid gap-3 sm:grid-cols-2">
          <SelectCard title="MHT-CET" desc="Maharashtra Engineering CAP" selected={d.exam === 'MHT-CET'} onClick={() => setD({ ...d, exam: 'MHT-CET' })} />
          <SelectCard title="JEE Main" desc="All India quota comparison" selected={d.exam === 'JEE Main'} onClick={() => setD({ ...d, exam: 'JEE Main' })} />
        </div>
        <label className="flex flex-col gap-2 text-label-m">
          {d.exam} percentile
          <input
            inputMode="decimal"
            placeholder="e.g. 94.50"
            value={d.percentile}
            onChange={(e) => setD({ ...d, percentile: e.target.value })}
            aria-invalid={!!err}
            className={cn(
              'h-[52px] rounded-14 border bg-white px-4 text-body-m outline-none focus:border-2 focus:border-iris',
              err ? 'border-2 border-coral' : 'border-line',
            )}
          />
          <span className={cn('flex items-center gap-1.5 text-body-xs', err ? 'text-[#C2410C]' : 'text-muted')}>
            <Icon name={err ? 'x' : 'info'} size={14} />
            {err || 'Enter your exact scorecard percentile.'}
          </span>
        </label>
        <label className="flex flex-col gap-2 text-label-m">
          Admission Category / Quota
          <select
            value={d.category}
            onChange={(e) => setD({ ...d, category: e.target.value })}
            className="h-[52px] rounded-14 border border-line bg-white px-4 text-body-m outline-none focus:border-2 focus:border-iris"
          >
            {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
          </select>
          <span className="flex items-center gap-1.5 text-body-xs text-muted">
            <Icon name="info" size={14} />Applies both seat cutoffs and MahaDBT fee concession rules.
          </span>
        </label>
      </>
    ),
    4: (
      <>
        <h1 className="font-display text-m-h2">Which <span className="font-serif font-normal italic text-iris">branches</span>?</h1>
        <p className="text-body-s text-muted">Pick one or more engineering branches to interleave in discovery.</p>
        <div className="flex flex-wrap gap-2">
          {BRANCH_LIST.map((b) => (
            <Chip key={b} tone="filter" selected={d.branches.includes(b)} onClick={() => toggle('branches', b)}>
              {b}
            </Chip>
          ))}
        </div>
      </>
    ),
    5: (
      <>
        <h1 className="font-display text-m-h2">Preferred <span className="font-serif font-normal italic text-iris">locations</span></h1>
        <p className="text-body-s text-muted">Shortlists and searches will default to these cities.</p>
        <div className="flex flex-wrap gap-2">
          {LOCATIONS.map((b) => (
            <Chip key={b} tone="filter" selected={d.locations.includes(b)} onClick={() => toggle('locations', b)}>
              {b}
            </Chip>
          ))}
        </div>
      </>
    ),
  }[step as 1 | 2 | 3 | 4 | 5];

  return (
    <div className="min-h-screen bg-paper-2 px-4 py-6 sm:py-10">
      <div className="mx-auto flex min-h-[620px] max-w-[640px] flex-col rounded-[28px] border border-line bg-paper shadow-float">
        <div className="flex items-center gap-3 px-6 py-4">
          <IconButton icon="chevron-left" label="Back" onClick={() => (step > 1 ? setStep(step - 1) : nav('/'))} />
          <p className="flex-1 text-center text-label-m text-muted">Step {step} of {TOTAL}</p>
          <button type="button" className="tap text-label-m text-muted hover:text-ink" onClick={() => nav('/app')}>
            Skip
          </button>
        </div>
        <div className="flex gap-1.5 px-6 pt-1">
          {Array.from({ length: TOTAL }, (_, i) => (
            <span key={i} className={cn('h-1.5 flex-1 rounded transition-colors duration-300', i < step ? 'bg-ink' : 'bg-line')} />
          ))}
        </div>
        <AnimatePresence mode="wait">
          <motion.div
            key={step}
            initial={{ opacity: 0, x: 20 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -20 }}
            transition={{ duration: 0.22, ease: ease.out }}
            className="flex flex-1 flex-col gap-4 px-6 pb-6 pt-6"
          >
            {body}
          </motion.div>
        </AnimatePresence>
        <div className="px-6 pb-6">
          <Button variant="dark" full arrow loading={saving} onClick={next}>
            {step === TOTAL ? 'Save & Open Dashboard' : 'Continue'}
          </Button>
        </div>
      </div>
    </div>
  );
}
