import { motion } from 'framer-motion';
import { Link } from 'react-router-dom';
import { Page, TopBar } from '@/components/app/Shell';
import { DocStatusPill, IconButton, ProgressBar } from '@/components/ui/atoms';
import { Icon } from '@/components/ui/Icon';
import { documents, timeline } from '@/data/sample';
import { cn } from '@/lib/cn';

export function Journey() {
  return (
    <Page>
      <header className="flex items-start justify-between pt-3">
        <div><h1 className="font-display text-m-h2">Admission journey</h1><p className="text-body-s text-muted">MHT-CET 2026 · sample timeline</p></div>
        <IconButton icon="info" label="About this timeline" />
      </header>
      <section className="flex flex-col gap-2.5 rounded-lg bg-ink p-[18px] text-paper">
        <p className="font-mono text-mono-s uppercase text-volt">You are here · Stage 3 of 7</p>
        <h2 className="text-h4">CAP Round 1 · Option form</h2>
        <ProgressBar value={3 / 7} theme="dark" />
        <div className="flex flex-col gap-2 rounded-md bg-ink-2 p-3.5">
          <p className="font-mono text-mono-s uppercase text-muted-dark">What to do now</p>
          {['Arrange your 11 shortlisted options in order', 'Upload your leaving certificate (1 pending)'].map((t) => (
            <p key={t} className="flex items-start gap-2 text-body-s"><Icon name="arrow-right" size={14} className="mt-1 shrink-0 text-volt" />{t}</p>
          ))}
        </div>
        <Link to="/app/journey/documents" className="text-label-s text-volt">View document checklist →</Link>
      </section>

      <ol className="rounded-lg bg-white px-4 pt-4">
        {timeline.map((s, i) => (
          <motion.li key={s.title} initial={{ opacity: 0, x: -12 }} whileInView={{ opacity: 1, x: 0 }} viewport={{ once: true }} transition={{ delay: i * 0.05 }} className="flex gap-4">
            <div className="flex w-7 flex-col items-center">
              <span className={cn('flex h-7 w-7 shrink-0 items-center justify-center rounded-full',
                s.state === 'done' && 'bg-mint', s.state === 'current' && 'border-2 border-ink bg-volt', s.state === 'upcoming' && 'border-1.5 border-line bg-paper')}>
                {s.state === 'done' && <Icon name="check" size={14} />}
                {s.state === 'current' && <span className="h-2 w-2 rounded-full bg-ink" />}
              </span>
              {i < timeline.length - 1 && <span className={cn('w-0.5 flex-1', s.state === 'done' ? 'bg-mint' : 'bg-line')} />}
            </div>
            <div className="flex flex-col gap-1 pb-5 pt-0.5">
              <p className={cn('font-mono text-mono-s uppercase', s.state === 'current' ? 'text-iris' : 'text-muted')}>{s.step}</p>
              <h3 className={cn('text-h5', s.state === 'upcoming' && 'text-muted')}>{s.title}</h3>
              <p className="text-body-s text-muted">{s.desc}</p>
            </div>
          </motion.li>
        ))}
      </ol>
    </Page>
  );
}

export function Documents() {
  const ready = documents.filter((d) => d.status === 'done').length;
  const applicable = documents.filter((d) => d.status !== 'notNeeded' && d.status !== 'conditional').length;
  return (
    <>
      <TopBar title="Documents" action={<IconButton icon="upload" label="Upload" />} />
      <Page>
        <p className="text-body-s text-muted">Personalised for OPEN · Maharashtra candidature</p>
        <section className="flex flex-col gap-2.5 rounded-20 bg-white p-4">
          <p><span className="font-display text-m-h1">{ready}/{applicable}</span> <span className="text-body-s text-muted">applicable documents ready</span></p>
          <ProgressBar value={ready / applicable} />
          <div className="flex flex-wrap gap-1.5"><DocStatusPill status="done" /><DocStatusPill status="pending" /><DocStatusPill status="conditional" /><DocStatusPill status="notNeeded" /></div>
        </section>
        {documents.map((d, i) => (
          <motion.div key={d.name} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.04 }} className="flex items-center gap-3 rounded-18 border border-line bg-white p-3.5">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-12 bg-paper"><Icon name="file-check" /></span>
            <span className="flex-1"><span className="block text-label-strong">{d.name}</span><span className="block text-body-xs text-muted">{d.note}</span></span>
            <DocStatusPill status={d.status} />
          </motion.div>
        ))}
      </Page>
    </>
  );
}
