import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { cn } from '@/lib/cn';
import { LANGS, normalizeLang, translate, type Lang, type StringKey } from '@/lib/strings';
import type { Tier } from '@/lib/api';

export type { Lang, StringKey } from '@/lib/strings';

const LANG_KEY = 'admiro_language';

type Ctx = {
  lang: Lang;
  setLang: (l: Lang) => void;
  t: (key: StringKey, vars?: Record<string, string | number>) => string;
  tierLabel: (tier: Tier) => string;
};

const LanguageContext = createContext<Ctx | null>(null);

function initialLang(): Lang {
  try {
    const fromUrl = new URLSearchParams(window.location.search).get('lang');
    if (fromUrl) return normalizeLang(fromUrl);
    return normalizeLang(localStorage.getItem(LANG_KEY));
  } catch {
    return 'en';
  }
}

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(initialLang);

  useEffect(() => {
    document.documentElement.lang = lang === 'en' ? 'en-IN' : `${lang}-IN`;
  }, [lang]);

  const setLang = useCallback((l: Lang) => {
    setLangState(l);
    try {
      localStorage.setItem(LANG_KEY, l);
    } catch {
      // private mode: keep in memory
    }
  }, []);

  const value = useMemo<Ctx>(
    () => ({
      lang,
      setLang,
      t: (key, vars) => translate(lang, key, vars),
      tierLabel: (tier) => translate(lang, `tier.${tier}` as StringKey),
    }),
    [lang, setLang],
  );
  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
}

export function useLanguage(): Ctx {
  const ctx = useContext(LanguageContext);
  if (!ctx) throw new Error('useLanguage must be inside LanguageProvider');
  return ctx;
}

/** Segmented `EN | मराठी | हिंदी` pill. */
export function LanguageSwitcher({ dark = false, className }: { dark?: boolean; className?: string }) {
  const { lang, setLang, t } = useLanguage();
  return (
    <div
      role="radiogroup"
      aria-label={t('common.language')}
      className={cn(
        'inline-flex shrink-0 items-center rounded-full border p-[3px]',
        dark ? 'border-ink-3 bg-ink-2' : 'border-line bg-white',
        className,
      )}
    >
      {LANGS.map((l) => {
        const on = l.code === lang;
        return (
          <button
            key={l.code}
            type="button"
            role="radio"
            aria-checked={on}
            onClick={() => setLang(l.code)}
            className={cn(
              'rounded-full px-2.5 py-1 text-[12px] font-bold leading-none transition-colors',
              on ? (dark ? 'bg-volt text-ink' : 'bg-ink text-paper') : dark ? 'text-muted-dark hover:text-paper' : 'text-muted hover:text-ink',
            )}
          >
            {l.label}
          </button>
        );
      })}
    </div>
  );
}
