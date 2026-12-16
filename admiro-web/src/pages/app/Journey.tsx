import { DocumentChecker } from '@/pages/app/Tools';
import { motion } from 'framer-motion';
import { Link } from 'react-router-dom';
import { Page, TopBar } from '@/components/app/Shell';
import { useLanguage, type StringKey } from '@/lib/i18n';
import { capStatusKey } from '@/lib/strings';
import { DocStatusPill, ProgressBar } from '@/components/ui/atoms';
import { Icon } from '@/components/ui/Icon';
import { useEffect, useState } from 'react';
import { api, session, type JourneyFeed } from '@/lib/api';
import { useStudent } from '@/lib/StudentContext';
import { cn } from '@/lib/cn';

/** Generic, undated CAP process outline. This is guidance, NOT a live status or schedule. */
const PROCESS_OUTLINE = [
  { key: 'registration', title: 'Registration & document verification', desc: 'Online CAP registration and document scrutiny.' },
  { key: 'merit_list', title: 'Provisional & final merit list', desc: 'Verify your merit number and category claims.' },
  { key: 'option_form', title: 'Fill the CAP option form', desc: 'Order choices from most wanted to safest.' },
  { key: 'allotment', title: 'Seat allotment', desc: 'Check the allotment result for each CAP round.' },
  { key: 'reporting', title: 'Accept / report to the college', desc: 'Respond within the window stated in the allotment.' },
] as const;

const fmtDate = (d: string | null) => (d ? new Date(`${d}T00:00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) : null);

export function Journey() {
  const { profile, shortlistedCodes, documents } = useStudent();
  const { t } = useLanguage();
  const statusLabel = (st: string) => {
    const k = capStatusKey(st);
    return k ? t(k) : st;
  };
  const applicable = documents.filter((d) => d.status !== 'notNeeded' && d.status !== 'conditional');
  const pendingDocs = applicable.filter((d) => d.status !== 'done').length;
  const [feed, setFeed] = useState<JourneyFeed | null>(null);
  const [feedError, setFeedError] = useState(false);
  const [progress, setProgress] = useState<Record<string, boolean>>({});
  useEffect(() => {
    api.journeyEvents().then(setFeed).catch(() => setFeedError(true));
    if (session.user) api.journeyChecklist().then(setProgress).catch(() => undefined);
  }, []);
  const toggleStep = (key: string, done: boolean) => {
    setProgress((p) => ({ ...p, [key]: done }));
    api.setJourneyChecklist(key, done).catch(() => setProgress((p) => ({ ...p, [key]: !done })));
  };
  const doneCount = PROCESS_OUTLINE.filter((st) => progress[st.key]).length;

  return (
    <Page>
      <header className="flex items-start justify-between pt-2">
        <div>
          <h1 className="font-display text-m-h2 lg:text-h2">{t('journey.title')}</h1>
          <p className="text-body-s text-muted">
            {profile.exam} · {profile.category}
            {profile.locations.length ? ` · ${profile.locations.join(', ')}` : ''}
          </p>
        </div>
      </header>

      <div className="grid gap-5 lg:grid-cols-12">
        <section className="flex flex-col gap-3 rounded-lg bg-ink p-6 text-paper lg:col-span-5">
          <p className="font-mono text-mono-s uppercase text-volt">{t('journey.checklist')}</p>
          <h2 className="text-h4">{t('journey.progress')}</h2>
          <ProgressBar value={doneCount / PROCESS_OUTLINE.length} theme="dark" />
          <p className="text-body-xs text-muted-dark">{doneCount}/{PROCESS_OUTLINE.length} steps you marked complete</p>
          <div className="flex flex-col gap-2 rounded-md bg-ink-2 p-4">
            <p className="font-mono text-mono-s uppercase text-muted-dark">Action Checklist</p>
            <p className="flex items-start gap-2 text-body-s">
              <Icon name="arrow-right" size={14} className="mt-1 shrink-0 text-volt" />
              {shortlistedCodes.length > 0
                ? t('journey.shortlisted', { n: shortlistedCodes.length })
                : t('journey.shortlistHint')}
            </p>
            <p className="flex items-start gap-2 text-body-s">
              <Icon name="arrow-right" size={14} className="mt-1 shrink-0 text-volt" />
              {pendingDocs > 0
                ? t('journey.pending', { n: pendingDocs, cat: profile.category })
                : t('journey.allReady', { n: applicable.length })}
            </p>
          </div>
          <Link to="/app/journey/documents" className="text-label-s text-volt underline">
            Open Document Checklist ({profile.category}) →
          </Link>
        </section>

        <section className="flex flex-col gap-4 lg:col-span-7">
          <div
            className={cn(
              'rounded-lg border p-4 text-body-s',
              feed?.verification.state === 'verified' ? 'border-mint bg-mint-light' : 'border-line bg-coral-light',
            )}
            role="status"
          >
            <p className="font-mono text-mono-s uppercase text-muted">{t('journey.official')}</p>
            <p>{feedError ? t('journey.failed') : feed?.verification.message ?? t('journey.checking')}</p>
            {feed && <p className="text-body-xs text-muted">{feed.source_policy}</p>}
          </div>

          {feed && feed.events.length > 0 && (
            <ol className="rounded-lg border border-line bg-white px-5 pt-5" aria-label="Official CAP events">
              {feed.events.map((e) => (
                <li key={e.event_id} className="flex flex-col gap-1 border-b border-paper-2 pb-4 pt-0.5 last:border-0">
                  <p className="font-mono text-mono-s uppercase text-muted">
                    {e.event_type.replace('_', ' ')} · {statusLabel(e.status)}
                    {e.revision > 1 ? ` · ${t('journey.revised', { n: e.revision })}` : ''}
                  </p>
                  <h3 className="text-h5">{e.title}</h3>
                  <p className="text-body-s text-ink">
                    {e.date_known
                      ? [fmtDate(e.scheduled_start), fmtDate(e.scheduled_end)].filter(Boolean).join(' → ') || fmtDate(e.actual_date)
                      : t('journey.noDate')}
                  </p>
                  <p className="text-body-xs text-muted">
                    <a href={e.source_url} target="_blank" rel="noreferrer" className="underline">Official source</a>
                    {' · '}{t('journey.verified', { date: new Date(e.last_verified_at).toLocaleString('en-IN') })}
                  </p>
                </li>
              ))}
            </ol>
          )}

          <div className="rounded-lg border border-line bg-white p-5">
            <p className="font-mono text-mono-s uppercase text-muted">Your checklist · process outline (not dated)</p>
            <ul className="mt-2 flex flex-col gap-2">
              {PROCESS_OUTLINE.map((st) => (
                <li key={st.key} className="flex items-start gap-3">
                  <input
                    id={`step-${st.key}`}
                    type="checkbox"
                    className="mt-1 h-4 w-4"
                    checked={!!progress[st.key]}
                    disabled={!session.user}
                    onChange={(ev) => toggleStep(st.key, ev.target.checked)}
                  />
                  <label htmlFor={`step-${st.key}`} className="flex flex-col">
                    <span className="text-label-strong text-ink">{st.title}</span>
                    <span className="text-body-xs text-muted">{st.desc}</span>
                  </label>
                </li>
              ))}
            </ul>
            {!session.user && <p className="mt-2 text-body-xs text-muted">Log in to save your progress.</p>}
          </div>
        </section>
      </div>
    </Page>
  );
}

export function Documents() {
  const { profile, documents, toggleDoc } = useStudent();
  const applicable = documents.filter((d) => d.status !== 'notNeeded' && d.status !== 'conditional');
  const ready = applicable.filter((d) => d.status === 'done').length;
  const { t } = useLanguage();

  return (
    <>
      <TopBar title={t('screen.documents')} />
      <Page>
        <p className="text-body-s text-muted">{t('docs.sub', { cat: profile.category })}</p>
        <section className="flex flex-col gap-2.5 rounded-20 border border-line bg-white p-5">
          <p>
            <span className="font-display text-m-h1">{t('docs.ready', { a: ready, b: applicable.length })}</span>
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
                <span className="block text-label-strong text-ink">{t(`doc.${d.id}` as StringKey)}</span>
                <span className="block text-body-xs text-muted">{t(d.noteKey as StringKey, { cat: profile.category })}</span>
              </span>
              <DocStatusPill status={d.status} />
            </motion.button>
          ))}
        </div>
        <DocumentChecker />
      </Page>
    </>
  );
}
