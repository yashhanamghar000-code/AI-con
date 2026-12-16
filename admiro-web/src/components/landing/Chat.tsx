import { useCallback, useEffect, useRef, useState } from 'react';
import type { Script } from './data';

interface Msg {
  id: number;
  role: 'u' | 'a' | 'typing';
  paras: string[];
  blocks?: Script['blocks'];
}

const reduced = () => typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/** Scripted chat preview. Runs fully in the browser; it is NOT connected to a live AI. */
export function Chat({ scripts, autoKey, title, badge }: { scripts: Record<string, Script>; autoKey: string; title: string; badge?: string }) {
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [active, setActive] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const token = useRef(0);
  const uid = useRef(0);
  const box = useRef<HTMLDivElement>(null);
  const body = useRef<HTMLDivElement>(null);

  const wait = (ms: number, t: number) => new Promise<boolean>((res) => setTimeout(() => res(t === token.current), reduced() ? 0 : ms));

  const run = useCallback(
    async (key: string) => {
      const sc = scripts[key];
      const t = ++token.current;
      setActive(key);
      setBusy(true);
      const uId = ++uid.current;
      const tId = ++uid.current;
      const aId = ++uid.current;
      setMsgs([{ id: uId, role: 'u', paras: [sc.user] }]);
      if (!(await wait(400, t))) return;
      setMsgs((m) => [...m, { id: tId, role: 'typing', paras: [] }]);
      if (!(await wait(900, t))) return;
      setMsgs((m) => m.filter((x) => x.id !== tId).concat({ id: aId, role: 'a', paras: sc.paras.map(() => '') }));
      for (let p = 0; p < sc.paras.length; p++) {
        const words = sc.paras[p].split(' ');
        for (let w = 1; w <= words.length; w++) {
          const txt = words.slice(0, w).join(' ');
          setMsgs((m) => m.map((x) => (x.id === aId ? { ...x, paras: x.paras.map((s, i) => (i === p ? txt : s)) } : x)));
          if (!(await wait(36, t))) return;
        }
        if (!(await wait(250, t))) return;
      }
      setMsgs((m) => m.map((x) => (x.id === aId ? { ...x, blocks: sc.blocks } : x)));
      setBusy(false);
    },
    [scripts],
  );

  // start the first script when the chat scrolls into view
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const io = new IntersectionObserver(
      ([e]) => {
        if (e.isIntersecting) {
          io.disconnect();
          run(autoKey);
        }
      },
      { threshold: 0.35 },
    );
    io.observe(el);
    return () => {
      io.disconnect();
      token.current++;
    };
  }, [autoKey, run]);

  useEffect(() => {
    body.current?.scrollTo({ top: body.current.scrollHeight, behavior: reduced() ? 'auto' : 'smooth' });
  }, [msgs]);

  return (
    <div ref={box} className="cw">
      <div className="ch">
        <svg viewBox="0 0 40 40" width="26" height="26" aria-hidden="true">
          <rect x="5" y="29" width="30" height="7" rx="3.5" fill="#1F3A2B" />
          <rect x="9" y="20" width="22" height="7" rx="3.5" fill="#5E7F4A" />
          <rect x="13" y="11" width="14" height="7" rx="3.5" fill="#9CC17E" />
          <path d="M20 9C20 5 23 2.5 27.5 2.5C27.5 7 24.5 9.5 20 9Z" fill="#F2C94C" />
        </svg>
        <b>{title}</b>
        {badge && <span className="bdg">{badge}</span>}
      </div>
      <div className="cb" ref={body} role="log" aria-live="polite" aria-label={`${title} conversation`}>
        {msgs.map((m) =>
          m.role === 'typing' ? (
            <div key={m.id} className="m a ty" aria-label="Admiro is typing">
              <i />
              <i />
              <i />
            </div>
          ) : (
            <div key={m.id} className={`m ${m.role}`}>
              {m.paras.map((p, i) => (p ? <p key={i}>{p}</p> : null))}
              {m.blocks?.map((b, i) => (
                <ul key={i} className="bl">
                  {b.pts.map((p) => (
                    <li key={p}>{p}</li>
                  ))}
                </ul>
              ))}
            </div>
          ),
        )}
      </div>
      <div className="cf">
        <div className="cc" role="group" aria-label="Suggested questions">
          {Object.entries(scripts).map(([k, s]) => (
            <button key={k} className={active === k ? 'on' : ''} onClick={() => run(k)} aria-pressed={active === k}>
              {s.label}
            </button>
          ))}
        </div>
        <div className="fk" aria-hidden="true">
          {busy ? 'Admiro is typing…' : 'Demo chat: tap a question above'}
        </div>
      </div>
    </div>
  );
}
