import { animate, motion, useInView, useReducedMotion } from 'framer-motion';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { cn } from '@/lib/cn';
import { ease, fadeUp, inView } from '@/lib/motion';
import type { DocStatus, Tier } from '@/lib/api';
import { useLanguage, type StringKey } from '@/lib/i18n';
import { Icon, type IconName } from './Icon';

/* ---------- Tier badge ---------- */
const tierStyle: Record<Tier, { bg: string; fg: string; label: string }> = {
  reach: { bg: 'bg-iris', fg: 'text-white', label: 'Reach' },
  match: { bg: 'bg-volt', fg: 'text-ink', label: 'Match' },
  safe: { bg: 'bg-mint', fg: 'text-ink', label: 'Safe' },
  unavailable: { bg: 'bg-paper-2', fg: 'text-muted', label: 'Prediction unavailable' },
};
export function TierBadge({ tier, className }: { tier: Tier; className?: string }) {
  const s = tierStyle[tier];
  const { tierLabel } = useLanguage();
  return (
    <span className={cn('inline-flex h-[23px] items-center gap-1.5 whitespace-nowrap rounded-pill px-2.5 font-mono text-mono-s uppercase', s.bg, s.fg, className)}>
      <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden />
      {tierLabel(tier)}
    </span>
  );
}

/* ---------- Doc status ---------- */
const docStyle: Record<DocStatus, { bg: string; icon: IconName; label: string; text: string }> = {
  done: { bg: 'bg-mint-light', icon: 'check', label: 'Uploaded', text: 'text-ink' },
  pending: { bg: 'bg-coral-light', icon: 'clock', label: 'Pending', text: 'text-ink' },
  conditional: { bg: 'bg-sky-light', icon: 'info', label: 'If applicable', text: 'text-ink' },
  notNeeded: { bg: 'bg-paper-2', icon: 'x', label: 'Not needed', text: 'text-muted' },
};
export function DocStatusPill({ status }: { status: DocStatus }) {
  const s = docStyle[status];
  const { t } = useLanguage();
  return (
    <span className={cn('inline-flex h-6 items-center gap-1.5 whitespace-nowrap rounded-pill pl-2 pr-2.5 text-label-s', s.bg, s.text)}>
      <Icon name={s.icon} size={14} />
      {t(`docs.status.${status}` as StringKey)}
    </span>
  );
}

/* ---------- Chip ---------- */
export function Chip({ children, tone = 'dark', selected, onClick, icon }: { children: ReactNode; tone?: 'dark' | 'context' | 'filter' | 'add'; selected?: boolean; onClick?: () => void; icon?: IconName }) {
  const base = 'inline-flex items-center gap-1.5 rounded-pill px-3 py-[7px] text-label-s tap';
  const tones = {
    dark: 'bg-ink-3 border border-ink-3 text-paper',
    context: 'bg-iris-light text-ink',
    filter: selected ? 'bg-ink text-paper text-label-m' : 'bg-white border border-line text-ink text-label-m hover:border-ink',
    add: 'bg-white border border-iris-light text-iris text-label-m',
  };
  const cls = cn(base, tones[tone]);
  const content = <>{selected && tone === 'filter' && <Icon name="check" size={14} />}{icon && <Icon name={icon} size={14} />}{children}</>;
  return onClick ? <button type="button" onClick={onClick} aria-pressed={selected} className={cls}>{content}</button> : <span className={cls}>{content}</span>;
}

/* ---------- Prompt chip ---------- */
export function PromptChip({ children, onClick, theme = 'light' }: { children: ReactNode; onClick?: () => void; theme?: 'light' | 'dark' | 'selected' }) {
  const t = {
    light: 'bg-white border-line text-ink hover:border-ink',
    dark: 'bg-ink-2 border-ink-3 text-paper',
    selected: 'bg-ink border-ink text-paper',
  }[theme];
  return (
    <button type="button" onClick={onClick} className={cn('tap inline-flex min-h-[36px] shrink-0 whitespace-nowrap items-center gap-2 rounded-pill border px-3.5 py-1.5 text-label-s transition-colors', t)}>
      <Icon name="sparkle" size={14} className={theme === 'light' ? 'text-iris' : 'text-volt'} />
      {children}
    </button>
  );
}

/* ---------- Progress bar ---------- */
export function ProgressBar({ value, theme = 'light', className }: { value: number; theme?: 'light' | 'dark'; className?: string }) {
  return (
    <div className={cn('h-2 w-full overflow-hidden rounded-pill', theme === 'dark' ? 'bg-ink-3' : 'bg-paper-2', className)} role="progressbar" aria-valuenow={Math.round(value * 100)} aria-valuemin={0} aria-valuemax={100}>
      <motion.div className="h-full rounded-pill bg-volt" initial={{ width: 0 }} whileInView={{ width: `${Math.round(value * 100)}%` }} viewport={{ once: true }} transition={{ duration: 0.8, ease: ease.out }} />
    </div>
  );
}

/* ---------- Count up ---------- */
export function CountUp({ to, decimals = 0, suffix = '' }: { to: number; decimals?: number; suffix?: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  const seen = useInView(ref, { once: true });
  const reduce = useReducedMotion();
  const [v, setV] = useState(reduce ? to : 0);
  useEffect(() => {
    if (!seen || reduce) return;
    const c = animate(0, to, { duration: 1, ease: ease.out, onUpdate: (x) => setV(x) });
    return () => c.stop();
  }, [seen, to, reduce]);
  return <span ref={ref}>{v.toFixed(decimals)}{suffix}</span>;
}

/* ---------- Scroll reveal ---------- */
export function Reveal({ children, className, delay = 0 }: { children: ReactNode; className?: string; delay?: number }) {
  return (
    <motion.div className={className} variants={fadeUp} initial="hidden" whileInView="show" viewport={inView} transition={{ delay }}>
      {children}
    </motion.div>
  );
}

/* ---------- Icon button ---------- */
export function IconButton({ icon, label, onClick, className, tone = 'light' }: { icon: IconName; label: string; onClick?: () => void; className?: string; tone?: 'light' | 'volt' | 'ink' }) {
  const t = { light: 'bg-white border border-line text-ink', volt: 'bg-volt text-ink', ink: 'bg-ink text-paper' }[tone];
  return (
    <motion.button whileTap={{ scale: 0.92 }} type="button" onClick={onClick} aria-label={label} className={cn('tap flex h-10 w-10 shrink-0 items-center justify-center rounded-pill', t, className)}>
      <Icon name={icon} size={20} />
    </motion.button>
  );
}

/* ---------- AI avatar / typing ---------- */
export function AIAvatar({ size = 32 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" fill="none" aria-hidden>
      <rect width="32" height="32" rx="8" fill="#14261C" />
      <rect x="6" y="21" width="20" height="5" rx="1" fill="#F6F0E3" />
      <rect x="12" y="14.5" width="14" height="5" rx="1" fill="#F6F0E3" />
      <rect x="18.5" y="8" width="7.5" height="5" rx="1" fill="#F2C94C" />
    </svg>
  );
}
export function AITyping({ label = 'Admiro is checking cutoffs…' }: { label?: string }) {
  return (
    <div className="flex items-center gap-2.5" role="status" aria-live="polite">
      <AIAvatar />
      <div className="flex items-center gap-2 rounded-20 border border-line bg-white px-[18px] py-4">
        {[1, 0.6, 0.3].map((o, i) => (
          <span key={i} className="h-2 w-2 animate-typing rounded-full bg-iris" style={{ opacity: o, animationDelay: `${i * 0.15}s` }} />
        ))}
      </div>
      <span className="text-body-xs text-muted">{label}</span>
    </div>
  );
}

/* ---------- Segmented (sliding pill) ---------- */
export function Segmented<T extends string>({ value, onChange, options, id }: { value: T; onChange: (v: T) => void; options: { value: T; label: string }[]; id: string }) {
  return (
    <div className="flex gap-1 rounded-pill border border-line bg-white p-1" role="tablist">
      {options.map((o) => (
        <button key={o.value} role="tab" aria-selected={value === o.value} onClick={() => onChange(o.value)} className="tap relative h-[34px] flex-1 rounded-pill px-3 text-label-s">
          {value === o.value && <motion.span layoutId={`seg-${id}`} className="absolute inset-0 rounded-pill bg-ink" transition={{ type: 'spring', stiffness: 420, damping: 30 }} />}
          <span className={cn('relative z-10 transition-colors', value === o.value ? 'text-paper' : 'text-ink')}>{o.label}</span>
        </button>
      ))}
    </div>
  );
}
