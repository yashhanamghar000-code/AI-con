/** Small building blocks for the admin panel (English only: it is an internal tool). */
import { useCallback, useEffect, useState, type ReactNode } from 'react';
import { cn } from '@/lib/cn';

export function useLoad<T>(fn: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const load = useCallback(() => {
    setLoading(true);
    setError('');
    fn().then(setData).catch((e: Error) => setError(e.message)).finally(() => setLoading(false));
  }, deps);
  useEffect(() => { load(); }, [load]);
  return { data, error, loading, reload: load, setData };
}

export function fmtDate(v?: string | null): string {
  if (!v) return '—';
  const d = new Date(v.endsWith('Z') || v.includes('+') ? v : `${v}Z`);
  if (Number.isNaN(d.getTime())) return v;
  return d.toLocaleString('en-IN', { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}

export function PageTitle({ title, sub, action }: { title: string; sub?: string; action?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="font-display text-[28px] font-extrabold tracking-[-0.02em] text-ink">{title}</h1>
        {sub && <p className="mt-1 max-w-2xl text-body-s text-muted">{sub}</p>}
      </div>
      {action}
    </div>
  );
}

export function Card({ title, children, className, action }: { title?: string; children: ReactNode; className?: string; action?: ReactNode }) {
  return (
    <section className={cn('rounded-20 border border-line bg-white p-5 shadow-card', className)}>
      {(title || action) && (
        <div className="mb-3 flex items-center justify-between gap-2">
          {title && <h2 className="text-label-strong text-ink">{title}</h2>}
          {action}
        </div>
      )}
      {children}
    </section>
  );
}

export function Stat({ label, value, hint, tone }: { label: string; value: ReactNode; hint?: string; tone?: 'good' | 'bad' }) {
  return (
    <div className="rounded-18 border border-line bg-white p-4">
      <p className="font-mono text-mono-s uppercase text-muted">{label}</p>
      <p className={cn('mt-1 font-display text-[30px] font-extrabold leading-none', tone === 'bad' ? 'text-[#B4471F]' : tone === 'good' ? 'text-iris' : 'text-ink')}>{value}</p>
      {hint && <p className="mt-1 text-body-xs text-muted">{hint}</p>}
    </div>
  );
}

export function Btn({ children, tone = 'dark', className, ...p }: { tone?: 'dark' | 'light' | 'danger' | 'volt' } & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  const tones = {
    dark: 'bg-ink text-paper hover:bg-ink-2',
    light: 'border border-line bg-white text-ink hover:border-ink',
    danger: 'bg-[#B4471F] text-paper hover:bg-[#963a19]',
    volt: 'bg-volt text-ink hover:bg-volt-dark',
  };
  return (
    <button type="button" {...p} className={cn('inline-flex h-10 items-center justify-center gap-2 rounded-pill px-4 text-label-m font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-40', tones[tone], className)}>
      {children}
    </button>
  );
}

export function Input({ label, className, ...p }: { label?: string } & React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <label className={cn('flex flex-col gap-1.5 text-label-s font-semibold text-ink-2', className)}>
      {label}
      <input {...p} className="h-10 rounded-12 border border-line bg-white px-3 text-body-s font-normal text-ink outline-none focus:border-ink" />
    </label>
  );
}

export function TextArea({ label, className, ...p }: { label?: string } & React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <label className={cn('flex flex-col gap-1.5 text-label-s font-semibold text-ink-2', className)}>
      {label}
      <textarea {...p} className="min-h-[72px] rounded-12 border border-line bg-white px-3 py-2 text-body-s font-normal text-ink outline-none focus:border-ink" />
    </label>
  );
}

export function Select({ label, options, className, ...p }: { label?: string; options: { value: string; label: string }[] } & React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <label className={cn('flex flex-col gap-1.5 text-label-s font-semibold text-ink-2', className)}>
      {label}
      <select {...p} className="h-10 rounded-12 border border-line bg-white px-3 text-body-s font-normal text-ink outline-none focus:border-ink">
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </label>
  );
}

export function Toggle({ on, onChange, label, disabled }: { on: boolean; onChange: (v: boolean) => void; label: string; disabled?: boolean }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      aria-label={label}
      disabled={disabled}
      onClick={() => onChange(!on)}
      className={cn('relative inline-flex h-7 w-12 shrink-0 items-center rounded-pill transition-colors disabled:opacity-40', on ? 'bg-iris' : 'bg-line')}
    >
      <span className={cn('inline-block h-5 w-5 rounded-full bg-white shadow transition-transform', on ? 'translate-x-6' : 'translate-x-1')} />
    </button>
  );
}

export function Badge({ children, tone = 'neutral' }: { children: ReactNode; tone?: 'neutral' | 'good' | 'warn' | 'bad' | 'info' }) {
  const tones = {
    neutral: 'bg-paper-2 text-ink-2', good: 'bg-mint-light text-ink', warn: 'bg-volt/30 text-ink',
    bad: 'bg-coral-light text-[#8A3414]', info: 'bg-sky-light text-ink',
  };
  return <span className={cn('inline-flex items-center rounded-pill px-2.5 py-0.5 text-label-s font-semibold', tones[tone])}>{children}</span>;
}

export function ErrorBox({ msg }: { msg?: string }) {
  if (!msg) return null;
  return <p role="alert" className="rounded-12 bg-coral-light p-3 text-body-s text-ink">{msg}</p>;
}

export function Notice({ msg }: { msg?: string }) {
  if (!msg) return null;
  return <p role="status" className="rounded-12 bg-mint-light p-3 text-body-s text-ink">{msg}</p>;
}

export function Loading() {
  return <p className="p-6 text-body-s text-muted">Loading…</p>;
}

export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/50 p-4" onClick={onClose}>
      <div role="dialog" aria-modal="true" aria-label={title} className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-20 bg-white p-6 shadow-float" onClick={(e) => e.stopPropagation()}>
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-h5 text-ink">{title}</h2>
          <button type="button" aria-label="Close" onClick={onClose} className="rounded-pill px-2 text-label-m text-muted hover:bg-paper">✕</button>
        </div>
        {children}
      </div>
    </div>
  );
}

/** Bar chart for counts per day (last N days, missing days shown as 0). */
export function DayBars({ data, days, label }: { data: Record<string, number>; days: number; label: string }) {
  const keys: string[] = [];
  const now = new Date();
  for (let i = days - 1; i >= 0; i--) {
    const d = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() - i));
    keys.push(d.toISOString().slice(0, 10));
  }
  const values = keys.map((k) => data[k] || 0);
  const max = Math.max(1, ...values);
  const total = values.reduce((a, b) => a + b, 0);
  return (
    <div>
      <p className="mb-2 text-body-xs text-muted">{label}: <b className="text-ink">{total}</b> in {days} days</p>
      <div className="flex h-28 items-end gap-1" role="img" aria-label={`${label} per day`}>
        {values.map((v, i) => (
          <div key={keys[i]} className="group relative flex-1">
            <div className="rounded-t-[4px] bg-iris/80 group-hover:bg-ink" style={{ height: `${Math.max(2, (v / max) * 104)}px` }} />
            <span className="pointer-events-none absolute -top-6 left-1/2 hidden -translate-x-1/2 whitespace-nowrap rounded bg-ink px-1.5 py-0.5 text-[11px] text-paper group-hover:block">
              {keys[i].slice(5)}: {v}
            </span>
          </div>
        ))}
      </div>
      <div className="mt-1 flex justify-between text-[11px] text-muted"><span>{keys[0].slice(5)}</span><span>{keys[keys.length - 1].slice(5)}</span></div>
    </div>
  );
}

export function Pager({ page, total, pageSize, onPage }: { page: number; total: number; pageSize: number; onPage: (p: number) => void }) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  return (
    <div className="mt-3 flex items-center justify-between text-body-xs text-muted">
      <span>{total} total</span>
      <div className="flex items-center gap-2">
        <Btn tone="light" disabled={page <= 1} onClick={() => onPage(page - 1)}>← Prev</Btn>
        <span>Page {page} of {pages}</span>
        <Btn tone="light" disabled={page >= pages} onClick={() => onPage(page + 1)}>Next →</Btn>
      </div>
    </div>
  );
}
