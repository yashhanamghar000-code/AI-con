import { Link } from 'react-router-dom';
import { cn } from '@/lib/cn';
import { homeRoute } from '@/lib/routes';

/** Neev AI mark: three stacked pills (foundation) + a leaf, per neev-ai-logo.pdf */
export function LogoMark({ theme = 'onLight', size = 40 }: { theme?: 'onLight' | 'onDark'; size?: number }) {
  const dark = theme === 'onDark';
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" fill="none" aria-hidden="true">
      <rect x="5" y="29" width="30" height="7" rx="3.5" fill={dark ? '#F6F0E3' : '#1F3A2B'} />
      <rect x="9" y="20" width="22" height="7" rx="3.5" fill="#5E7F4A" />
      <rect x="13" y="11" width="14" height="7" rx="3.5" fill="#9CC17E" />
      <path d="M20 9C20 5 23 2.5 27.5 2.5C27.5 7 24.5 9.5 20 9Z" fill="#F2C94C" />
    </svg>
  );
}

export function Logo({ theme = 'onLight', className, to }: { theme?: 'onLight' | 'onDark'; className?: string; to?: string }) {
  const target = to ?? homeRoute();
  return (
    <Link
      to={target}
      className={cn('flex items-center gap-2.5 rounded-md focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-iris', className)}
      aria-label="Neev AI home"
    >
      <LogoMark theme={theme} />
      <span className={cn('font-display text-[25px] font-extrabold leading-none tracking-[-0.04em]', theme === 'onDark' ? 'text-[#F6F0E3]' : 'text-[#1F3A2B]')}>
        Neev AI
      </span>
    </Link>
  );
}
