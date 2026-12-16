import { Link } from 'react-router-dom';
import { cn } from '@/lib/cn';
import { homeRoute } from '@/lib/routes';

/** Admiro mark: an "A" wearing a graduation cap with a yellow tassel (logo option 3). */
export function LogoMark({ theme = 'onLight', size = 40 }: { theme?: 'onLight' | 'onDark'; size?: number }) {
  const dark = theme === 'onDark';
  const cap = dark ? '#F6F0E3' : '#1F3A2B';
  const letter = dark ? '#9CC17E' : '#5E7F4A';
  return (
    <svg width={size} height={size} viewBox="0 0 100 100" fill="none" aria-hidden="true">
      <path d="M30 88 L50 40 L70 88" stroke={letter} strokeWidth="13" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M39 70 H61" stroke={letter} strokeWidth="10" strokeLinecap="round" />
      <path d="M50 10 L86 24 L50 38 L14 24 Z" fill={cap} />
      <path d="M76 28 V46" stroke="#F2C94C" strokeWidth="4" strokeLinecap="round" />
      <circle cx="76" cy="49" r="5" fill="#F2C94C" />
    </svg>
  );
}

export function Logo({ theme = 'onLight', className, to }: { theme?: 'onLight' | 'onDark'; className?: string; to?: string }) {
  const target = to ?? homeRoute();
  return (
    <Link
      to={target}
      className={cn('flex items-center gap-2.5 rounded-md focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-iris', className)}
      aria-label="Admiro home"
    >
      <LogoMark theme={theme} />
      <span className={cn('font-display text-[25px] font-extrabold leading-none tracking-[-0.04em]', theme === 'onDark' ? 'text-[#F6F0E3]' : 'text-[#1F3A2B]')}>
        Admiro
      </span>
    </Link>
  );
}
