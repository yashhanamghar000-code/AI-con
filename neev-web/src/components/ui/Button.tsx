import { motion } from 'framer-motion';
import { Link } from 'react-router-dom';
import type { ReactNode } from 'react';
import { cn } from '@/lib/cn';
import { Icon } from './Icon';

type Variant = 'primary' | 'dark' | 'outline' | 'light' | 'ghost';
type Size = 'L' | 'M';

const variants: Record<Variant, string> = {
  primary: 'bg-volt text-ink hover:bg-volt-dark hover:shadow-glow disabled:bg-paper-2 disabled:text-muted-dark disabled:shadow-none',
  dark: 'bg-ink text-paper hover:bg-ink-2 disabled:bg-ink-3 disabled:text-muted',
  outline: 'border-1.5 border-ink text-ink hover:bg-ink hover:text-paper disabled:border-line disabled:text-muted-dark',
  light: 'bg-paper text-ink hover:bg-white disabled:opacity-50',
  ghost: 'border-1.5 border-paper/40 text-paper hover:border-paper hover:bg-paper/5 disabled:opacity-40',
};
const sizes: Record<Size, string> = {
  L: 'h-14 px-7 text-label-l',
  M: 'h-11 px-5 text-label-m',
};

type Props = {
  children: ReactNode;
  variant?: Variant;
  size?: Size;
  arrow?: boolean;
  to?: string;
  href?: string;
  onClick?: () => void;
  type?: 'button' | 'submit';
  disabled?: boolean;
  loading?: boolean;
  full?: boolean;
  className?: string;
};

export function Button({ children, variant = 'primary', size = 'L', arrow, to, href, onClick, type = 'button', disabled, loading, full, className }: Props) {
  const cls = cn(
    'group inline-flex select-none items-center justify-center gap-2.5 rounded-pill font-sans transition-colors duration-200',
    variants[variant], sizes[size], full && 'w-full', disabled && 'pointer-events-none', className,
  );
  const inner = loading ? (
    <span className="flex gap-1.5" aria-label="Loading">
      {[0, 1, 2].map((i) => (
        <span key={i} className="h-2 w-2 animate-typing rounded-full bg-current" style={{ animationDelay: `${i * 0.15}s` }} />
      ))}
    </span>
  ) : (
    <>
      {children}
      {arrow && <Icon name="arrow-right" size={size === 'L' ? 20 : 18} className="transition-transform duration-200 group-hover:translate-x-[3px]" />}
    </>
  );
  const tap = { whileTap: { scale: 0.97 }, transition: { type: 'spring' as const, stiffness: 420, damping: 30 } };
  if (to) return <motion.span {...tap} className={cn('inline-flex', full && 'w-full')}><Link to={to} className={cls}>{inner}</Link></motion.span>;
  if (href) return <motion.span {...tap} className={cn('inline-flex', full && 'w-full')}><a href={href} className={cls}>{inner}</a></motion.span>;
  return (
    <motion.button {...tap} type={type} onClick={onClick} disabled={disabled || loading} className={cls}>
      {inner}
    </motion.button>
  );
}
