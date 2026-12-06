import { motion } from 'framer-motion';
import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AIAvatar, AITyping, Chip, IconButton, PromptChip, TierBadge } from '@/components/ui/atoms';
import { Icon } from '@/components/ui/Icon';
import { useStudent } from '@/lib/StudentContext';
import { api, normalizeCollegeItem, session, type CollegeItem, type StructuredAnswer } from '@/lib/api';
import { cn } from '@/lib/cn';

type Msg = {
  role: 'user' | 'ai';
  text: string;
  structured?: StructuredAnswer;
  shortlist?: CollegeItem[];
  pdfUrl?: string | null;
};

function renderInlineBold(text: string) {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((p, idx) => {
    if (p.startsWith('**') && p.endsWith('**')) {
      return (
        <strong key={idx} className="font-semibold text-ink">
          {p.slice(2, -2)}
        </strong>
      );
    }
    if (p.startsWith('`') && p.endsWith('`')) {
      return (
        <code key={idx} className="rounded bg-paper-2 px-1.5 py-0.5 font-mono text-[12px] text-ink">
          {p.slice(1, -1)}
        </code>
      );
    }
    return <span key={idx}>{p}</span>;
  });
}

function FormattedAnswer({
  m,
  onFollowUp,
}: {
  m: Msg;
  onFollowUp: (q: string) => void;
}) {
  const s = m.structured;
  const colleges = m.shortlist || [];
  const [showAll, setShowAll] = useState(false);
  const visibleColleges = showAll ? colleges : colleges.slice(0, 5);

  if (!s) {
    const cleanLines = m.text
      .split('\n')
      .map((l) => l.trim())
      .filter((l) => l && l !== '---' && !l.startsWith('|'));

    return (
      <div className="flex flex-col gap-2 text-body-m text-ink">
        {cleanLines.map((line, i) => {
          if (line.startsWith('###')) {
            return (
              <h3 key={i} className="mt-1 text-h5 font-bold text-ink">
                {line.replace(/^#+\s*/, '')}
              </h3>
            );
          }
          if (line.startsWith('- ') || line.startsWith('• ')) {
            return (
              <p key={i} className="flex items-start gap-2 text-body-s">
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-iris" />
                <span>{renderInlineBold(line.replace(/^[-•]\s*/, ''))}</span>
              </p>
            );
          }
          return (
            <p key={i} className="text-body-s leading-relaxed">
              {renderInlineBold(line)}
            </p>
          );
        })}
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-3">
      {/* Header & Summary */}
      <div className="rounded-bubble-ai border border-line bg-white p-4 shadow-card">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <span className="font-mono text-mono-s uppercase text-iris">Neev AI · Verified Format</span>
          {s.profile_applied && (s.profile_applied.percentile != null || s.profile_applied.category) && (
            <div className="flex flex-wrap gap-1">
              {s.profile_applied.percentile != null && (
                <span className="rounded-pill bg-iris-light px-2 py-0.5 text-label-s text-ink">
                  {Number(s.profile_applied.percentile).toFixed(2)}%
                </span>
              )}
              {s.profile_applied.category && (
                <span className="rounded-pill bg-paper-2 px-2 py-0.5 text-label-s text-ink">
                  {s.profile_applied.category}
                </span>
              )}
              {s.profile_applied.location && (
                <span className="rounded-pill bg-paper-2 px-2 py-0.5 text-label-s text-ink">
                  {s.profile_applied.location}
                </span>
              )}
            </div>
          )}
        </div>

        <h3 className="text-h5 font-bold text-ink">{s.title}</h3>
        <p className="mt-1 text-body-s text-muted">{s.summary}</p>

        {/* Tier Summary Strip */}
        {s.tier_summary && s.tier_summary.total > 0 && (
          <div className="mt-3 grid grid-cols-3 gap-2">
            <div className="rounded-12 bg-iris-light/70 px-3 py-2 text-center">
              <p className="font-mono text-mono-s uppercase text-iris">Reach</p>
              <p className="font-display text-h4 text-ink">{s.tier_summary.reach}</p>
            </div>
            <div className="rounded-12 bg-volt/30 px-3 py-2 text-center">
              <p className="font-mono text-mono-s uppercase text-ink">Target</p>
              <p className="font-display text-h4 text-ink">{s.tier_summary.target}</p>
            </div>
            <div className="rounded-12 bg-mint-light px-3 py-2 text-center">
              <p className="font-mono text-mono-s uppercase text-ink">Safety</p>
              <p className="font-display text-h4 text-ink">{s.tier_summary.safety}</p>
            </div>
          </div>
        )}

        {/* Structured Sections (for non-shortlist or explanatory answers) */}
        {colleges.length === 0 && s.sections.length > 0 && (
          <div className="mt-3 flex flex-col gap-3 border-t border-paper-2 pt-3">
            {s.sections.map((sec, idx) => (
              <div key={idx} className="flex flex-col gap-1">
                <p className="font-mono text-mono-s uppercase text-iris">{sec.heading}</p>
                {sec.items.map((it, j) => (
                  <p key={j} className="flex items-start gap-2 text-body-s text-ink">
                    <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-ink/50" />
                    <span>{renderInlineBold(it)}</span>
                  </p>
                ))}
              </div>
            ))}
          </div>
        )}

        {/* Structured College Shortlist Cards */}
        {colleges.length > 0 && (
          <div className="mt-3 overflow-hidden rounded-16 border border-line bg-paper">
            {visibleColleges.map((c, idx) => (
              <Link
                key={`${c.institute_code}-${idx}`}
                to={`/app/colleges/${c.institute_code}`}
                className="flex items-start gap-3 border-b border-line/70 bg-white px-3.5 py-3 transition-colors last:border-0 hover:bg-paper/60"
              >
                <div className="flex flex-col items-start gap-1">
                  <span className="font-mono text-mono-s text-muted">#{idx + 1}</span>
                  <TierBadge tier={c.tier} />
                </div>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-label-strong text-ink">{c.institute_name}</p>
                  <p className="mt-0.5 text-body-xs text-muted">
                    {c.branch} · Code {c.institute_code}
                    {c.choice_code ? ` · CAP ${c.choice_code}` : ''}
                  </p>
                  <div className="mt-1 flex flex-wrap gap-x-3 gap-y-0.5 text-body-xs">
                    <span className="font-semibold text-ink">
                      Cutoff: {c.closing_percentile != null ? `${c.closing_percentile.toFixed(2)}%` : 'N/A'}
                    </span>
                    {c.predicted_cutoff != null && (
                      <span className="text-iris">2026 Pred: ~{c.predicted_cutoff.toFixed(2)}%</span>
                    )}
                    {c.annual_fee != null && (
                      <span className="text-muted">Fee: Rs. {Math.round(c.annual_fee).toLocaleString('en-IN')}/yr</span>
                    )}
                    {c.median_package != null && (
                      <span className="text-muted">Median: Rs. {(c.median_package / 100000).toFixed(2)}L</span>
                    )}
                  </div>
                </div>
                <Icon name="chevron-right" size={16} className="mt-1 shrink-0 text-muted" />
              </Link>
            ))}

            <div className="flex flex-wrap items-center justify-between gap-2 bg-paper px-3.5 py-2.5 text-body-xs">
              <span className="flex items-center gap-1.5 text-muted">
                <Icon name="info" size={14} />
                {s.disclaimer}
              </span>
              <div className="flex items-center gap-3">
                {colleges.length > 5 && (
                  <button
                    type="button"
                    onClick={() => setShowAll((v) => !v)}
                    className="font-semibold text-iris underline"
                  >
                    {showAll ? 'Show top 5' : `Show all ${colleges.length}`}
                  </button>
                )}
                {m.pdfUrl && (
                  <a
                    href={`${api.baseUrl}${m.pdfUrl}`}
                    target="_blank"
                    rel="noreferrer"
                    className="rounded-pill bg-ink px-3 py-1 font-semibold text-paper hover:bg-ink-2"
                  >
                    Download PDF
                  </a>
                )}
              </div>
            </div>
          </div>
        )}

        {/* Follow-up Prompts */}
        {s.follow_ups.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-1.5">
            {s.follow_ups.map((f) => (
              <PromptChip key={f} onClick={() => onFollowUp(f)}>
                {f}
              </PromptChip>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

export default function Chat() {
  const nav = useNavigate();
  const { profile } = useStudent();
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [loadedHistory, setLoadedHistory] = useState(false);
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let off = false;
    api
      .getChatHistory(session.userId)
      .then((res) => {
        if (off) return;
        if (Array.isArray(res.history) && res.history.length > 0) {
          setMsgs(
            res.history.slice(-20).map((h) => ({
              role: h.role === 'user' ? 'user' : 'ai',
              text: h.content,
            })),
          );
        }
      })
      .catch(() => {})
      .finally(() => {
        if (!off) setLoadedHistory(true);
      });
    return () => {
      off = true;
    };
  }, []);

  useEffect(() => {
    end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [msgs, busy]);

  async function send(q: string) {
    const query = q.trim();
    if (!query || busy) return;
    setText('');
    setBusy(true);
    setMsgs((m) => [...m, { role: 'user', text: query }]);
    try {
      const res = await api.chat(query);
      const shortlist = (res.shortlist || []).map((r, i) => normalizeCollegeItem(r, profile.percentile, i));
      setMsgs((m) => [
        ...m,
        {
          role: 'ai',
          text: res.message,
          structured: res.structured_answer,
          shortlist,
          pdfUrl: res.pdf_url,
        },
      ]);
    } catch (e) {
      setMsgs((m) => [
        ...m,
        {
          role: 'ai',
          text:
            e instanceof Error && e.message
              ? `Could not reach the Neev backend (${e.message}). Make sure api_server.py is running on port 8000.`
              : 'Could not reach the Neev backend. Please try again.',
        },
      ]);
    } finally {
      setBusy(false);
    }
  }

  const starterPrompts =
    profile.percentile != null
      ? [
          `Suggest 20 ${profile.branches[0] || 'Computer Engineering'} colleges in ${profile.locations[0] || 'Pune'} for ${profile.percentile.toFixed(2)} percentile ${profile.category}`,
          'Compare COEP vs PICT for Computer Engineering',
          'Explain CAP Round 1 Freeze vs Float rules',
        ]
      : [
          'Suggest Computer Engineering colleges in Pune for 94.5 percentile OPEN',
          'Compare COEP vs PICT for Computer Engineering',
          'Explain CAP Round 1 Freeze vs Float rules',
        ];

  return (
    /* Height sits cleanly ABOVE the persistent downside TabBar on both phone and desktop web */
    <div className="mx-auto flex h-[calc(100dvh-92px)] max-w-[960px] flex-col lg:h-[calc(100dvh-158px)]">
      <header className="flex items-center gap-2.5 border-b border-line/70 px-4 py-2.5">
        <IconButton icon="chevron-left" label="Back" onClick={() => nav('/app')} />
        <AIAvatar />
        <div className="min-w-0 flex-1">
          <h1 className="text-h5">Neev AI Counsellor</h1>
          <p className="truncate text-body-xs text-muted">
            Official DTE CAP · FRA Fees · NIRF Placements · Structured Answers
          </p>
        </div>
        <Link to="/app/profile">
          <Chip tone="context">
            {profile.percentile != null ? `${profile.percentile.toFixed(2)}%` : 'Set Score'} · {profile.category}
          </Chip>
        </Link>
      </header>

      <div className="flex flex-wrap items-center gap-1.5 border-b border-paper-2 bg-paper/70 px-4 py-2">
        <span className="font-mono text-mono-s uppercase text-muted">Context</span>
        <Chip tone="context">{profile.percentile != null ? `${profile.percentile.toFixed(2)} %ile` : 'Score not set'}</Chip>
        <Chip tone="context">{profile.category}</Chip>
        <Chip tone="context">{profile.branches[0] || 'Engineering'}</Chip>
        <Chip tone="context">{profile.locations[0] || profile.district}</Chip>
      </div>

      <div className="flex flex-1 flex-col gap-4 overflow-y-auto px-4 py-4" role="log" aria-live="polite">
        {loadedHistory && msgs.length === 0 && (
          <div className="my-auto flex flex-col items-center gap-4 rounded-20 border border-line bg-white p-6 text-center shadow-card">
            <AIAvatar size={44} />
            <div>
              <h2 className="text-h4 text-ink">Ask Neev anything about MHT-CET &amp; CAP</h2>
              <p className="mt-1 max-w-md text-body-s text-muted">
                Every response follows a verified structured format with Reach/Target/Safety tiers, historical cutoffs, FRA fees, and citations.
              </p>
            </div>
            <div className="flex flex-wrap justify-center gap-2">
              {starterPrompts.map((p) => (
                <PromptChip key={p} onClick={() => send(p)}>
                  {p}
                </PromptChip>
              ))}
            </div>
          </div>
        )}

        {msgs.map((m, i) => (
          <motion.div
            key={i}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            className={cn('flex', m.role === 'user' ? 'justify-end' : 'items-start gap-2.5')}
          >
            {m.role === 'ai' && <AIAvatar />}
            <div className={cn(m.role === 'user' ? 'max-w-[82%] sm:max-w-[70%]' : 'min-w-0 flex-1 max-w-[780px]')}>
              {m.role === 'user' ? (
                <div className="rounded-bubble-user bg-ink px-[18px] py-3 text-body-m text-paper">
                  {m.text}
                </div>
              ) : (
                <FormattedAnswer m={m} onFollowUp={send} />
              )}
            </div>
          </motion.div>
        ))}

        {busy && <AITyping />}
        <div ref={end} />
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          send(text);
        }}
        className="border-t border-line bg-paper px-4 py-3"
      >
        <div className="no-scrollbar mb-2 flex gap-2 overflow-x-auto">
          {starterPrompts.slice(0, 2).map((q) => (
            <PromptChip key={q} onClick={() => send(q)}>
              {q}
            </PromptChip>
          ))}
        </div>
        <div className="flex h-[52px] items-center rounded-pill border border-line bg-white py-1.5 pl-[18px] pr-1.5 focus-within:border-2 focus-within:border-iris">
          <input
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Ask Neev for cutoffs, Pune colleges, COEP vs PICT, fees…"
            aria-label="Message Neev"
            className="min-w-0 flex-1 bg-transparent text-body-m outline-none"
          />
          <button
            type="submit"
            aria-label="Send"
            disabled={busy || !text.trim()}
            className="flex h-10 w-10 items-center justify-center rounded-full bg-volt text-ink disabled:opacity-40"
          >
            <Icon name="send" size={20} />
          </button>
        </div>
      </form>
    </div>
  );
}
