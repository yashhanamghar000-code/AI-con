import { AnimatePresence, animate, motion, useMotionValueEvent, useTime } from 'framer-motion';
import { useEffect, useState } from 'react';

/* Admiro 30-second teaser. 1920x1080, every animation is Framer Motion.
   Times are seconds from the start; LINES matches the voice-over in public/audio (see scripts/voice.py).
   Every number shown comes from Admiro's own official data (CET Cell CAP cutoffs, FRA fees) or from
   real outputs of the Admiro tools for the example student named on screen. */

const C = {
  ink: '#14261C', ink2: '#1F3A2B', paper: '#F6F0E3', paper2: '#EFE9D8', line: '#D6D2BC', muted: '#3B4F42',
  volt: '#F2C94C', iris: '#5E7F4A', irisLight: '#DDE9CC', mint: '#8FBF7A', mintLight: '#E1EFD6', white: '#FFFFFF',
};
const SANS = 'Inter, "Noto Sans Devanagari", sans-serif';
const DEVA = '"Noto Sans Devanagari", Inter, sans-serif';

export const LINES = [
  { start: 0.4, end: 5.75, text: 'CAP season. Hundreds of colleges. Multiple rounds. One shot to get it right.' },
  { start: 6.3, end: 9.95, text: 'Meet Admiro, your admission guide for Maharashtra engineering.' },
  { start: 10.5, end: 16.35, text: 'Ask in English, Marathi or Hindi. Every answer comes from official CET Cell records.' },
  { start: 17.0, end: 22.75, text: 'Simulate your CAP rounds, see the true four-year cost, and know when to freeze, float or slide.' },
  { start: 24.2, end: 28.2, text: 'No guesswork. No fake data. Admiro. Admissions, made clear.' },
];

const SCENES = [
  { id: 'hook', start: 0, bg: C.ink },
  { id: 'reveal', start: 6.0, bg: C.paper },
  { id: 'chat', start: 10.2, bg: C.paper },
  { id: 'features', start: 16.8, bg: C.ink },
  { id: 'end', start: 23.6, bg: C.ink },
];

const spring = { type: 'spring', stiffness: 170, damping: 20 };
const soft = { type: 'spring', stiffness: 110, damping: 18 };

export default function Teaser() {
  const time = useTime();
  const [t, setT] = useState(0);
  useMotionValueEvent(time, 'change', (v) => setT(v / 1000));

  const scene = [...SCENES].reverse().find((s) => t >= s.start) || SCENES[0];
  const local = t - scene.start;
  const line = LINES.find((l) => t >= l.start && t <= l.end + 0.25);

  return (
    <motion.div
      style={{ position: 'relative', width: 1920, height: 1080, overflow: 'hidden', fontFamily: SANS }}
      animate={{ backgroundColor: scene.bg }}
      transition={{ duration: 0.5 }}
    >
      <Glow dark={scene.bg === C.ink} />
      <AnimatePresence>
        <motion.div
          key={scene.id}
          style={{ position: 'absolute', inset: 0 }}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0, transition: { duration: 0.35 } }}
          transition={{ duration: 0.4 }}
        >
          {scene.id === 'hook' && <Hook t={local} />}
          {scene.id === 'reveal' && <Reveal />}
          {scene.id === 'chat' && <Chat t={local} />}
          {scene.id === 'features' && <Features t={local} />}
          {scene.id === 'end' && <End t={local} />}
        </motion.div>
      </AnimatePresence>
      {(scene.id === 'chat' || scene.id === 'features') && <Corner dark={scene.bg === C.ink} />}
      <Caption line={line} />
    </motion.div>
  );
}

/* ------------------------------------------------------------------ shared pieces */

function Glow({ dark }) {
  return (
    <>
      <motion.div
        style={{ position: 'absolute', width: 900, height: 900, borderRadius: '50%', left: -250, top: -300,
          background: `radial-gradient(circle, ${dark ? 'rgba(94,127,74,0.35)' : 'rgba(242,201,76,0.28)'} 0%, transparent 65%)` }}
        animate={{ x: [0, 120, 0], y: [0, 80, 0] }}
        transition={{ duration: 14, repeat: Infinity, ease: 'easeInOut' }}
      />
      <motion.div
        style={{ position: 'absolute', width: 1000, height: 1000, borderRadius: '50%', right: -300, bottom: -420,
          background: `radial-gradient(circle, ${dark ? 'rgba(242,201,76,0.16)' : 'rgba(143,191,122,0.30)'} 0%, transparent 65%)` }}
        animate={{ x: [0, -140, 0], y: [0, -60, 0] }}
        transition={{ duration: 16, repeat: Infinity, ease: 'easeInOut' }}
      />
    </>
  );
}

function Logo({ size = 200, draw = false, dark = false, delay = 0 }) {
  const a = dark ? C.mint : C.iris;
  const cap = dark ? C.paper : C.ink2;
  const d = (s) => delay + s;
  return (
    <svg width={size} height={size} viewBox="0 0 100 100">
      <motion.path d="M30 88 L50 40 L70 88" fill="none" stroke={a} strokeWidth="13" strokeLinecap="round" strokeLinejoin="round"
        initial={draw ? { pathLength: 0 } : false} animate={{ pathLength: 1 }} transition={{ duration: 0.7, delay: d(0), ease: 'easeOut' }} />
      <motion.path d="M39 70 H61" stroke={a} strokeWidth="10" strokeLinecap="round"
        initial={draw ? { pathLength: 0 } : false} animate={{ pathLength: 1 }} transition={{ duration: 0.3, delay: d(0.55) }} />
      <motion.g initial={draw ? { y: -40, opacity: 0 } : false} animate={{ y: 0, opacity: 1 }} transition={{ ...spring, delay: d(0.7) }}>
        <path d="M50 10 L86 24 L50 38 L14 24 Z" fill={cap} />
        <motion.g style={{ originX: '76px', originY: '28px' }} initial={draw ? { rotate: -35 } : false} animate={{ rotate: 0 }}
          transition={{ type: 'spring', stiffness: 90, damping: 6, delay: d(0.9) }}>
          <path d="M76 28 V46" stroke={C.volt} strokeWidth="4" strokeLinecap="round" />
          <circle cx="76" cy="49" r="5" fill={C.volt} />
        </motion.g>
      </motion.g>
    </svg>
  );
}

function Corner({ dark }) {
  return (
    <div style={{ position: 'absolute', left: 64, top: 48, display: 'flex', alignItems: 'center', gap: 12 }}>
      <Logo size={52} dark={dark} />
      <span style={{ fontSize: 30, fontWeight: 800, letterSpacing: -0.5, color: dark ? C.paper : C.ink }}>Admiro</span>
    </div>
  );
}

function Caption({ line }) {
  return (
    <div style={{ position: 'absolute', left: 0, right: 0, bottom: 46, display: 'flex', justifyContent: 'center' }}>
      <AnimatePresence mode="wait">
        {line && (
          <motion.div
            key={line.start}
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8, transition: { duration: 0.2 } }}
            transition={{ duration: 0.3 }}
            style={{ maxWidth: 1500, padding: '14px 28px', borderRadius: 18, background: 'rgba(20,38,28,0.86)',
              color: C.paper, fontSize: 32, fontWeight: 600, lineHeight: 1.35, textAlign: 'center' }}
          >
            {line.text}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function CountUp({ to, decimals = 0, prefix = '', duration = 1.1, delay = 0, inr = false }) {
  const [v, setV] = useState(0);
  useEffect(() => {
    const c = animate(0, to, { duration, delay, ease: 'easeOut', onUpdate: setV });
    return () => c.stop();
  }, [to, duration, delay]);
  const shown = inr ? Math.round(v).toLocaleString('en-IN') : v.toFixed(decimals);
  return <>{prefix}{shown}</>;
}

const Pill = ({ children, bg, color, style }) => (
  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8, padding: '8px 18px', borderRadius: 999,
    background: bg, color, fontSize: 24, fontWeight: 700, ...style }}>{children}</span>
);

/* ------------------------------------------------------------------ 1. hook (0 - 6 s) */

const COLLEGES = ['COEP', 'VJTI', 'PICT', 'SPIT', 'VIT Pune', 'PCCOE', 'Walchand Sangli', 'GCOE Amravati', 'SGGS Nanded',
  'KJ Somaiya', 'DJ Sanghvi', 'GCE Karad', 'VPKBIET Baramati', 'Cummins Pune', 'GCOE Aurangabad', 'RCOEM Nagpur',
  'MIT Aurangabad', 'Walchand Solapur', 'TSEC', 'VESIT'];

function Hook({ t }) {
  const phrases = [
    { at: 0.4, text: 'CAP season.' },
    { at: 1.6, text: 'Hundreds of colleges.' },
    { at: 3.2, text: 'Multiple rounds.' },
    { at: 4.4, text: 'One shot.', hot: true },
  ];
  const shown = phrases.filter((p) => t >= p.at);
  return (
    <>
      {COLLEGES.map((name, i) => {
        // Chips sit on the left and right arcs so they never cross the headline in the middle.
        const side = i % 2 ? 1 : -1;
        const k = Math.floor(i / 2) / (COLLEGES.length / 2 - 1);
        const ang = (-62 + k * 124) * (Math.PI / 180);
        const r = 1 + (i % 3) * 0.08;
        const x = 960 + side * Math.cos(ang) * 680 * r - (side < 0 ? 190 : 150);
        const y = 500 + Math.sin(ang) * 420;
        const far = i % 3 === 2;
        return (
          <motion.div key={name}
            style={{ position: 'absolute', left: x, top: y, padding: '10px 22px', borderRadius: 999, whiteSpace: 'nowrap',
              border: `2px solid rgba(246,240,227,${far ? 0.18 : 0.35})`, color: `rgba(246,240,227,${far ? 0.45 : 0.8})`,
              fontSize: far ? 22 : 28, fontWeight: 600, filter: far ? 'blur(2px)' : 'none' }}
            initial={{ opacity: 0, scale: 0.5 }}
            animate={{ opacity: [0, 1, 0.75], scale: 1, x: [0, side * 50], y: [0, Math.sin(ang + 1.2) * 40],
              rotate: [0, (i % 2 ? 1 : -1) * 6] }}
            transition={{ duration: 6, delay: 1.5 + i * 0.07, ease: 'easeOut' }}
          >{name}</motion.div>
        );
      })}
      <div style={{ position: 'absolute', left: 0, right: 0, top: 470, height: 140 }}>
        {shown.map((p, i) => {
          const age = shown.length - 1 - i;
          return (
            <motion.div key={p.text}
              style={{ position: 'absolute', left: 0, right: 0, textAlign: 'center', fontSize: 132, fontWeight: 800,
                letterSpacing: -3, color: p.hot ? C.volt : C.paper }}
              initial={{ y: 120, opacity: 0, scale: 0.9 }}
              animate={{ y: -age * 150, opacity: age === 0 ? 1 : Math.max(0.12, 0.42 - age * 0.12), scale: age === 0 ? 1 : 0.62 }}
              transition={spring}
            >{p.text}</motion.div>
          );
        })}
      </div>
    </>
  );
}

/* ------------------------------------------------------------------ 2. reveal (6 - 10.2 s) */

function Reveal() {
  const word = 'Admiro'.split('');
  return (
    <div style={{ position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', paddingBottom: 80 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 36 }}>
        <motion.div initial={{ scale: 0.6 }} animate={{ scale: 1 }} transition={{ ...spring, delay: 0.1 }}>
          <Logo size={260} draw delay={0.1} />
        </motion.div>
        <div style={{ display: 'flex', fontSize: 190, fontWeight: 800, letterSpacing: -6, color: C.ink }}>
          {word.map((ch, i) => (
            <motion.span key={i} initial={{ y: 80, opacity: 0 }} animate={{ y: 0, opacity: 1 }} transition={{ ...spring, delay: 0.5 + i * 0.06 }}>
              {ch}
            </motion.span>
          ))}
        </div>
      </div>
      <motion.div initial={{ y: 30, opacity: 0 }} animate={{ y: 0, opacity: 1 }} transition={{ ...soft, delay: 1.4 }}
        style={{ marginTop: 20, fontSize: 52, fontWeight: 600, color: C.muted }}>
        Your admission guide for <span style={{ color: C.ink, background: `linear-gradient(transparent 62%, ${C.volt} 62%)` }}>Maharashtra engineering</span>
      </motion.div>
      <div style={{ display: 'flex', gap: 18, marginTop: 44 }}>
        {['MHT-CET', 'CAP rounds', 'Official CET Cell data', 'English · मराठी · हिंदी'].map((c, i) => (
          <motion.span key={c} initial={{ y: 24, opacity: 0 }} animate={{ y: 0, opacity: 1 }} transition={{ ...soft, delay: 2.2 + i * 0.12 }}>
            <Pill bg={C.irisLight} color={C.ink} style={{ fontFamily: SANS }}>{c}</Pill>
          </motion.span>
        ))}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ 3. chat (10.2 - 16.8 s) */

const QUESTIONS = [
  { at: 0.6, label: 'English', text: 'PICT Computer Engineering OPEN cutoff 2024-25, round 1?' },
  { at: 1.5, label: 'मराठी', text: 'PICT कॉम्प्युटर इंजिनिअरिंग OPEN कटऑफ 2024-25, फेरी 1?' },
  { at: 2.2, label: 'हिंदी', text: 'PICT कंप्यूटर इंजीनियरिंग OPEN कटऑफ 2024-25, राउंड 1?' },
];

function Chat({ t }) {
  const q = [...QUESTIONS].reverse().find((x) => t >= x.at);
  const answered = t >= 3.2;
  const typing = t >= 2.6 && !answered;
  return (
    <>
      <div style={{ position: 'absolute', left: 150, top: 230, width: 860 }}>
        <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ ...soft, delay: 0.2 }}
          style={{ fontSize: 26, fontWeight: 700, letterSpacing: 4, color: C.iris }}>ASK ANYTHING</motion.div>
        <motion.div initial={{ opacity: 0, y: 30 }} animate={{ opacity: 1, y: 0 }} transition={{ ...soft, delay: 0.3 }}
          style={{ marginTop: 14, fontSize: 84, fontWeight: 800, letterSpacing: -2, color: C.ink, lineHeight: 1.05 }}>
          Ask in your language.
        </motion.div>
        <div style={{ display: 'flex', gap: 16, marginTop: 34 }}>
          {QUESTIONS.map((x) => {
            const on = q && q.label === x.label;
            return (
              <motion.span key={x.label} initial={{ opacity: 0, scale: 0.8 }} animate={{ opacity: t >= x.at ? 1 : 0.35, scale: on ? 1.08 : 1 }} transition={spring}>
                <Pill bg={on ? C.volt : C.paper2} color={C.ink} style={{ fontSize: 30, padding: '12px 26px', fontFamily: x.label === 'English' ? SANS : DEVA,
                  border: `2px solid ${on ? C.volt : C.line}` }}>{x.label}</Pill>
              </motion.span>
            );
          })}
        </div>
        {t >= 3.0 && (
          <motion.div initial={{ opacity: 0, y: 30 }} animate={{ opacity: 1, y: 0 }} transition={soft} style={{ marginTop: 70 }}>
            <div style={{ fontSize: 50, fontWeight: 800, letterSpacing: -1, color: C.ink, lineHeight: 1.12 }}>
              Every answer from official<br />CET Cell records.
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 14, marginTop: 28 }}>
              {['CAP cutoffs, every round, 2020-21 to 2025-26', 'FRA-approved college fees', 'No made-up numbers'].map((s, i) => (
                <motion.div key={s} initial={{ opacity: 0, x: -20 }} animate={{ opacity: 1, x: 0 }} transition={{ ...soft, delay: 0.5 + i * 0.25 }}
                  style={{ display: 'flex', alignItems: 'center', gap: 14, fontSize: 30, fontWeight: 600, color: C.muted }}>
                  <span style={{ width: 36, height: 36, borderRadius: 18, background: C.iris, color: C.paper, display: 'grid', placeItems: 'center', fontSize: 22 }}>✓</span>
                  {s}
                </motion.div>
              ))}
            </div>
          </motion.div>
        )}
      </div>

      <motion.div initial={{ x: 260, opacity: 0, rotate: 4 }} animate={{ x: 0, opacity: 1, rotate: 0 }} transition={{ ...soft, delay: 0.1 }}
        style={{ position: 'absolute', left: 1150, top: 90, width: 580, height: 800, borderRadius: 64, background: C.ink, padding: 18,
          boxShadow: '0 40px 90px rgba(20,38,28,0.35)' }}>
        <div style={{ width: '100%', height: '100%', borderRadius: 48, background: C.paper, overflow: 'hidden', display: 'flex', flexDirection: 'column' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '30px 30px 20px', borderBottom: `2px solid ${C.line}` }}>
            <Logo size={46} />
            <div>
              <div style={{ fontSize: 26, fontWeight: 800, color: C.ink }}>Admiro</div>
              <div style={{ fontSize: 18, fontWeight: 600, color: C.iris }}>Verified CAP data</div>
            </div>
          </div>
          <div style={{ flex: 1, padding: 26, display: 'flex', flexDirection: 'column', gap: 22 }}>
            {q && (
              <motion.div layout initial={{ opacity: 0, y: 30, scale: 0.9 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={spring}
                style={{ alignSelf: 'flex-end', maxWidth: 470, padding: '18px 24px', borderRadius: '28px 28px 8px 28px', background: C.ink, color: C.paper }}>
                <AnimatePresence mode="wait">
                  <motion.div key={q.label} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8, transition: { duration: 0.12 } }}
                    transition={{ duration: 0.2 }} style={{ fontSize: 27, fontWeight: 600, lineHeight: 1.35, fontFamily: q.label === 'English' ? SANS : DEVA }}>
                    {q.text}
                  </motion.div>
                </AnimatePresence>
              </motion.div>
            )}
            {typing && (
              <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} style={{ display: 'flex', gap: 10, padding: '18px 24px', background: C.white, borderRadius: 24, alignSelf: 'flex-start' }}>
                {[0, 1, 2].map((i) => (
                  <motion.span key={i} style={{ width: 14, height: 14, borderRadius: 7, background: C.iris }}
                    animate={{ y: [0, -8, 0] }} transition={{ duration: 0.6, repeat: Infinity, delay: i * 0.15 }} />
                ))}
              </motion.div>
            )}
            {answered && (
              <motion.div initial={{ opacity: 0, y: 40, scale: 0.92 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={spring}
                style={{ alignSelf: 'flex-start', width: 470, padding: 26, borderRadius: '8px 28px 28px 28px', background: C.white,
                  border: `2px solid ${C.line}`, boxShadow: '0 12px 30px rgba(20,38,28,0.10)' }}>
                <div style={{ fontSize: 20, fontWeight: 700, color: C.iris, letterSpacing: 2 }}>CLOSING CUTOFF</div>
                <div style={{ fontSize: 26, fontWeight: 800, color: C.ink, marginTop: 6 }}>Pune Institute of Computer Technology</div>
                <div style={{ fontSize: 21, fontWeight: 600, color: C.muted, marginTop: 4 }}>Computer Engineering · OPEN (GOPENS)</div>
                <div style={{ display: 'flex', alignItems: 'baseline', gap: 12, marginTop: 14 }}>
                  <span style={{ fontSize: 96, fontWeight: 800, letterSpacing: -3, color: C.ink }}><CountUp to={99.75} decimals={2} delay={0.15} /></span>
                  <span style={{ fontSize: 28, fontWeight: 700, color: C.muted }}>percentile</span>
                </div>
                <div style={{ fontSize: 22, fontWeight: 600, color: C.muted }}>Round 1 · 2024-25</div>
                {t >= 4.2 && (
                  <motion.div initial={{ opacity: 0, scale: 0.7 }} animate={{ opacity: 1, scale: 1 }} transition={spring} style={{ marginTop: 18 }}>
                    <Pill bg={C.mintLight} color={C.ink} style={{ fontSize: 21 }}>✓ Verified · CET Cell CAP record</Pill>
                  </motion.div>
                )}
              </motion.div>
            )}
          </div>
        </div>
      </motion.div>
    </>
  );
}

/* ------------------------------------------------------------------ 4. features (16.8 - 23.6 s) */

function Card({ at, t, title, sub, children, foot }) {
  if (t < at) return <div style={{ width: 540 }} />;
  return (
    <motion.div initial={{ y: 160, opacity: 0, rotate: -3 }} animate={{ y: 0, opacity: 1, rotate: 0 }} transition={soft}
      style={{ width: 540, height: 650, borderRadius: 36, background: C.paper, padding: 36, boxSizing: 'border-box',
        display: 'flex', flexDirection: 'column', boxShadow: '0 30px 80px rgba(0,0,0,0.35)' }}>
      <div style={{ fontSize: 38, fontWeight: 800, letterSpacing: -1, color: C.ink }}>{title}</div>
      <div style={{ fontSize: 22, fontWeight: 600, color: C.muted, marginTop: 6 }}>{sub}</div>
      <div style={{ flex: 1, marginTop: 26, display: 'flex', flexDirection: 'column', gap: 14 }}>{children}</div>
      <div style={{ fontSize: 17, fontWeight: 600, color: C.muted, opacity: 0.8 }}>{foot}</div>
    </motion.div>
  );
}

const Row = ({ delay, children, style }) => (
  <motion.div initial={{ opacity: 0, x: -24 }} animate={{ opacity: 1, x: 0 }} transition={{ ...soft, delay }}
    style={{ display: 'flex', alignItems: 'center', gap: 14, padding: '14px 18px', borderRadius: 18, background: C.white,
      border: `2px solid ${C.line}`, fontSize: 24, fontWeight: 600, color: C.ink, ...style }}>{children}</motion.div>
);

const Dot = ({ n, on = true }) => (
  <span style={{ width: 40, height: 40, borderRadius: 20, flex: 'none', display: 'grid', placeItems: 'center', fontSize: 20, fontWeight: 800,
    background: on ? C.volt : C.line, color: C.ink }}>{n}</span>
);

function Features({ t }) {
  const freezeOn = t >= 4.5;
  return (
    <>
      <motion.div initial={{ opacity: 0, y: -20 }} animate={{ opacity: 1, y: 0 }} transition={soft}
        style={{ position: 'absolute', left: 0, right: 0, top: 70, textAlign: 'center', fontSize: 26, fontWeight: 700, letterSpacing: 5, color: C.volt }}>
        PLAN EVERY STEP OF CAP
      </motion.div>
      <div style={{ position: 'absolute', left: 110, top: 160, display: 'flex', gap: 40 }}>
        <Card at={0.2} t={t} title="CAP Round Simulator" sub="Replays your option form through every round"
          foot="Example student: 91 percentile, OBC, Pune">
          <Row delay={0.35}><Dot n={1} />Round 1 · allotment checked</Row>
          <Row delay={0.5}><Dot n={2} />Round 2 · allotment checked</Row>
          <Row delay={0.65}><Dot n={3} />Round 3 · allotment checked</Row>
          <motion.div initial={{ opacity: 0, scale: 0.9 }} animate={{ opacity: 1, scale: 1 }} transition={{ ...spring, delay: 0.95 }}
            style={{ marginTop: 6, padding: '18px 20px', borderRadius: 20, background: C.irisLight, border: `2px solid ${C.iris}` }}>
            <div style={{ fontSize: 18, fontWeight: 700, letterSpacing: 2, color: C.iris }}>FINAL SEAT</div>
            <div style={{ fontSize: 28, fontWeight: 800, color: C.ink, marginTop: 4 }}>Choice #3 · VPKBIET Baramati</div>
            <div style={{ fontSize: 20, fontWeight: 600, color: C.muted, marginTop: 4 }}>Computer Engg · closing 90.97 · you +0.03</div>
          </motion.div>
        </Card>

        <Card at={1.9} t={t} title="True 4-year cost" sub="Official FRA fees minus your fee scheme"
          foot="Example: OBC, family income ₹2 lakh · FRA 2024-25">
          <Row delay={0.2} style={{ flexDirection: 'column', alignItems: 'stretch', gap: 6 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span>PICT, Pune</span>
              <Pill bg={C.mintLight} color={C.ink} style={{ fontSize: 18, padding: '5px 14px' }}>Cheapest</Pill>
            </div>
            <span style={{ fontSize: 50, fontWeight: 800, letterSpacing: -1 }}><CountUp to={252000} prefix="₹" inr delay={0.3} /></span>
            <span style={{ fontSize: 20, color: C.muted }}>4-year total</span>
          </Row>
          <Row delay={0.45} style={{ flexDirection: 'column', alignItems: 'stretch', gap: 6 }}>
            <span>COEP Technological University</span>
            <span style={{ fontSize: 40, fontWeight: 800, letterSpacing: -1 }}><CountUp to={282400} prefix="₹" inr delay={0.55} /></span>
          </Row>
          <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ ...soft, delay: 1.2 }}
            style={{ padding: '14px 18px', borderRadius: 18, background: C.volt, fontSize: 23, fontWeight: 800, color: C.ink }}>
            Tuition concession saves ₹1,80,000 at PICT
          </motion.div>
        </Card>

        <Card at={3.6} t={t} title="Freeze · Float · Slide" sub="Know what to do after every allotment"
          foot="Rules from the CET Cell CAP brochure">
          <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ ...soft, delay: 0.2 }}
            style={{ alignSelf: 'flex-end', padding: '14px 20px', borderRadius: '22px 22px 6px 22px', background: C.ink, color: C.paper, fontSize: 23, fontWeight: 600, maxWidth: 420 }}>
            I got choice 2 in round 1. Should I freeze?
          </motion.div>
          <div style={{ display: 'flex', gap: 12, marginTop: 10 }}>
            {['Freeze', 'Float', 'Slide'].map((w, i) => {
              const on = w === 'Freeze' && freezeOn;
              return (
                <motion.span key={w} initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0, scale: on ? 1.12 : 1 }} transition={{ ...spring, delay: on ? 0 : 0.4 + i * 0.12 }}>
                  <Pill bg={on ? C.volt : C.white} color={C.ink} style={{ fontSize: 26, padding: '12px 24px', border: `2px solid ${on ? C.volt : C.line}` }}>{w}</Pill>
                </motion.span>
              );
            })}
          </div>
          {freezeOn && (
            <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ ...soft, delay: 0.25 }}
              style={{ marginTop: 10, padding: '18px 20px', borderRadius: 20, background: C.white, border: `2px solid ${C.line}` }}>
              <div style={{ fontSize: 30, fontWeight: 800, color: C.ink }}>Freeze this seat</div>
              <div style={{ fontSize: 21, fontWeight: 600, color: C.muted, marginTop: 6, lineHeight: 1.35 }}>
                Freeze keeps this seat and ends your CAP rounds. Float or slide only if you still want a higher choice.
              </div>
            </motion.div>
          )}
        </Card>
      </div>
    </>
  );
}

/* ------------------------------------------------------------------ 5. end card (23.6 - 30 s) */

function End({ t }) {
  const brand = t >= 2.7;
  return (
    <>
      <AnimatePresence>
        {!brand && (
          <motion.div key="claims" exit={{ opacity: 0, y: -60, transition: { duration: 0.35 } }}
            style={{ position: 'absolute', left: 0, right: 0, top: 360, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 20 }}>
            {[{ at: 0.6, text: 'No guesswork.' }, { at: 1.7, text: 'No fake data.' }].filter((x) => t >= x.at).map((x) => (
              <motion.div key={x.text} initial={{ opacity: 0, y: 60, scale: 0.9 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={spring}
                style={{ position: 'relative', isolation: 'isolate', fontSize: 130, fontWeight: 800, letterSpacing: -3, color: C.paper }}>
                {x.text}
                <motion.span initial={{ scaleX: 0 }} animate={{ scaleX: 1 }} transition={{ duration: 0.45, delay: 0.25, ease: 'easeOut' }}
                  style={{ position: 'absolute', left: 0, right: 0, bottom: 8, height: 14, background: C.volt, originX: 0, borderRadius: 7, zIndex: -1, opacity: 0.9 }} />
              </motion.div>
            ))}
          </motion.div>
        )}
      </AnimatePresence>
      {brand && (
        <div style={{ position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', paddingBottom: 90 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 30 }}>
            <motion.div initial={{ scale: 0.4, rotate: -20, opacity: 0 }} animate={{ scale: 1, rotate: 0, opacity: 1 }} transition={spring}>
              <Logo size={220} dark />
            </motion.div>
            <motion.div initial={{ x: 40, opacity: 0 }} animate={{ x: 0, opacity: 1 }} transition={{ ...spring, delay: 0.15 }}
              style={{ fontSize: 170, fontWeight: 800, letterSpacing: -5, color: C.paper }}>Admiro</motion.div>
          </div>
          <motion.div initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ ...soft, delay: 0.7 }}
            style={{ marginTop: 18, fontSize: 64, fontWeight: 700, color: C.volt }}>Admissions, made clear.</motion.div>
          <motion.div initial={{ opacity: 0, scale: 0.8 }} animate={{ opacity: 1, scale: 1 }} transition={{ ...spring, delay: 1.5 }} style={{ marginTop: 40 }}>
            <Pill bg="rgba(246,240,227,0.12)" color={C.paper} style={{ fontSize: 32, padding: '14px 32px', border: '2px solid rgba(246,240,227,0.35)' }}>
              Coming soon · admiro.live
            </Pill>
          </motion.div>
        </div>
      )}
    </>
  );
}
