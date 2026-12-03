import { motion } from 'framer-motion';
import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AIAvatar, AITyping, Chip, IconButton, PromptChip, TierBadge } from '@/components/ui/atoms';
import { Icon } from '@/components/ui/Icon';
import { profile } from '@/data/sample';
import { api } from '@/lib/api';
import { cn } from '@/lib/cn';

type Msg = { role: 'user' | 'ai'; text: string; card?: boolean };

const results = [
  { tier: 'reach' as const, name: 'Summit Institute of Technology', meta: 'CS · last close 96.80 · sample' },
  { tier: 'match' as const, name: 'Riverbend College of Engineering', meta: 'CS · last close 92.10 · sample' },
  { tier: 'safe' as const, name: 'Greenway College of Engineering', meta: 'CS · last close 87.60 · sample' },
];

export default function Chat() {
  const nav = useNavigate();
  const [msgs, setMsgs] = useState<Msg[]>([
    { role: 'user', text: 'I scored 92.4 percentile in MHT-CET. I want Computer Engineering around Pune.' },
    { role: 'ai', text: 'Got it. Using your 92.40 (OPEN · Home University) and 2025 CAP Round 1 closing percentiles, here’s a first look:', card: true },
  ]);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }); }, [msgs, busy]);

  async function send(q: string) {
    const query = q.trim();
    if (!query || busy) return;
    setText(''); setBusy(true);
    setMsgs((m) => [...m, { role: 'user', text: query }]);
    try {
      const res = await api.chat(query);
      setMsgs((m) => [...m, { role: 'ai', text: res.message }]);
    } catch (e) {
      setMsgs((m) => [...m, { role: 'ai', text: e instanceof Error && e.message ? `Neev couldn’t reach the cutoff data. ${e.message}` : 'Neev couldn’t reach the cutoff data. Try again.' }]);
    } finally { setBusy(false); }
  }

  return (
    <div className="flex h-screen flex-col lg:h-[calc(100vh-48px)]">
      <header className="flex items-center gap-2.5 px-4 py-1.5 pt-3">
        <IconButton icon="chevron-left" label="Back" onClick={() => nav('/app')} />
        <AIAvatar />
        <div className="flex-1"><h1 className="text-h5">Neev AI</h1><p className="text-body-xs text-muted">Uses your profile · sample chat</p></div>
        <IconButton icon="menu" label="Menu" />
      </header>

      <div className="flex flex-wrap items-center gap-1.5 px-4 py-2">
        <span className="font-mono text-mono-s uppercase text-muted">Using</span>
        {[`${profile.percentile.toFixed(2)} %ile`, 'OPEN', 'Computer', 'Pune'].map((c) => <Chip key={c} tone="context">{c}</Chip>)}
      </div>

      <div className="flex flex-1 flex-col gap-3 overflow-y-auto px-4 pt-2" role="log" aria-live="polite">
        {msgs.map((m, i) => (
          <motion.div key={i} initial={{ opacity: 0, x: m.role === 'user' ? 20 : 0, y: m.role === 'ai' ? 8 : 0 }} animate={{ opacity: 1, x: 0, y: 0 }} className={cn('flex', m.role === 'user' ? 'justify-end' : 'gap-2.5')}>
            {m.role === 'ai' && <AIAvatar />}
            <div className={cn('max-w-[300px]', m.role === 'ai' && 'flex flex-col gap-3')}>
              <div className={cn('whitespace-pre-wrap px-[18px] py-3.5 text-body-m', m.role === 'user' ? 'rounded-bubble-user bg-ink text-paper' : 'rounded-bubble-ai border border-line bg-white')}>
                {m.role === 'ai' && <p className="mb-1.5 font-mono text-mono-s uppercase text-iris">Neev AI</p>}
                {m.text}
              </div>
              {m.card && (
                <div className="overflow-hidden rounded-20 border border-line bg-white">
                  {results.map((r, k) => (
                    <motion.div key={r.name} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.2 + k * 0.06 }}>
                      <Link to="/app/colleges" className="flex items-center gap-2.5 border-b border-paper-2 px-3.5 py-3">
                        <TierBadge tier={r.tier} />
                        <span className="flex-1"><span className="block text-label-strong">{r.name}</span><span className="block text-body-xs text-muted">{r.meta}</span></span>
                        <Icon name="chevron-right" size={16} />
                      </Link>
                    </motion.div>
                  ))}
                  <div className="flex items-center gap-2 bg-paper px-3.5 py-2.5 text-body-xs"><Icon name="info" size={14} />Historical reference, not a guarantee.<Link to="/app/colleges" className="ml-auto text-label-s text-iris">See all 11</Link></div>
                </div>
              )}
            </div>
          </motion.div>
        ))}
        {!busy && msgs.length <= 2 && <div className="flex flex-wrap gap-2 pl-[42px]"><PromptChip onClick={() => send('Compare the top two colleges for me')}>Compare top two</PromptChip><PromptChip onClick={() => send('Why is Summit a reach?')}>Why is Summit a reach?</PromptChip></div>}
        {busy && <AITyping />}
        <div ref={end} />
      </div>

      <form onSubmit={(e) => { e.preventDefault(); send(text); }} className="border-t border-line bg-paper px-4 pb-[calc(16px+env(safe-area-inset-bottom))] pt-3">
        <div className="no-scrollbar -mx-4 mb-2.5 flex gap-2 overflow-x-auto px-4">
          <PromptChip onClick={() => send('Show my missing documents')}>Show my missing documents</PromptChip>
          <PromptChip onClick={() => send('Explain CAP')}>Explain CAP</PromptChip>
        </div>
        <div className="flex h-[54px] items-center rounded-pill border border-line bg-white py-1.5 pl-[18px] pr-1.5 focus-within:border-2 focus-within:border-iris">
          <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Ask Neev anything…" aria-label="Message Neev" className="min-w-0 flex-1 bg-transparent text-body-m outline-none" />
          <button type="submit" aria-label="Send" disabled={busy} className="flex h-10 w-10 items-center justify-center rounded-full bg-volt text-ink disabled:opacity-50"><Icon name="send" size={20} /></button>
        </div>
      </form>
    </div>
  );
}
