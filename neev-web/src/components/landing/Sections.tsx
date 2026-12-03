import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Chat } from './Chat';
import { Brand, Heart } from './Top';
import { chatScripts, colleges, mess, steps } from './data';

/* ---------- 2. College discovery ---------- */
const cl = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));
const tierOf = (p: number, thr: number) => (p - thr >= 5 ? 'Safety' : p - thr >= -3 ? 'Target' : 'Reach');

export function Discover() {
  const [p, setP] = useState(93);
  const [saved, setSaved] = useState<string[]>([]);
  const s = Math.round(cl((p - 72) / 28, 0, 1) * 12);
  const r = Math.round(cl((99 - p) / 27, 0, 1) * 8);
  const t = Math.max(0, 20 - s - r);
  const lanes: [string, number, string][] = [['Safety', s, '#8FBF7A'], ['Target', t, '#F2C94C'], ['Reach', r, '#F0A98A']];
  const save = (id: string) => setSaved((x) => (x.includes(id) ? x.filter((y) => y !== id) : [...x, id]));
  return (
    <section className="sec" id="discover">
      <div className="w">
        <div className="kick rv">DISCOVER</div>
        <h2 className="rv">
          Too many colleges.
          <br />
          Let's find <em>your kind.</em>
        </h2>
        <div className="dsc">
          <div className="pn glass rv">
            <div>
              <small>MHT-CET percentile</small>
              <div className="v">{p.toFixed(1)}</div>
            </div>
            <input type="range" min="60" max="99.9" step=".1" value={p} onChange={(e) => setP(+e.target.value)} aria-label="Percentile" />
            {lanes.map(([l, n, c]) => (
              <div key={l} className="lane2">
                <span>{l}</span>
                <div className="tk"><i style={{ width: `${(n / 20) * 100}%`, background: c }} /></div>
                <span>{n}</span>
              </div>
            ))}
            <div className="cap">of 20 sample colleges. Drag to see your options move.</div>
          </div>
          <div className="cl">
            {colleges.map((c, i) => {
              const on = saved.includes(c.id);
              const tier = tierOf(p, c.thr);
              return (
                <article key={c.id} className="cc2 rv" style={{ ['--d' as string]: i, ['--t' as string]: `${c.tilt}deg` }}>
                  <span className="mono" aria-hidden="true">{c.id.toUpperCase()}</span>
                  <div className="ci">
                    <h3>{c.name}</h3>
                    <p className="meta">Computer Engineering · {c.area}</p>
                  </div>
                  <span className={`tier ${tier}`}>{tier}</span>
                  <button className={`sv ${on ? 'on' : ''}`} aria-pressed={on} aria-label={`${on ? 'Unsave' : 'Save'} ${c.name}`} onClick={() => save(c.id)}>
                    <Heart on={on} />
                  </button>
                </article>
              );
            })}
          </div>
        </div>
        <p className="fine rv">Illustrative demo with sample colleges. Real shortlists use official CAP cutoffs for your exact branch, category and round.</p>
      </div>
    </section>
  );
}

/* ---------- 3. How Neev works ---------- */
const icons = [
  <svg key="a" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><circle cx="12" cy="8" r="4" /><path d="M4 21c1-4 4-6 8-6s7 2 8 6" /></svg>,
  <svg key="b" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9" /><path d="m15.5 8.5-2 5-5 2 2-5Z" /></svg>,
  <svg key="c" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M5 21V4" /><path d="M5 4h12l-2 4 2 4H5" /></svg>,
];

export function How() {
  return (
    <section className="sec" id="how" style={{ background: '#EFE9D8' }}>
      <div className="w">
        <div className="kick rv">HOW NEEV WORKS</div>
        <h2 className="rv">
          Three steps. <em>That's it.</em>
        </h2>
        <ol className="st3">
          {steps.map((s, i) => (
            <li key={s.t} className="rv" style={{ ['--d' as string]: i }}>
              <span className="ic">{icons[i]}</span>
              <small>0{i + 1}</small>
              <h3>{s.t}</h3>
              <p>{s.d}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}

/* ---------- 4. AI consultant ---------- */
export function Consultant() {
  return (
    <section className="sec dk" id="consultant">
      <div className="blob" style={{ width: 520, height: 480, left: -160, top: -120, background: '#2E5240' }} />
      <div className="w pk">
        <div>
          <div className="kick rv">ASK NEEV</div>
          <h2 className="rv">
            Confused?
            <br />
            <em style={{ color: 'var(--sun)' }}>Just ask Neev.</em>
          </h2>
          <p className="rv" style={{ marginTop: 22, maxWidth: 440, fontSize: 19 }}>
            Your college journey comes with questions. Neev helps you find clarity.
          </p>
          <p className="rv fine" style={{ color: 'var(--sage)', opacity: 0.8 }}>
            Demo chat with pre-written answers. It isn't connected to a live AI.
          </p>
        </div>
        <div className="rv" style={{ ['--d' as string]: 1 }}>
          <Chat scripts={chatScripts} autoKey="find" title="Neev AI" badge="Demo" />
        </div>
      </div>
    </section>
  );
}

/* ---------- 5. Why Neev ---------- */
export function Why() {
  const [on, setOn] = useState(false);
  const touched = useRef(false);
  const box = useRef<HTMLDivElement>(null);

  // tidy up once on first view, unless the visitor has already played with the toggle
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    let t: number;
    const io = new IntersectionObserver(
      ([e]) => {
        if (e.isIntersecting) {
          io.disconnect();
          t = window.setTimeout(() => !touched.current && setOn(true), 1600);
        }
      },
      { threshold: 0.5 },
    );
    io.observe(el);
    return () => {
      io.disconnect();
      clearTimeout(t);
    };
  }, []);

  const set = (v: boolean) => {
    touched.current = true;
    setOn(v);
  };

  return (
    <section className="sec" id="why">
      <div className="w why">
        <div>
          <div className="kick rv">WHY NEEV</div>
          <h2 className="rv">
            Too many tabs.
            <br />
            Let's <em>simplify.</em>
          </h2>
          <div className="sg2 rv" role="group" aria-label="Before or with Neev">
            <button className={!on ? 'on' : ''} aria-pressed={!on} onClick={() => set(false)}>Before Neev</button>
            <button className={on ? 'on' : ''} aria-pressed={on} onClick={() => set(true)}>With Neev</button>
          </div>
        </div>
        <div ref={box} className={`wn ${on ? 'after' : 'before'}`} role="list" aria-label={on ? 'With Neev' : 'Before Neev'}>
          {mess.map((m, i) => (
            <div key={m.b} className="wi" role="listitem" style={{ ['--k' as string]: i }}>
              <span className="bf">{m.b}</span>
              <span className="af">{m.a}</span>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

/* ---------- 6. Final CTA + footer ---------- */
export function Cta() {
  return (
    <section className="sec" id="cta" style={{ paddingTop: 40 }}>
      <div className="w">
        <div className="cta rv">
          <div className="blob" />
          <span className="fl2 f1" aria-hidden="true">Pune</span>
          <span className="fl2 f2" aria-hidden="true">Computer Engineering</span>
          <span className="fl2 f3" aria-hidden="true">Saved ♥</span>
          <h2>
            Stop overthinking
            <br />
            the <em>next step.</em>
          </h2>
          <p>Start exploring your future with Neev.</p>
          <Link className="btn p" to="/signup">
            Let's get started <span>↗</span>
          </Link>
        </div>
      </div>
    </section>
  );
}

export function Footer() {
  return (
    <footer>
      <div className="w">
        <Brand />
        <p style={{ maxWidth: 640 }}>
          neev (नींव) means foundation. Neev is decision support, not an admission guarantee. Confirm everything on official Maharashtra CET Cell and CAP sources.
        </p>
      </div>
    </footer>
  );
}
