import { motion } from 'framer-motion';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { AIAvatar, AITyping, Chip, IconButton, PromptChip, TierBadge } from '@/components/ui/atoms';
import { ChatToolCard } from '@/components/app/ChatToolCard';
import { Icon } from '@/components/ui/Icon';
import { useStudent } from '@/lib/StudentContext';
import { useAppConfig } from '@/lib/appConfig';
import { api, normalizeCollegeItem, session, type CollegeItem, type StructuredAnswer, type UploadedDoc } from '@/lib/api';
import type { Lang } from '@/lib/strings';
import { cn } from '@/lib/cn';
import { LanguageSwitcher, useLanguage } from '@/lib/i18n';
import { speak, stopSpeaking, ttsSupported, useVoiceInput } from '@/lib/voice';

const PDF_MAX_BYTES = 10 * 1024 * 1024;
const DOC_RE = /\.(pdf|jpe?g|png|webp)$/i;
const DOC_TYPES = ['application/pdf', 'image/jpeg', 'image/png', 'image/webp'];

/** What we read aloud: title, summary and the first few colleges or points. */
function spokenText(m: Msg): string {
  const s = m.structured;
  if (!s) return m.text.replace(/[#*`|]/g, ' ');
  const parts = [s.title, s.summary];
  if (m.shortlist?.length) parts.push(...m.shortlist.slice(0, 3).map((c, i) => `${i + 1}. ${c.institute_name}, ${c.branch}.`));
  else for (const sec of s.sections.slice(0, 2)) parts.push(sec.heading, ...sec.items.slice(0, 3));
  return parts.filter(Boolean).join('. ').replace(/\*\*/g, '');
}

type Msg = {
  role: 'user' | 'ai';
  text: string;
  structured?: StructuredAnswer;
  shortlist?: CollegeItem[];
  pdfUrl?: string | null;
  attachment?: string | null;
  /** Streaming progress text while the answer is being built. */
  status?: string;
  pending?: boolean;
  cached?: boolean;
};

/** Thumbs up / down under an answer. Thumbs-down answers show up on the admin panel's Chat quality page. */
function AnswerFeedback({ question, answer }: { question: string; answer: string }) {
  const { t, lang } = useLanguage();
  const [sent, setSent] = useState<1 | -1 | null>(null);
  const rate = (rating: 1 | -1) => {
    if (sent) return;
    setSent(rating);
    api.chatFeedback({ rating, query: question.slice(0, 1000), answer: answer.slice(0, 4000), language: lang }).catch(() => setSent(null));
  };
  return (
    <div className="mt-1.5 flex items-center gap-1 text-body-xs text-muted">
      {sent ? (
        <span>{t('chat.feedbackThanks')}</span>
      ) : (
        <>
          <button type="button" onClick={() => rate(1)} aria-label={t('chat.helpful')} title={t('chat.helpful')} className="rounded-pill px-2 py-1 hover:bg-paper-2">👍</button>
          <button type="button" onClick={() => rate(-1)} aria-label={t('chat.notHelpful')} title={t('chat.notHelpful')} className="rounded-pill px-2 py-1 hover:bg-paper-2">👎</button>
        </>
      )}
    </div>
  );
}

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

function SpeakButton({ m, speaking, onToggle }: { m: Msg; speaking: boolean; onToggle: () => void }) {
  const { t } = useLanguage();
  if (!ttsSupported()) return null;
  return (
    <button
      type="button"
      onClick={onToggle}
      aria-pressed={speaking}
      aria-label={speaking ? t('chat.stopSpeaking') : t('chat.speak')}
      title={speaking ? t('chat.stopSpeaking') : t('chat.speak')}
      className={cn(
        'inline-flex h-7 items-center gap-1 rounded-pill border px-2 text-label-s',
        speaking ? 'border-ink bg-ink text-paper' : 'border-line bg-white text-ink hover:border-ink',
      )}
    >
      <Icon name={speaking ? 'stop' : 'volume'} size={13} />
      <span className="hidden sm:inline">{speaking ? t('chat.stopSpeaking') : t('chat.speak')}</span>
    </button>
  );
}

const STEP_RE = /^(\d{1,2})[.)]\s+(.*)$/;
const LABEL_RE = /^([^:*`]{2,32}):\s+(.+)$/;
const SECTION_LIMIT = 6;

/** One answer line: "1. Step" gets a numbered circle, "Label: value" gets a bold label, else a bullet. */
function AnswerItem({ text }: { text: string }) {
  const step = text.match(STEP_RE);
  if (step) {
    return (
      <li className="flex items-start gap-2.5 text-body-s leading-relaxed text-ink">
        <span className="mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full bg-iris text-[11px] font-bold text-paper">
          {step[1]}
        </span>
        <span>{renderInlineBold(step[2])}</span>
      </li>
    );
  }
  const label = text.match(LABEL_RE);
  return (
    <li className="flex items-start gap-2.5 text-body-s leading-relaxed text-ink">
      <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-volt ring-2 ring-volt/30" />
      {label ? (
        <span>
          <strong className="font-semibold text-ink">{label[1]}:</strong> {renderInlineBold(label[2])}
        </span>
      ) : (
        <span>{renderInlineBold(text)}</span>
      )}
    </li>
  );
}

function AnswerSection({ heading, items }: { heading: string; items: string[] }) {
  const { t } = useLanguage();
  const [open, setOpen] = useState(false);
  // Numbered steps are read in order, so never hide part of a process.
  const isSteps = items.some((x) => STEP_RE.test(x.replace(/\*\*/g, '')));
  const shown = open || isSteps ? items : items.slice(0, SECTION_LIMIT);
  const hidden = isSteps ? 0 : items.length - SECTION_LIMIT;
  return (
    <section className="rounded-12 border border-line/70 bg-paper/60 p-3">
      <h4 className="mb-2 flex items-center gap-2 text-label-strong text-ink">
        <span className="h-4 w-1 rounded-full bg-iris" />
        {heading}
      </h4>
      <ul className="flex flex-col gap-1.5">
        {shown.map((it, j) => (
          <AnswerItem key={j} text={it} />
        ))}
      </ul>
      {hidden > 0 && (
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          aria-expanded={open}
          className="mt-2 text-body-xs font-semibold text-iris underline-offset-2 hover:underline"
        >
          {open ? t('chat.showLess') : t('chat.showMore', { n: hidden })}
        </button>
      )}
    </section>
  );
}

function FormattedAnswer({
  m,
  onFollowUp,
  speaking,
  onSpeak,
}: {
  m: Msg;
  onFollowUp: (q: string) => void;
  speaking: boolean;
  onSpeak: () => void;
}) {
  const s = m.structured;
  const { t, tierLabel, lang } = useLanguage();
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
        {m.pending && m.status && (
          <p className="flex items-center gap-2 text-body-s text-muted">
            <span className="h-2 w-2 animate-pulse rounded-full bg-iris" />
            {m.status}
          </p>
        )}
        {cleanLines.length > 0 && !m.pending && (
          <span className="self-start">
            <SpeakButton m={m} speaking={speaking} onToggle={onSpeak} />
          </span>
        )}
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
          <span className="flex items-center gap-2">
            <span className="font-mono text-mono-s uppercase text-iris">Admiro · {t('chat.verified')}</span>
            {m.cached && <span className="rounded-pill bg-volt/40 px-2 py-0.5 text-label-s text-ink">⚡ {t('chat.cached')}</span>}
            {!m.pending && <SpeakButton m={m} speaking={speaking} onToggle={onSpeak} />}
          </span>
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

        {s.grounded_on_pdf && s.document && (
          <span className="mb-2 inline-flex max-w-full items-center gap-1.5 rounded-pill bg-volt/30 px-2.5 py-1 text-label-s font-semibold text-ink">
            <Icon name="paperclip" size={13} />
            <span className="truncate">{s.document.filename}</span>
          </span>
        )}
        <h3 className="text-h5 font-bold text-ink">{s.title}</h3>
        {!!s.summary && (
          <div className="mt-2 rounded-12 border-l-4 border-volt bg-volt/15 px-3 py-2">
            <p className="font-mono text-mono-s uppercase text-ink/70">{t('chat.inShort')}</p>
            <p className="mt-0.5 text-body-m leading-relaxed text-ink">{renderInlineBold(s.summary)}</p>
          </div>
        )}

        {/* Tier Summary Strip */}
        {s.tier_summary && s.tier_summary.total > 0 && (
          <div className="mt-3 grid grid-cols-3 gap-2">
            <div className="rounded-12 bg-iris-light/70 px-3 py-2 text-center">
              <p className="truncate font-mono text-mono-s uppercase text-iris">{tierLabel('reach')}</p>
              <p className="font-display text-h4 text-ink">{s.tier_summary.reach}</p>
            </div>
            <div className="rounded-12 bg-volt/30 px-3 py-2 text-center">
              <p className="truncate font-mono text-mono-s uppercase text-ink">{tierLabel('match')}</p>
              <p className="font-display text-h4 text-ink">{s.tier_summary.target}</p>
            </div>
            <div className="rounded-12 bg-mint-light px-3 py-2 text-center">
              <p className="truncate font-mono text-mono-s uppercase text-ink">{tierLabel('safe')}</p>
              <p className="font-display text-h4 text-ink">{s.tier_summary.safety}</p>
            </div>
          </div>
        )}

        {/* Structured Sections (for non-shortlist or explanatory answers) */}
        {s.tool && <ChatToolCard tool={s.tool} />}

        {!s.tool?.data && (colleges.length === 0 || s.grounded_on_pdf) && s.sections.length > 0 && (
          <div className="mt-3 flex flex-col gap-2.5">
            {s.sections.map((sec, idx) => (
              <AnswerSection key={idx} heading={sec.heading} items={sec.items} />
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
                    {c.branch} · {c.institute_code}
                    {c.choice_code ? ` · CAP ${c.choice_code}` : ''}
                  </p>
                  <div className="mt-1 flex flex-wrap gap-x-3 gap-y-0.5 text-body-xs">
                    <span className="font-semibold text-ink">
                      {t('chat.cutoff')}: {c.closing_percentile != null ? `${c.closing_percentile.toFixed(2)}%` : 'N/A'}
                    </span>
                    {c.predicted_cutoff != null && (
                      <span className="text-iris">{t('chat.predicted')}: ~{c.predicted_cutoff.toFixed(2)}%</span>
                    )}
                    {c.annual_fee != null && (
                      <span className="text-muted">₹{Math.round(c.annual_fee).toLocaleString('en-IN')}/yr</span>
                    )}
                    {c.median_package != null && (
                      <span className="text-muted">₹{(c.median_package / 100000).toFixed(2)}L</span>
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
                    {showAll ? 'Top 5' : `${colleges.length} ↓`}
                  </button>
                )}
                {m.pdfUrl && (
                  <button
                    type="button"
                    onClick={() => {
                      const u = m.pdfUrl as string;
                      api.downloadPdf(`${u}${u.includes('?') ? '&' : '?'}language=${lang}`).catch(() => {});
                    }}
                    className="rounded-pill bg-ink px-3 py-1 font-semibold text-paper hover:bg-ink-2"
                  >
                    {t('chat.download')}
                  </button>
                )}
              </div>
            </div>
          </div>
        )}

        {colleges.length === 0 && <p className="mt-3 text-body-xs text-muted">{s.disclaimer}</p>}
        {!!s.translation_note && <p className="mt-1 text-body-xs italic text-muted">{s.translation_note}</p>}

        {s.citations?.length > 0 && (
          <details className="group mt-3 border-t border-paper-2 pt-2">
            <summary className="flex cursor-pointer list-none items-center gap-1.5 font-mono text-mono-s uppercase text-muted">
              <Icon name="chevron-right" size={12} className="transition-transform group-open:rotate-90" />
              {t('chat.sources')} ({s.citations.length})
            </summary>
            <ul className="mt-1 flex flex-col gap-0.5">
              {s.citations.slice(0, 5).map((c) => (
                <li key={c} className="truncate text-body-xs text-muted">• {c}</li>
              ))}
            </ul>
          </details>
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
  const { feature } = useAppConfig();
  const nav = useNavigate();
  const location = useLocation();
  const { profile, updateProfile } = useStudent();
  const { t, lang } = useLanguage();
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [voiceMode, setVoiceMode] = useState(false);
  const [speakingIdx, setSpeakingIdx] = useState<number | null>(null);
  const [autofill, setAutofill] = useState<'none' | 'offer' | 'done'>('none');
  const voiceModeRef = useRef(voiceMode);
  voiceModeRef.current = voiceMode;
  const sendRef = useRef<(q: string) => void>(() => {});
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [feasibilityFilter, setFeasibilityFilter] = useState<'all' | 'match_safe' | 'match_only' | 'safe_only'>('all');
  const [loadedHistory, setLoadedHistory] = useState(false);
  const [doc, setDoc] = useState<UploadedDoc | null>(null);
  const [uploading, setUploading] = useState(false);
  const [notice, setNotice] = useState('');
  const end = useRef<HTMLDivElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const voice = useVoiceInput(
    lang,
    (spoken) => {
      // Voice mode: the transcript is sent straight away and the answer is read aloud.
      if (voiceModeRef.current) sendRef.current(spoken);
      else setText((cur) => (cur.trim() ? `${cur.trim()} ${spoken}` : spoken));
    },
    (kind, detail) => setNotice(kind === 'denied' ? t('chat.micDenied') : kind === 'unavailable' ? t('chat.micUnavailable') : detail || t('chat.micUnavailable')),
  );

  useEffect(() => {
    let off = false;
    // History belongs to an account: never call it without a token.
    if (!session.token) {
      setLoadedHistory(true);
      return;
    }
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

  const loadSuggestions = useCallback(() => {
    api
      .suggestions(lang)
      .then((r) => setSuggestions(r.suggestions || []))
      .catch(() => setSuggestions([]));
  }, [lang]);
  useEffect(loadSuggestions, [loadSuggestions, profile.percentile, profile.category]);

  // Stop reading aloud when leaving the chat.
  useEffect(() => () => stopSpeaking(), []);

  // A prompt handed over from another screen (e.g. aptitude result → colleges for a branch).
  const handedOver = useRef(false);
  useEffect(() => {
    const prompt = (location.state as { prompt?: string } | null)?.prompt;
    if (prompt && !handedOver.current && loadedHistory) {
      handedOver.current = true;
      nav(location.pathname, { replace: true, state: null });
      sendRef.current(prompt);
    }
  }, [location.state, location.pathname, loadedHistory, nav]);

  const toggleSpeak = (idx: number, m: Msg) => {
    if (speakingIdx === idx) {
      stopSpeaking();
      setSpeakingIdx(null);
      return;
    }
    if (speak(spokenText(m), lang as Lang, () => setSpeakingIdx((cur) => (cur === idx ? null : cur)))) setSpeakingIdx(idx);
    else setNotice(t('chat.ttsUnavailable'));
  };

  async function onFile(file: File | undefined) {
    if (fileRef.current) fileRef.current.value = '';
    if (!file) return;
    setNotice('');
    if (!DOC_TYPES.includes(file.type) && !DOC_RE.test(file.name)) {
      setNotice(t('chat.pdfOrPhoto'));
      return;
    }
    if (file.size > PDF_MAX_BYTES) {
      setNotice(t('chat.pdfTooBig'));
      return;
    }
    setUploading(true);
    const previous = doc;
    try {
      const res = await api.uploadPdf(file);
      setDoc(res.document);
      const sug = res.document.profile_suggestion;
      const differs =
        !!sug &&
        ((sug.percentile != null && sug.percentile !== profile.percentile) ||
          (!!sug.category && sug.category.toUpperCase() !== (profile.category || '').toUpperCase()));
      setAutofill(differs ? 'offer' : 'none');
      if (previous && previous.doc_id !== res.document.doc_id) api.deleteDocument(previous.doc_id).catch(() => {});
    } catch (e) {
      setNotice(e instanceof Error ? e.message : String(e));
    } finally {
      setUploading(false);
    }
  }

  function removeDoc() {
    if (doc) api.deleteDocument(doc.doc_id).catch(() => {});
    setDoc(null);
    setAutofill('none');
  }

  async function applyAutofill() {
    const sug = doc?.profile_suggestion;
    if (!sug) return;
    const patch: { percentile?: number; category?: string; name?: string } = {};
    if (sug.percentile != null) patch.percentile = sug.percentile;
    if (sug.category) patch.category = sug.category.toUpperCase();
    if (sug.name && !profile.name) patch.name = sug.name;
    await updateProfile(patch);
    setAutofill('done');
    loadSuggestions();
  }

  async function send(q: string) {
    const query = q.trim();
    if (!query || busy) return;
    stopSpeaking();
    setSpeakingIdx(null);
    setText('');
    setNotice('');
    setBusy(true);
    const aiIndex = msgs.length + 1;
    setMsgs((m) => [
      ...m,
      { role: 'user', text: query, attachment: doc?.filename ?? null },
      { role: 'ai', text: '', pending: true, status: t('chat.status.received') },
    ]);
    const patchAi = (fn: (cur: Msg) => Msg) =>
      setMsgs((m) => m.map((x, i) => (i === aiIndex ? fn(x) : x)));
    try {
      const res = await api.chatStream(query, { language: lang, uploadedDocId: doc?.doc_id, feasibilityFilter }, (e) => {
        if (e.event === 'status') {
          patchAi((cur) => ({ ...cur, status: e.data.stage === 'received' ? t('chat.status.received') : t('chat.status.working') }));
        } else if (e.event === 'meta') {
          // Header first, then each section appears as it arrives.
          patchAi((cur) => ({ ...cur, structured: { ...(e.data as unknown as StructuredAnswer), sections: [] }, cached: !!e.data.cached }));
        } else if (e.event === 'section') {
          patchAi((cur) =>
            cur.structured
              ? { ...cur, structured: { ...cur.structured, sections: [...cur.structured.sections, e.data.section as StructuredAnswer['sections'][number]] } }
              : cur,
          );
        }
      });
      const shortlist = (res.shortlist || []).map((r, i) => normalizeCollegeItem(r, profile.percentile, i));
      const final: Msg = {
        role: 'ai',
        text: res.message,
        structured: res.structured_answer,
        shortlist,
        pdfUrl: res.pdf_url,
        cached: !!(res as { cached?: boolean }).cached,
      };
      patchAi(() => final);
      if (voiceModeRef.current && speak(spokenText(final), lang as Lang, () => setSpeakingIdx((cur) => (cur === aiIndex ? null : cur)))) {
        setSpeakingIdx(aiIndex);
      }
      loadSuggestions();
    } catch (e) {
      patchAi(() => ({ role: 'ai', text: `${t('chat.error')} ${e instanceof Error ? e.message : ''}`.trim() }));
    } finally {
      setBusy(false);
    }
  }
  sendRef.current = send;

  const starterPrompts = suggestions.length ? suggestions.slice(0, 4) : [t('chat.s1'), t('chat.s2'), t('chat.s3')];
  const listening = voice.state === 'listening';

  return (
    /* Height sits cleanly ABOVE the persistent bottom TabBar on both phone and desktop web */
    <div className="mx-auto flex h-[calc(100dvh-92px)] max-w-[960px] flex-col lg:h-[calc(100dvh-158px)]">
      <header className="flex items-center gap-2.5 border-b border-line/70 px-4 py-2.5">
        <IconButton icon="chevron-left" label="Back" onClick={() => nav('/app')} />
        <AIAvatar />
        <div className="min-w-0 flex-1">
          <h1 className="text-h5">{t('chat.title')}</h1>
          <p className="truncate text-body-xs text-muted">{t('chat.sub')}</p>
        </div>
        <button
          type="button"
          onClick={() => {
            const next = !voiceMode;
            setVoiceMode(next);
            if (!next) {
              stopSpeaking();
              setSpeakingIdx(null);
            } else if (!ttsSupported()) setNotice(t('chat.ttsUnavailable'));
          }}
          aria-pressed={voiceMode}
          title={t('chat.voiceMode')}
          className={cn(
            'inline-flex h-9 items-center gap-1.5 rounded-pill border px-3 text-label-s',
            voiceMode ? 'border-ink bg-ink text-paper' : 'border-line bg-white text-ink hover:border-ink',
          )}
        >
          <Icon name="volume" size={15} />
          <span className="hidden sm:inline">{t('chat.voiceMode')}</span>
        </button>
        <LanguageSwitcher className="hidden xs:inline-flex" />
      </header>
      {voiceMode && <p className="border-b border-paper-2 bg-volt/20 px-4 py-1.5 text-body-xs text-ink">{t('chat.voiceModeOn')}</p>}

      <div className="flex flex-wrap items-center gap-1.5 border-b border-paper-2 bg-paper/70 px-4 py-2">
        <LanguageSwitcher className="xs:hidden" />
        <Link to="/app/profile">
          <Chip tone="context">
            {profile.percentile != null ? `${profile.percentile.toFixed(2)}%` : t('home.setupScore')} · {profile.category}
          </Chip>
        </Link>
        {profile.branches[0] && <Chip tone="context">{profile.branches[0]}</Chip>}
        {(profile.locations[0] || profile.district) && <Chip tone="context">{profile.locations[0] || profile.district}</Chip>}
      </div>

      <div className="flex flex-1 flex-col gap-4 overflow-y-auto px-4 py-4" role="log" aria-live="polite">
        {loadedHistory && msgs.length === 0 && (
          <div className="my-auto flex flex-col items-center gap-4 rounded-20 border border-line bg-white p-6 text-center shadow-card">
            <AIAvatar size={44} />
            <div>
              <h2 className="text-h4 text-ink">{t('chat.emptyTitle')}</h2>
              <p className="mt-1 max-w-md text-body-s text-muted">{t('chat.emptyBody')}</p>
            </div>
            {suggestions.length > 0 && <p className="font-mono text-mono-s uppercase text-muted">{t('chat.suggested')}</p>}
            <div className="flex flex-wrap justify-center gap-2">
              {starterPrompts.map((p) => (
                <PromptChip key={p} onClick={() => send(p)}>
                  {p}
                </PromptChip>
              ))}
            </div>
          </div>
        )}

        {msgs.map((m, i) => (m.pending && !m.structured ? null : (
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
                  {m.attachment && <p className="mb-1 text-label-s font-semibold text-volt">📄 {m.attachment}</p>}
                  {m.text}
                </div>
              ) : (
                <>
                  <FormattedAnswer m={m} onFollowUp={send} speaking={speakingIdx === i} onSpeak={() => toggleSpeak(i, m)} />
                  {!m.pending && m.text && session.token && (
                    <AnswerFeedback question={msgs[i - 1]?.role === 'user' ? msgs[i - 1].text : ''} answer={m.text} />
                  )}
                </>
              )}
            </div>
          </motion.div>
        )))}

        {busy && !msgs[msgs.length - 1]?.structured && msgs[msgs.length - 1]?.pending && (
          <div className="flex items-center gap-2">
            <AITyping />
            <span className="text-body-xs text-muted">{msgs[msgs.length - 1]?.status}</span>
          </div>
        )}
        <div ref={end} />
      </div>

      <div className="mb-2 flex flex-wrap items-center gap-1.5 px-1">
        {([
          { id: 'all', label: t('chat.filterAll') },
          { id: 'match_safe', label: t('chat.filterMatchSafe') },
          { id: 'match_only', label: t('chat.filterMatch') },
          { id: 'safe_only', label: t('chat.filterSafe') },
        ] as const).map((opt) => (
          <button
            key={opt.id}
            type="button"
            onClick={() => setFeasibilityFilter(opt.id)}
            aria-pressed={feasibilityFilter === opt.id}
            className={`rounded-full px-3 py-1 font-mono text-[11px] uppercase tracking-wider transition ${
              feasibilityFilter === opt.id
                ? 'bg-ink text-white'
                : 'border border-line bg-white text-muted hover:border-ink/40'
            }`}
          >
            {opt.label}
          </button>
        ))}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          send(text);
        }}
        className="border-t border-line bg-paper px-4 py-3"
      >
        {(doc || uploading) && (
          <div className="mb-2 flex items-center gap-2">
            <button
              type="button"
              onClick={() => fileRef.current?.click()}
              disabled={uploading}
              title={t('common.replace')}
              className="inline-flex min-w-0 max-w-[85%] items-center gap-1.5 rounded-pill bg-iris-light px-3 py-1.5 text-label-s font-semibold text-ink"
            >
              <span className="truncate">{uploading ? t('chat.uploading') : `📄 ${doc?.filename}`}</span>
            </button>
            {doc && !uploading && (
              <button
                type="button"
                onClick={removeDoc}
                aria-label={t('common.remove')}
                className="flex h-7 w-7 items-center justify-center rounded-full border border-line bg-white text-ink"
              >
                <Icon name="x" size={14} />
              </button>
            )}
            {doc && !uploading && <span className="hidden truncate text-body-xs text-muted sm:inline">{t('chat.pdfHint')} · {doc.page_count}p</span>}
          </div>
        )}
        {doc?.read_with_ocr && !uploading && <p className="mb-2 text-body-xs text-iris">{t('chat.ocrNote')}</p>}
        {doc && autofill !== 'none' && doc.profile_suggestion && (
          <div className="mb-2 flex flex-wrap items-center gap-2 rounded-14 border border-iris-light bg-white px-3 py-2">
            <span className="text-label-s font-semibold text-ink">{t('chat.autofillTitle')}:</span>
            {doc.profile_suggestion.percentile != null && <Chip tone="context">{doc.profile_suggestion.percentile}%</Chip>}
            {doc.profile_suggestion.category && <Chip tone="context">{doc.profile_suggestion.category}</Chip>}
            {autofill === 'offer' ? (
              <span className="ml-auto flex gap-2">
                <button type="button" onClick={applyAutofill} className="rounded-pill bg-ink px-3 py-1 text-label-s font-semibold text-paper">
                  {t('chat.autofillApply')}
                </button>
                <button type="button" onClick={() => setAutofill('none')} className="rounded-pill border border-line px-3 py-1 text-label-s text-ink">
                  {t('chat.autofillDismiss')}
                </button>
              </span>
            ) : (
              <span className="ml-auto text-label-s font-semibold text-iris">{t('chat.autofillDone')}</span>
            )}
          </div>
        )}
        {notice && <p role="alert" className="mb-2 text-body-xs font-semibold text-[#B4471F]">{notice}</p>}
        {voice.state !== 'idle' && (
          <p className="mb-2 text-body-xs font-semibold text-iris">{listening ? t('chat.listening') : t('chat.transcribing')}</p>
        )}
        {!doc && !uploading && msgs.length > 0 && (
          <div className="no-scrollbar mb-2 flex gap-2 overflow-x-auto">
            {starterPrompts.slice(0, 3).map((q) => (
              <PromptChip key={q} onClick={() => send(q)}>
                {q}
              </PromptChip>
            ))}
          </div>
        )}
        <input ref={fileRef} type="file" accept="application/pdf,.pdf,image/jpeg,image/png,image/webp" className="hidden" onChange={(e) => onFile(e.target.files?.[0])} />
        <div className="flex h-[52px] items-center gap-1 rounded-pill border border-line bg-white py-1.5 pl-1.5 pr-1.5 focus-within:border-2 focus-within:border-iris">
          {feature('pdf_upload') && <button
            type="button"
            onClick={() => fileRef.current?.click()}
            disabled={uploading}
            aria-label={t('chat.attach')}
            title={t('chat.attach')}
            className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-ink hover:bg-paper disabled:opacity-40"
          >
            <Icon name="paperclip" size={19} />
          </button>}
          <input
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder={t('chat.placeholder')}
            aria-label={t('chat.placeholder')}
            className="min-w-0 flex-1 bg-transparent px-1 text-body-m outline-none"
          />
          {feature('voice') && <button
            type="button"
            onClick={voice.toggle}
            disabled={voice.state === 'transcribing'}
            aria-label={listening ? t('chat.listening') : 'Voice input'}
            aria-pressed={listening}
            className={cn(
              'flex h-10 w-10 shrink-0 items-center justify-center rounded-full disabled:opacity-40',
              listening ? 'bg-[#B4471F] text-paper' : 'text-ink hover:bg-paper',
            )}
          >
            <Icon name={listening ? 'stop' : 'mic'} size={19} />
          </button>}
          <button
            type="submit"
            aria-label="Send"
            disabled={busy || !text.trim()}
            className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-volt text-ink disabled:opacity-40"
          >
            <Icon name="send" size={20} />
          </button>
        </div>
      </form>
    </div>
  );
}
