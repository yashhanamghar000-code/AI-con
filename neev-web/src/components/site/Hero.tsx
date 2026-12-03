import { motion, useReducedMotion } from 'framer-motion';
import { Button } from '@/components/ui/Button';
import { Icon } from '@/components/ui/Icon';
import { AIAvatar, CountUp, ProgressBar, TierBadge } from '@/components/ui/atoms';
import { bouncy, ease } from '@/lib/motion';
import { CollegeCardMock } from '@/components/app/CollegeCard';

const line = { hidden: { opacity: 0, y: 28 }, show: { opacity: 1, y: 0, transition: { duration: 0.7, ease: ease.out } } };

export function Hero() {
  return (
    <section className="relative -mt-[88px] overflow-hidden bg-ink pt-[88px] text-paper sm:-mt-[96px] sm:pt-[96px]">
      <div className="mx-auto grid max-w-content gap-10 px-4 pb-16 pt-14 sm:px-8 lg:grid-cols-[1.1fr_1fr] lg:gap-8 lg:px-16 lg:pb-24 lg:pt-16">
        {/* copy */}
        <motion.div initial="hidden" animate="show" transition={{ staggerChildren: 0.08 }} className="flex max-w-copy flex-col gap-6 lg:gap-8 lg:pt-10">
          <motion.div variants={line} className="flex w-fit items-center gap-2.5 rounded-pill border border-ink-3 bg-ink-2 py-2 pl-2.5 pr-4">
            <span className="rounded-pill bg-volt px-2 py-[3px] font-mono text-mono-s uppercase text-ink">New</span>
            <span className="text-label-m">AI admission consultant for MHT-CET 2026</span>
          </motion.div>

          <motion.h1 variants={line} className="font-display text-m-display font-extrabold sm:text-[72px] sm:leading-[0.96] lg:text-display-xl">
            Your college journey. Finally,{' '}
            <motion.span
              initial={{ opacity: 0, rotate: -4, y: 20 }}
              animate={{ opacity: 1, rotate: 0, y: 0 }}
              transition={{ delay: 0.55, duration: 0.7, ease: ease.out }}
              className="inline-block font-serif font-normal italic tracking-[-0.02em] text-volt"
            >
              figured out.
            </motion.span>
          </motion.h1>

          <motion.p variants={line} className="max-w-[560px] text-body-l text-muted-dark sm:text-body-xl">
            Meet Neev, your AI admission consultant. Personalised college shortlists, expert-style guidance, CAP round support and document checklists — all in one place.
          </motion.p>

          <motion.div variants={line} className="flex flex-col gap-3 sm:flex-row">
            <Button arrow to="/signup" className="w-full sm:w-auto">Start your journey</Button>
            <Button variant="ghost" href="#product" className="w-full sm:w-auto">Explore Neev</Button>
          </motion.div>

          <motion.ul variants={line} className="flex flex-col gap-3 pt-2 sm:flex-row sm:flex-wrap sm:gap-x-7">
            {[['shield', 'Guidance, not guarantees'], ['layers', 'Built on historical admission data'], ['users', 'For students & parents']].map(([ic, t]) => (
              <li key={t} className="flex items-center gap-2 text-label-m text-muted-dark">
                <Icon name={ic as 'shield'} size={18} />{t}
              </li>
            ))}
          </motion.ul>
        </motion.div>

        {/* composition */}
        <Composition />
      </div>
    </section>
  );
}

function Composition() {
  const reduce = useReducedMotion();
  const floatAnim = (delay: number) => (reduce ? {} : { y: [0, -8, 0], transition: { duration: 6, repeat: Infinity, ease: 'easeInOut' as const, delay } });
  return (
    <div className="relative mx-auto h-[560px] w-full max-w-[420px] scale-[0.9] sm:h-[640px] sm:scale-100 lg:h-[700px] lg:max-w-[600px]" aria-hidden>
      {/* glow */}
      <div className="absolute left-[18%] top-[18%] h-[300px] w-[300px] animate-glow rounded-full bg-iris blur-[120px] lg:h-[420px] lg:w-[420px] lg:blur-[160px]" />

      {/* slabs — "The Step" */}
      {[
        { cls: 'left-[3%] top-[84%] w-[96%] bg-paper', label: 'YOUR MARKS', delay: 0.9 },
        { cls: 'left-[20%] top-[64%] w-[80%] bg-paper', label: 'YOUR OPTIONS', delay: 1.02 },
        { cls: 'left-[50%] top-[44%] w-[50%] bg-volt', label: 'YOUR NEXT MOVE', delay: 1.14 },
      ].map((s) => (
        <motion.div
          key={s.label}
          initial={{ opacity: 0, y: 60 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ ...bouncy, delay: s.delay }}
          className={`absolute h-[17%] rounded-28 ${s.cls} -translate-y-full`}
        >
          <span className="absolute bottom-3 left-6 font-mono text-mono-s uppercase text-muted">{s.label}</span>
        </motion.div>
      ))}

      {/* phone */}
      <motion.div
        initial={{ opacity: 0, y: 40, rotate: -2 }}
        animate={{ opacity: 1, y: 0, rotate: 0 }}
        transition={{ duration: 0.8, ease: ease.out, delay: 0.35 }}
        className="absolute left-[25%] top-[3%] w-[55%] rounded-[50px] border-[1.6px] border-ink bg-ink-3 p-[9.6px] shadow-phone"
      >
        <div className="relative overflow-hidden rounded-[40px] bg-paper px-4 pb-6 pt-9">
          <span className="absolute left-1/2 top-2 h-[25px] w-[90px] -translate-x-1/2 rounded-xl bg-ink" />
          <div className="flex flex-col gap-2.5 text-ink">
            <div>
              <p className="text-[9px] text-muted">Good evening,</p>
              <p className="font-display text-[17px] font-bold leading-tight">Aarav</p>
            </div>
            <div className="rounded-[16px] bg-ink p-3 text-paper">
              <p className="font-mono text-[7px] uppercase text-muted-dark">MHT-CET 2026 · SAMPLE</p>
              <p className="font-display text-[24px] font-bold leading-none"><CountUp to={92.4} decimals={2} /></p>
              <ProgressBar value={0.8} theme="dark" className="mt-2 !h-1.5" />
            </div>
            <div className="rounded-[16px] bg-volt p-3">
              <div className="flex items-center gap-1.5"><AIAvatar size={18} /><span className="text-[9px] font-semibold">Ask your admission co-pilot</span></div>
            </div>
            <div className="grid grid-cols-3 gap-1.5">
              {[['reach', 2], ['match', 5], ['safe', 4]].map(([t, n]) => (
                <div key={t as string} className="rounded-[12px] border border-line bg-white p-2">
                  <TierBadge tier={t as 'reach'} className="!h-4 !px-1.5 !text-[6px]" />
                  <p className="mt-1 font-display text-[16px] font-bold leading-none"><CountUp to={n as number} /></p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </motion.div>

      {/* floating chat bubble */}
      <motion.div
        initial={{ opacity: 0, scale: 0.9 }} animate={{ opacity: 1, scale: 1, ...floatAnim(0) }}
        transition={{ ...bouncy, delay: 0.6 }}
        className="absolute left-[-4%] top-[14%] flex w-[56%] items-start gap-2 rounded-bubble-ai border border-line bg-white p-3 shadow-float lg:w-[58%]"
      >
        <AIAvatar size={28} />
        <div>
          <p className="font-mono text-mono-s uppercase text-iris">Neev AI</p>
          <p className="text-body-s text-ink">With 92.40 and your Pune preference, you have 5 Match options. Want me to compare the top two?</p>
        </div>
      </motion.div>

      {/* floating college card */}
      <motion.div
        initial={{ opacity: 0, scale: 0.9, rotate: 10 }} animate={{ opacity: 1, scale: 1, rotate: 4, ...floatAnim(0.8) }}
        whileHover={{ rotate: 0, y: -8 }}
        transition={{ ...bouncy, delay: 0.75 }}
        className="absolute right-[-2%] top-[40%] hidden w-[270px] sm:block"
      >
        <CollegeCardMock />
      </motion.div>

      {/* float pill */}
      <motion.div
        initial={{ opacity: 0, scale: 0.9 }} animate={{ opacity: 1, scale: 1, ...floatAnim(1.6) }}
        transition={{ ...bouncy, delay: 0.9 }}
        className="absolute left-0 top-[88%] flex items-center gap-2.5 rounded-pill bg-white py-2.5 pl-2.5 pr-4 shadow-float"
      >
        <span className="flex h-7 w-7 items-center justify-center rounded-full bg-volt"><Icon name="check" size={14} /></span>
        <span className="text-label-strong text-ink">Profile ready · 3 tiers built</span>
      </motion.div>

      <motion.div initial={{ opacity: 0, scale: 0.8 }} animate={{ opacity: 1, scale: 1 }} transition={{ ...bouncy, delay: 1 }} className="absolute right-[12%] top-[8%]"><TierBadge tier="reach" className="scale-125" /></motion.div>
      <motion.div initial={{ opacity: 0, scale: 0.8 }} animate={{ opacity: 1, scale: 1 }} transition={{ ...bouncy, delay: 1.1 }} className="absolute left-[14%] top-[78%]"><TierBadge tier="safe" className="scale-125" /></motion.div>

      <p className="absolute bottom-[-4px] right-[6%] font-mono text-mono-s uppercase text-muted-dark">Sample data · illustrative UI</p>
    </div>
  );
}
