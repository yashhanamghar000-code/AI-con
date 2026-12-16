import AsyncStorage from '@react-native-async-storage/async-storage';
import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { Pressable, StyleSheet, Text, View, type StyleProp, type ViewStyle } from 'react-native';
import { Theme, type Tier } from '@/constants/Theme';
import { LANGS, normalizeLang, translate, type Lang, type StringKey } from '@/lib/strings';

export type { Lang, StringKey } from '@/lib/strings';

const LANG_KEY = 'admiro_app_language';

type Ctx = {
  lang: Lang;
  setLang: (l: Lang) => void;
  t: (key: StringKey, vars?: Record<string, string | number>) => string;
  tierLabel: (tier: Tier) => string;
};

const LanguageContext = createContext<Ctx | null>(null);

let currentLang: Lang = 'en';
/** Current language for non-React callers (e.g. api.chat). */
export function getLanguage(): Lang {
  return currentLang;
}

export function LanguageProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<Lang>('en');

  useEffect(() => {
    AsyncStorage.getItem(LANG_KEY)
      .then((v) => {
        const l = normalizeLang(v);
        currentLang = l;
        setLangState(l);
      })
      .catch(() => {});
  }, []);

  const setLang = useCallback((l: Lang) => {
    currentLang = l;
    setLangState(l);
    AsyncStorage.setItem(LANG_KEY, l).catch(() => {});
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
export function LanguageSwitcher({ dark = false, style }: { dark?: boolean; style?: StyleProp<ViewStyle> }) {
  const { lang, setLang, t } = useLanguage();
  return (
    <View
      accessibilityRole="radiogroup"
      accessibilityLabel={t('common.language')}
      style={[styles.pill, dark && styles.pillDark, style]}
    >
      {LANGS.map((l) => {
        const on = l.code === lang;
        return (
          <Pressable
            key={l.code}
            accessibilityRole="radio"
            accessibilityState={{ selected: on }}
            onPress={() => setLang(l.code)}
            style={[styles.seg, on && (dark ? styles.segOnDark : styles.segOn)]}
            hitSlop={4}
          >
            <Text style={[styles.segText, dark && styles.segTextDark, on && (dark ? styles.segTextOnDark : styles.segTextOn)]}>
              {l.label}
            </Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  pill: {
    flexDirection: 'row',
    alignSelf: 'flex-start',
    backgroundColor: Theme.white,
    borderRadius: 999,
    borderWidth: 1,
    borderColor: Theme.line,
    padding: 3,
  },
  pillDark: { backgroundColor: Theme.ink2, borderColor: Theme.ink3 },
  seg: { paddingHorizontal: 10, paddingVertical: 5, borderRadius: 999 },
  segOn: { backgroundColor: Theme.ink },
  segOnDark: { backgroundColor: Theme.volt },
  segText: { fontSize: 12, fontWeight: '700', color: Theme.muted },
  segTextDark: { color: Theme.mutedDark },
  segTextOn: { color: Theme.paper },
  segTextOnDark: { color: Theme.ink },
});
