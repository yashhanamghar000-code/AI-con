import { motion } from 'framer-motion';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/Button';
import { Icon } from '@/components/ui/Icon';
import { TierBadge } from '@/components/ui/atoms';
import { colleges, type College } from '@/data/sample';
import { cn } from '@/lib/cn';
import { bouncy } from '@/lib/motion';

export function CollegeCard({ c, onCompare, compact }: { c: College; onCompare?: (id: string) => void; compact?: boolean }) {
  const [saved, setSaved] = useState(false);
  const [listed, setListed] = useState(false);
  const pos = c.lastClosing ? Math.min(100, Math.max(0, ((c.userPercentile - 70) / 30) * 100)) : 0;
  const cut = c.lastClosing ? Math.min(100, Math.max(0, ((c.lastClosing - 70) / 30) * 100)) : 0;

  return (
    <motion.article
      whileHover={{ y: -4 }}
      animate={listed ? { scale: [1, 1.02, 1] } : undefined}
      transition={bouncy}
      className="flex flex-col gap-3.5 rounded-lg border border-line bg-white p-5 shadow-card hover:shadow-float"
    >
      <div className="flex items-center gap-2">
        <TierBadge tier={c.tier} />
        {c.isSample && <span className="rounded-md border border-line px-2 py-1 font-mono text-mono-s uppercase text-muted">Sample</span>}
        <button type="button" aria-label={saved ? 'Remove bookmark' : 'Save college'} aria-pressed={saved} onClick={() => setSaved((s) => !s)} className="tap ml-auto text-ink">
          <Icon name="bookmark" filled={saved} />
        </button>
      </div>
      <Link to={`/app/colleges/${c.id}`} className="text-h4 text-ink hover:underline">{c.name}</Link>
      <p className="flex items-center gap-1.5 text-body-s text-muted"><Icon name="map-pin" size={16} />{c.city} · {c.area}</p>
      <span className="w-fit rounded-pill bg-paper px-3 py-1.5 text-label-s">{c.branch}</span>

      <div className="flex flex-col gap-2.5 rounded-md bg-paper p-3.5">
        <div className="flex justify-between">
          <div>
            <p className="font-mono text-mono-s uppercase text-muted">Last closing %ile</p>
            <p className="font-display text-h3">{c.lastClosing?.toFixed(2) ?? 'Unavailable'}</p>
          </div>
          <div className="text-right">
            <p className="font-mono text-mono-s uppercase text-muted">Your %ile</p>
            <p className="font-display text-h3 text-iris">{c.userPercentile.toFixed(2)}</p>
          </div>
        </div>
        <div className="relative h-1.5 rounded-pill bg-paper-2">
          <motion.div className="h-full rounded-pill bg-ink/90" initial={{ width: 0 }} whileInView={{ width: `${cut}%` }} viewport={{ once: true }} transition={{ duration: 0.8 }} />
          <span className="absolute top-1/2 h-3.5 w-1 -translate-y-1/2 rounded-sm bg-iris" style={{ left: `${pos}%` }} aria-label="Your position" />
        </div>
        <p className="text-body-xs text-muted">{c.context}</p>
      </div>

      {!compact && (
        <p className="flex gap-2 text-body-s"><Icon name="sparkle" size={16} className="mt-0.5 shrink-0 text-iris" />{c.reason}</p>
      )}
      <div className="flex gap-2.5">
        <Button variant="outline" size="M" full onClick={() => onCompare?.(c.id)}>Compare</Button>
        <Button variant={listed ? 'primary' : 'dark'} size="M" full onClick={() => setListed((l) => !l)}>
          {listed ? 'Shortlisted ✓' : 'Shortlist'}
        </Button>
      </div>
    </motion.article>
  );
}

export function CollegeCardMock() {
  return <div className={cn('pointer-events-none')}><CollegeCard c={colleges[1]} compact /></div>;
}
