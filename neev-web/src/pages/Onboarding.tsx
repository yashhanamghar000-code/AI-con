import { AnimatePresence, motion } from 'framer-motion';
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/Button';
import { Chip, IconButton } from '@/components/ui/atoms';
import { Icon } from '@/components/ui/Icon';
import { api, session } from '@/lib/api';
import { cn } from '@/lib/cn';
import { ease } from '@/lib/motion';

const CATEGORIES = ['OPEN', 'OBC', 'SC', 'ST', 'VJ/DT-NT(A)', 'NT(B)', 'NT(C)', 'NT(D)', 'SEBC', 'EWS', 'TFWS', 'PWD', 'Defence', 'Orphan'];

function SelectCard({ title, desc, selected, onClick }: { title: string; desc: string; selected: boolean; onClick: () => void }) {
  return (
    <button type="button" onClick={onClick} aria-pressed={selected} className={cn('flex h-[72px] items-center gap-3 rounded-18 border p-4 text-left transition-colors', selected ? 'border-ink bg-ink text-paper' : 'border-line bg-white')}>
      <span className="flex-1"><span className="block text-label-strong">{title}</span><span className={cn('block text-body-xs', selected ? 'text-muted-dark' : 'text-muted')}>{desc}</span></span>
      <span className={cn('flex h-6 w-6 items-center justify-center rounded-full border', selected ? 'border-volt bg-volt text-ink' : 'border-line')}>{selected && <Icon name="check" size={14} />}</span>
    </button>
  );
}

export default function Onboarding() {
  const nav = useNavigate();
  const [step, setStep] = useState(3);
  const [d, setD] = useState({ role: 'student', exam: 'MHT-CET', percentile: '', category: 'OPEN', branches: ['Computer'], locations: ['Pune'] });
  const [err, setErr] = useState('');
  const TOTAL = 5;
  const toggle = (k: 'branches' | 'locations', v: string) => setD((s) => ({ ...s, [k]: s[k].includes(v) ? s[k].filter((x) => x !== v) : [...s[k], v] }));

  async function next() {
    setErr('');
    if (step === 3) {
      const p = Number(d.percentile);
      if (!d.percentile || Number.isNaN(p) || p < 0 || p > 100) return setErr('Enter a percentile between 0 and 100.');
    }
    if (step < TOTAL) return setStep(step + 1);
    const user = session.user;
    if (user) {
      try {
        await api.saveOnboarding({
          user_id: user.id, current_step: TOTAL, is_confirmed: true,
          academic_info: { exam: d.exam, category: d.category },
          marks_info: { mht_cet_percentile: Number(d.percentile) },
          interests_info: { branches: d.branches, locations: d.locations },
          personal_info: { role: d.role },
        });
      } catch { /* non-blocking: profile can be edited later */ }
    }
    nav('/app');
  }

  const body = {
    1: (
      <>
        <h1 className="font-display text-m-h2">Who’s <span className="font-serif font-normal italic text-iris">planning</span> this?</h1>
        <p className="text-body-s text-muted">Parents get the same cutoffs, in plainer language.</p>
        <SelectCard title="I’m a student" desc="Build my own shortlist" selected={d.role === 'student'} onClick={() => setD({ ...d, role: 'student' })} />
        <SelectCard title="I’m a parent" desc="Understand CAP and decide together" selected={d.role === 'parent'} onClick={() => setD({ ...d, role: 'parent' })} />
      </>
    ),
    2: (
      <>
        <h1 className="font-display text-m-h2">Candidature</h1>
        <p className="text-body-s text-muted">Decides which seat types apply to you.</p>
        <SelectCard title="Maharashtra State" desc="Domicile / state candidate" selected onClick={() => {}} />
        <SelectCard title="Other than Maharashtra" desc="Coming soon" selected={false} onClick={() => {}} />
      </>
    ),
    3: (
      <>
        <h1 className="font-display text-m-h2">How did your <span className="font-serif font-normal italic text-iris">exam</span> go?</h1>
        <p className="text-body-s text-muted">We match this against the right historical cutoffs. Edit anytime.</p>
        <p className="text-label-m">Which exam did you take?</p>
        <SelectCard title="MHT-CET" desc="Maharashtra engineering · supported now" selected={d.exam === 'MHT-CET'} onClick={() => setD({ ...d, exam: 'MHT-CET' })} />
        <SelectCard title="JEE Main" desc="Optional · add it if you also appeared" selected={d.exam === 'JEE'} onClick={() => setD({ ...d, exam: 'JEE' })} />
        <label className="flex flex-col gap-2 text-label-m">MHT-CET percentile
          <input inputMode="decimal" placeholder="e.g. 92.40" value={d.percentile} onChange={(e) => setD({ ...d, percentile: e.target.value })} aria-invalid={!!err} className={cn('h-[52px] rounded-14 border bg-white px-4 text-body-m outline-none focus:border-2 focus:border-iris', err ? 'border-2 border-coral' : 'border-line')} />
          <span className={cn('flex items-center gap-1.5 text-body-xs', err ? 'text-[#C2410C]' : 'text-muted')}><Icon name={err ? 'x' : 'info'} size={14} />{err || 'Enter it exactly as on your scorecard.'}</span>
        </label>
        <label className="flex flex-col gap-2 text-label-m">Category
          <select value={d.category} onChange={(e) => setD({ ...d, category: e.target.value })} className="h-[52px] rounded-14 border border-line bg-white px-4 text-body-m outline-none focus:border-2 focus:border-iris">
            {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
          </select>
          <span className="flex items-center gap-1.5 text-body-xs text-muted"><Icon name="info" size={14} />Changes which seat-type cutoffs apply to you.</span>
        </label>
      </>
    ),
    4: (
      <>
        <h1 className="font-display text-m-h2">Which <span className="font-serif font-normal italic text-iris">branches</span>?</h1>
        <p className="text-body-s text-muted">Pick as many as you like.</p>
        <div className="flex flex-wrap gap-2">{['Computer', 'IT', 'AI & DS', 'E&TC', 'Mechanical', 'Civil', 'Electrical'].map((b) => <Chip key={b} tone="filter" selected={d.branches.includes(b)} onClick={() => toggle('branches', b)}>{b}</Chip>)}</div>
      </>
    ),
    5: (
      <>
        <h1 className="font-display text-m-h2">Where are you <span className="font-serif font-normal italic text-iris">okay</span> studying?</h1>
        <p className="text-body-s text-muted">We’ll keep these in every shortlist.</p>
        <div className="flex flex-wrap gap-2">{['Pune', 'Pimpri-Chinchwad', 'Mumbai', 'Nashik', 'Nagpur', 'Anywhere in Maharashtra'].map((b) => <Chip key={b} tone="filter" selected={d.locations.includes(b)} onClick={() => toggle('locations', b)}>{b}</Chip>)}</div>
      </>
    ),
  }[step as 1 | 2 | 3 | 4 | 5];

  return (
    <div className="min-h-screen bg-paper-2 lg:py-6">
      <div className="mx-auto flex min-h-screen max-w-app flex-col bg-paper lg:min-h-[calc(100vh-48px)] lg:rounded-[32px] lg:shadow-float">
        <div className="flex items-center gap-3 px-4 py-3">
          <IconButton icon="chevron-left" label="Back" onClick={() => (step > 1 ? setStep(step - 1) : nav('/'))} />
          <p className="flex-1 text-center text-label-m text-muted">Step {step} of {TOTAL}</p>
          <button className="tap text-label-m text-muted" onClick={() => nav('/app')}>Skip</button>
        </div>
        <div className="flex gap-1.5 px-4 pt-1">{Array.from({ length: TOTAL }, (_, i) => <span key={i} className={cn('h-1 flex-1 rounded transition-colors duration-300', i < step ? 'bg-ink' : 'bg-line')} />)}</div>
        <AnimatePresence mode="wait">
          <motion.div key={step} initial={{ opacity: 0, x: 24 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -24 }} transition={{ duration: 0.25, ease: ease.out }} className="flex flex-1 flex-col gap-4 px-4 pb-6 pt-5">
            {body}
          </motion.div>
        </AnimatePresence>
        <div className="px-4 pb-[calc(24px+env(safe-area-inset-bottom))]"><Button variant="dark" full arrow onClick={next}>{step === TOTAL ? 'Finish' : 'Continue'}</Button></div>
      </div>
    </div>
  );
}
