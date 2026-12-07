import { motion } from 'framer-motion';
import { Link } from 'react-router-dom';
import { Page, TopBar } from '@/components/app/Shell';
import { DocStatusPill, ProgressBar } from '@/components/ui/atoms';
import { Icon } from '@/components/ui/Icon';
import { useStudent } from '@/lib/StudentContext';
import { cn } from '@/lib/cn';

const CAP_STAGES = [
  { state: 'done', step: 'STEP 1', title: 'Registration & FC verification', desc: 'Online CAP registration and document scrutiny.' },
  { state: 'done', step: 'STEP 2', title: 'Provisional & final merit list', desc: 'Verify State General Merit Number and category claims.' },
  { state: 'current', step: 'CAP ROUND 1', title: 'Fill your CAP option form', desc: 'Order choices strictly from dream (#1) to safety backups.' },
  { state: 'upcoming', step: 'CAP ROUND 1', title: 'Seat allotment', desc: 'Check Round 1 allotment; Option #1 auto-freezes if allotted.' },
  { state: 'upcoming', step: 'DECIDE', title: 'Freeze, Betterment (Not Freeze), or Float', desc: 'Confirm seat acceptance fees within the CET Cell window.' },
  { state: 'upcoming', step: 'CAP ROUNDS 2–3', title: 'Subsequent rounds', desc: 'Re-order preferences for upward movement in later CAP rounds.' },
] as const;

export function Journey() {
  const { profile, shortlistedCodes, documents } = useStudent();
  const applicable = documents.filter((d) => d.status !== 'notNeeded' && d.status !== 'conditional');
  const pendingDocs = applicable.filter((d) => d.status !== 'done').length;

  return (
    <Page>
      <header className="flex items-start justify-between pt-2">
        <div>
          <h1 className="font-display text-m-h2 lg:text-h2">Admission Journey</h1>
          <p className="text-body-s text-muted">
            {profile.exam} · {profile.category}
            {profile.locations.length ? ` · ${profile.locations.join(', ')}` : ''}
          </p>
        </div>
      </header>

      <div className="grid gap-5 lg:grid-cols-12">
        <section className="flex flex-col gap-3 rounded-lg bg-ink p-6 text-paper lg:col-span-5">
          <p className="font-mono text-mono-s uppercase text-volt">CAP Workflow Tracker</p>
          <h2 className="text-h4">CAP Round 1 · Option Form</h2>
          <ProgressBar value={3 / 6} theme="dark" />
          <div className="flex flex-col gap-2 rounded-md bg-ink-2 p-4">
            <p className="font-mono text-mono-s uppercase text-muted-dark">Action Checklist</p>
            <p className="flex items-start gap-2 text-body-s">
              <Icon name="arrow-right" size={14} className="mt-1 shrink-0 text-volt" />
              {shortlistedCodes.length > 0
                ? `Review order of your ${shortlistedCodes.length} shortlisted colleges`
                : 'Shortlist Reach, Target & Safety colleges in Explorer or Neev AI'}
            </p>
            <p className="flex items-start gap-2 text-body-s">
              <Icon name="arrow-right" size={14} className="mt-1 shrink-0 text-volt" />
              {pendingDocs > 0
                ? `${pendingDocs} required document${pendingDocs === 1 ? '' : 's'} remaining for ${profile.category}`
                : `All ${applicable.length} mandatory documents marked ready!`}
            </p>
          </div>
          <Link to="/app/journey/documents" className="text-label-s text-volt underline">
            Open Document Checklist ({profile.category}) →
          </Link>
        </section>

        <ol className="rounded-lg border border-line bg-white px-5 pt-5 lg:col-span-7">
          {CAP_STAGES.map((s, i) => (
            <motion.li
              key={s.title}
              initial={{ opacity: 0, x: -10 }}
              whileInView={{ opacity: 1, x: 0 }}
              viewport={{ once: true }}
              transition={{ delay: i * 0.04 }}
              className="flex gap-4"
            >
              <div className="flex w-7 flex-col items-center">
                <span
                  className={cn(
                    'flex h-7 w-7 shrink-0 items-center justify-center rounded-full',
                    s.state === 'done' && 'bg-mint',
                    s.state === 'current' && 'border-2 border-ink bg-volt',
                    s.state === 'upcoming' && 'border-1.5 border-line bg-paper',
                  )}
                >
                  {s.state === 'done' && <Icon name="check" size={14} />}
                  {s.state === 'current' && <span className="h-2 w-2 rounded-full bg-ink" />}
                </span>
                {i < CAP_STAGES.length - 1 && (
                  <span className={cn('w-0.5 flex-1', s.state === 'done' ? 'bg-mint' : 'bg-line')} />
                )}
              </div>
              <div className="flex flex-col gap-1 pb-5 pt-0.5">
                <p className={cn('font-mono text-mono-s uppercase', s.state === 'current' ? 'text-iris' : 'text-muted')}>
                  {s.step}
                </p>
                <h3 className={cn('text-h5', s.state === 'upcoming' && 'text-muted')}>{s.title}</h3>
                <p className="text-body-s text-muted">{s.desc}</p>
              </div>
            </motion.li>
          ))}
        </ol>
      </div>
    </Page>
  );
}

export function Documents() {
  const { profile, documents, toggleDoc } = useStudent();
  const applicable = documents.filter((d) => d.status !== 'notNeeded' && d.status !== 'conditional');
  const ready = applicable.filter((d) => d.status === 'done').length;

  return (
    <>
      <TopBar title="CAP Document Checklist" />
      <Page>
        <p className="text-body-s text-muted">
          Tailored for <strong>{profile.category}</strong> · Tap any required document to mark ready.
        </p>
        <section className="flex flex-col gap-2.5 rounded-20 border border-line bg-white p-5">
          <p>
            <span className="font-display text-m-h1">{ready}/{applicable.length}</span>{' '}
            <span className="text-body-s text-muted">mandatory documents marked ready</span>
          </p>
          <ProgressBar value={applicable.length ? ready / applicable.length : 0} />
          <div className="flex flex-wrap gap-1.5">
            <DocStatusPill status="done" />
            <DocStatusPill status="pending" />
            <DocStatusPill status="conditional" />
            <DocStatusPill status="notNeeded" />
          </div>
        </section>

        <div className="grid gap-3 md:grid-cols-2">
          {documents.map((d, i) => (
            <motion.button
              type="button"
              key={d.name}
              onClick={() => d.status !== 'notNeeded' && toggleDoc(d.name)}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.03 }}
              className="flex items-center gap-3 rounded-18 border border-line bg-white p-4 text-left transition-colors hover:border-ink"
            >
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-12 bg-paper">
                <Icon name="file-check" />
              </span>
              <span className="flex-1">
                <span className="block text-label-strong text-ink">{d.name}</span>
                <span className="block text-body-xs text-muted">{d.note}</span>
              </span>
              <DocStatusPill status={d.status} />
            </motion.button>
          ))}
        </div>
      </Page>
    </>
  );
}
