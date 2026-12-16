import { AnimatePresence, motion, useMotionValue, useScroll, useSpring, useTransform } from 'framer-motion';
import { useRef, useState, type ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { Logo } from '@/components/brand/Logo';
import { Button } from '@/components/ui/Button';
import { Icon } from '@/components/ui/Icon';
import { Reveal } from '@/components/ui/atoms';
import { faqs } from '@/data/sample';
import { cn } from '@/lib/cn';
import { ease, fadeUp, inView, stagger } from '@/lib/motion';

const Accent = ({ children, className }: { children: ReactNode; className?: string }) => (
  <span className={cn('font-serif font-normal italic tracking-[-0.01em]', className)}>{children}</span>
);

/* ---------------- Ticker ---------------- */
export function Ticker() {
  const items = ['YOUR MARKS', 'YOUR OPTIONS', 'YOUR NEXT MOVE', 'YOUR FUTURE'];
  const row = [...items, ...items, ...items];
  return (
    <div className="relative overflow-hidden bg-ink py-8 sm:py-10" aria-hidden>
      <div className="-mx-20 rotate-[2deg] overflow-hidden bg-volt py-4 sm:py-[22px]">
        <div className="flex w-max animate-marquee gap-7 hover:[animation-play-state:paused]">
          {[0, 1].map((k) => (
            <div key={k} className="flex shrink-0 items-center gap-7">
              {row.map((t, i) => (
                <div key={`${k}-${i}`} className="flex items-center gap-7">
                  <span className="font-display text-[28px] font-bold tracking-tight text-ink sm:text-h2">{t}</span>
                  <Icon name="sparkle" size={28} className="text-ink" />
                </div>
              ))}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

/* ---------------- Features (bento with tilt) ---------------- */
function TiltCard({ className, children }: { className?: string; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const rx = useSpring(useMotionValue(0), { stiffness: 150, damping: 15 });
  const ry = useSpring(useMotionValue(0), { stiffness: 150, damping: 15 });
  const move = (e: React.PointerEvent) => {
    if (e.pointerType !== 'mouse' || !ref.current) return;
    const r = ref.current.getBoundingClientRect();
    ry.set(((e.clientX - r.left) / r.width - 0.5) * 12);
    rx.set(-((e.clientY - r.top) / r.height - 0.5) * 12);
  };
  const leave = () => { rx.set(0); ry.set(0); };
  return (
    <motion.div ref={ref} variants={fadeUp} onPointerMove={move} onPointerLeave={leave} style={{ rotateX: rx, rotateY: ry, transformPerspective: 900 }} whileHover={{ y: -6 }} className={className}>
      {children}
    </motion.div>
  );
}

const features = [
  { n: '01', title: 'Personalized recommendations', body: 'Tell us your score once. We remember it, so “Nashik only” changes the city and nothing else.', tags: ['Percentile', 'GOPENH', 'Computer Engg'], tone: 'bg-ink text-paper', sub: 'text-muted-dark', pill: 'bg-paper/10 text-paper', tag: 'border-paper/50 text-paper', span: 'lg:col-span-7' },
  { n: '02', title: 'Verified cutoffs & predictions', body: 'Every cutoff shows its year, round and category. Predictions say they are predictions.', tags: ['Year', 'Round', 'Category', 'Prediction'], tone: 'bg-white border border-line text-ink', sub: 'text-muted', pill: 'bg-ink/10 text-ink', tag: 'border-ink/40 text-ink', span: 'lg:col-span-5' },
  { n: '03', title: 'ROI & placement insights', body: 'Fees and packages with their source and year. If we cannot verify it, we say so.', tags: ['Fees', 'Placements', 'Rough ROI proxy'], tone: 'bg-volt text-ink', sub: 'text-ink/80', pill: 'bg-ink/10 text-ink', tag: 'border-ink/50 text-ink', span: 'lg:col-span-5' },
  { n: '04', title: 'Explore top colleges', body: 'Statewide discovery, exact branch first, related branches clearly labelled.', tags: ['Maharashtra-wide', 'Exact branch', 'Related branch'], tone: 'bg-iris-light text-ink', sub: 'text-ink/75', pill: 'bg-ink/10 text-ink', tag: 'border-ink/40 text-ink', span: 'lg:col-span-7' },
];

export function Features() {
  return (
    <section id="features" className="relative bg-paper px-4 py-20 sm:px-8 lg:px-16 lg:py-28">
      <div className="mx-auto max-w-content">
        <Reveal><p className="eyebrow">What's inside</p></Reveal>
        <Reveal delay={0.05}>
          <h2 className="mt-4 max-w-[900px] font-display text-m-h1 font-extrabold sm:text-[48px] sm:leading-[1.05] lg:text-[58px] lg:tracking-[-0.03em]">
            Like asking a senior who got in. But with <Accent className="text-iris text-[1.17em]">receipts</Accent>.
          </h2>
        </Reveal>
        <motion.div variants={stagger(0.1)} initial="hidden" whileInView="show" viewport={inView} className="mt-10 grid gap-4 sm:gap-6 lg:mt-16 lg:grid-cols-12">
          {features.map((f) => (
            <TiltCard key={f.n} className={cn('flex min-h-[280px] flex-col justify-between rounded-xl p-6 sm:min-h-[330px] sm:p-8', f.tone, f.span)}>
              <div className="flex flex-col gap-3">
                <span className={cn('w-fit rounded-pill px-3 py-1 font-mono text-mono-m', f.pill)}>{f.n}</span>
                <h3 className="font-display text-[26px] font-extrabold leading-[1.06] tracking-[-0.02em] sm:text-[34px]">{f.title}</h3>
                <p className={cn('max-w-[460px] text-body-m', f.sub)}>{f.body}</p>
              </div>
              <ul className="mt-6 flex flex-wrap gap-2">
                {f.tags.map((t) => (
                  <li key={t} className={cn('rounded-pill border-1.5 px-3.5 py-2 text-label-m transition-transform hover:-translate-y-0.5', f.tag)}>{t}</li>
                ))}
              </ul>
            </TiltCard>
          ))}
        </motion.div>
      </div>
    </section>
  );
}

/* ---------------- How it works (scroll-drawn wave) ---------------- */
const steps = [
  { n: '1', title: 'Drop your numbers', body: 'Percentile or rank, category, branch and where you are okay studying.' },
  { n: '2', title: 'See real options', body: 'Reach, Match and Safe groups, with the CAP evidence beside each college.' },
  { n: '3', title: 'Lock your list', body: 'Tweak it in plain language, then export the exact list you are looking at.' },
];

export function HowItWorks() {
  const ref = useRef<HTMLElement>(null);
  const { scrollYProgress } = useScroll({ target: ref, offset: ['start 80%', 'end 60%'] });
  const draw = useTransform(scrollYProgress, [0, 1], [0, 1]);
  const W = 1280, A = 10, L = 160;
  const d = Array.from({ length: W + 1 }, (_, x) => `${x ? 'L' : 'M'}${x} ${20 - A * Math.sin((x / L) * 2 * Math.PI)}`).join(' ');

  return (
    <section id="how" ref={ref} className="relative overflow-hidden bg-ink px-4 py-20 text-paper sm:px-8 lg:px-16 lg:py-28">
      <div className="pointer-events-none absolute -right-40 -top-32 h-[460px] w-[520px] rounded-full bg-ink-3 blur-[80px]" aria-hidden />
      <div className="relative mx-auto max-w-content">
        <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
          <Reveal>
            <h2 className="font-display text-m-h1 font-extrabold tracking-[-0.03em] sm:text-[48px] lg:text-[56px]">Three steps. Zero spreadsheets.</h2>
          </Reveal>
          <Reveal delay={0.1}><p className="hidden font-hand text-[30px] text-volt sm:block lg:-rotate-2">yes, it really is this simple</p></Reveal>
        </div>

        <svg viewBox="0 0 1280 40" className="mt-12 hidden w-full lg:block" aria-hidden>
          <motion.path d={d} fill="none" stroke="#F2C94C" strokeWidth={3} strokeDasharray="2 10" strokeLinecap="round" style={{ pathLength: draw }} />
        </svg>

        <motion.ol variants={stagger(0.15)} initial="hidden" whileInView="show" viewport={inView} className="relative mt-10 grid gap-10 lg:mt-0 lg:grid-cols-3 lg:gap-20">
          <span className="absolute bottom-6 left-6 top-6 w-px border-l-2 border-dashed border-volt/60 lg:hidden" aria-hidden />
          {steps.map((s) => (
            <motion.li key={s.n} variants={fadeUp} className="relative flex flex-col gap-3 pl-14 lg:pl-0">
              <span className="absolute left-0 top-0 font-serif text-[64px] italic leading-none text-paper/30 lg:static lg:text-[170px] lg:leading-[150px]" aria-hidden>{s.n}</span>
              <h3 className="font-display text-[28px] font-bold tracking-[-0.02em] sm:text-[32px]"><span className="sr-only">Step {s.n}: </span>{s.title}</h3>
              <p className="max-w-[340px] text-body-l text-muted-dark">{s.body}</p>
            </motion.li>
          ))}
        </motion.ol>
      </div>
    </section>
  );
}

/* ---------------- Receipts (neo-brutal cards) ---------------- */
const receipts = [
  { n: '01', title: 'Year + round on every cutoff', body: 'Same branch, same category, same round. No quiet swaps between GOPENS and GOPENH.', bg: 'bg-iris-light' },
  { n: '02', title: 'Predictions wear a label', body: 'Predicted numbers never pose as official cutoffs, and the model can say it does not know.', bg: 'bg-volt' },
  { n: '03', title: 'No data? We say so.', body: 'Colleges without a verified cutoff still show up. The cutoff simply reads unavailable.', bg: 'bg-white' },
];

export function Receipts() {
  return (
    <section className="bg-paper px-4 py-20 sm:px-8 lg:px-16 lg:py-28">
      <div className="mx-auto max-w-content">
        <Reveal><p className="eyebrow">Data you can check</p></Reveal>
        <Reveal delay={0.05}>
          <h2 className="mt-4 font-display text-m-h1 font-extrabold tracking-[-0.03em] sm:text-[52px] lg:text-[60px]">
            We show our <Accent className="text-iris text-[1.17em]">work</Accent>.
          </h2>
        </Reveal>
        <motion.div variants={stagger(0.12)} initial="hidden" whileInView="show" viewport={inView} className="mt-10 grid items-stretch gap-6 lg:mt-14 lg:grid-cols-3">
          {receipts.map((r) => (
            <motion.article
              key={r.n} variants={fadeUp}
              whileHover={{ x: -2, y: -2, boxShadow: '7px 7px 0 0 #14261C' }}
              whileTap={{ x: 5, y: 5, boxShadow: '0 0 0 0 #14261C' }}
              initial={{ boxShadow: '5px 5px 0 0 #14261C' }}
              className={cn('flex flex-col gap-3 rounded-28 border-2 border-ink p-7', r.bg)}
            >
              <span className="font-display text-h4 font-extrabold text-ink/50">{r.n}</span>
              <h3 className="font-display text-[26px] font-extrabold leading-[1.08] tracking-[-0.015em]">{r.title}</h3>
              <p className="text-body-m text-ink/80">{r.body}</p>
            </motion.article>
          ))}
        </motion.div>
      </div>
    </section>
  );
}

/* ---------------- FAQ ---------------- */
export function FAQ() {
  const [open, setOpen] = useState(0);
  return (
    <section id="faq" className="bg-paper-2 px-4 py-20 sm:px-8 lg:px-16 lg:py-28">
      <div className="mx-auto grid max-w-content gap-10 lg:grid-cols-[480px_1fr] lg:gap-20">
        <div>
          <Reveal>
            <h2 className="font-display text-m-h1 font-extrabold tracking-[-0.03em] sm:text-[48px] lg:text-[52px]">
              FAQs, answered like a <Accent className="text-iris text-[1.15em]">human</Accent>.
            </h2>
          </Reveal>
          <p className="mt-8 hidden -rotate-2 font-hand text-[28px] text-ink lg:block">no legal-speak, promise</p>
        </div>
        <div className="flex flex-col gap-3.5">
          {faqs.map((f, i) => {
            const isOpen = open === i;
            return (
              <motion.div key={f.q} layout transition={{ duration: 0.35, ease: ease.inOut }}
                className={cn('overflow-hidden rounded-lg px-6 py-5 transition-colors', isOpen ? 'border-2 border-ink bg-white' : 'border-1.5 border-ink/30 bg-white/60')}>
                <h3>
                  <button type="button" aria-expanded={isOpen} aria-controls={`faq-${i}`} onClick={() => setOpen(isOpen ? -1 : i)} className="flex w-full items-center justify-between gap-4 text-left">
                    <span className="font-display text-[20px] font-bold tracking-[-0.01em] sm:text-[22px]">{f.q}</span>
                    <motion.span animate={{ rotate: isOpen ? 45 : 0 }} transition={{ duration: 0.25 }} className="shrink-0 text-iris"><Icon name="plus" size={24} /></motion.span>
                  </button>
                </h3>
                <AnimatePresence initial={false}>
                  {isOpen && (
                    <motion.div id={`faq-${i}`} initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.35, ease: ease.inOut }}>
                      <p className="pt-3 text-body-m text-muted">{f.a}</p>
                    </motion.div>
                  )}
                </AnimatePresence>
              </motion.div>
            );
          })}
        </div>
      </div>
    </section>
  );
}

/* ---------------- Final CTA ---------------- */
export function FinalCTA() {
  return (
    <section className="bg-paper px-4 py-16 sm:px-8 lg:px-16 lg:py-20">
      <motion.div initial={{ scale: 0.96, opacity: 0 }} whileInView={{ scale: 1, opacity: 1 }} viewport={inView} transition={{ duration: 0.7, ease: ease.out }}
        className="relative mx-auto max-w-content overflow-hidden rounded-[32px] bg-ink p-7 sm:rounded-[48px] sm:p-12 lg:p-16">
        <div className="pointer-events-none absolute -right-20 -top-20 h-[420px] w-[420px] rounded-full bg-iris/40 blur-[110px]" aria-hidden />
        <div className="pointer-events-none absolute -bottom-24 right-20 h-[240px] w-[240px] animate-glow rounded-full bg-volt/80 blur-[60px]" aria-hidden />
        <h2 className="relative max-w-[760px] font-display text-[34px] font-extrabold leading-[1.04] tracking-[-0.03em] text-paper sm:text-[48px] lg:text-[58px]">
          Get your list <Accent className="text-volt text-[1.17em]">ready</Accent> before CAP gets chaotic.
        </h2>
        <div className="relative mt-8 flex flex-col gap-3 sm:flex-row lg:mt-10">
          <Button arrow to="/signup" className="animate-pulse-glow w-full sm:w-auto">Start exploring colleges</Button>
          <Button variant="ghost" href="#faq" className="w-full sm:w-auto">Download guide</Button>
        </div>
      </motion.div>
    </section>
  );
}

/* ---------------- Footer ---------------- */
export function Footer() {
  return (
    <footer className="bg-ink px-4 py-14 text-paper sm:px-8 lg:px-16">
      <div className="mx-auto flex max-w-content flex-col gap-8">
        <div className="flex flex-col justify-between gap-6 lg:flex-row lg:items-center">
          <Logo theme="onDark" />
          <nav className="flex flex-wrap gap-x-7 gap-y-3 text-label-l text-muted-dark" aria-label="Footer">
            <a href="/#product" className="hover:text-volt">Home</a>
            <Link to="/parents" className="hover:text-volt">For Parents</Link>
            <a href="/#features" className="hover:text-volt">Features</a>
            <a href="/#how" className="hover:text-volt">How it works</a>
            <a href="/#faq" className="hover:text-volt">FAQs</a>
          </nav>
        </div>
        <p className="max-w-[1000px] text-body-s text-muted-dark">
          Plan. Predict. Get in. Predictions are decision support, not admission guarantees. Confirm everything on official Maharashtra CET Cell and CAP sources.
        </p>
      </div>
    </footer>
  );
}
