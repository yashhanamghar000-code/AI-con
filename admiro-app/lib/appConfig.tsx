/**
 * App settings set by the Admiro team in the admin panel: maintenance ("stop app"), required update,
 * feature switches and announcements. Read from GET /api/config every minute, when the app comes to the
 * front, and at once when the server answers "maintenance" or "feature switched off".
 */
import AsyncStorage from '@react-native-async-storage/async-storage';
import React, { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react';
import { AppState, Linking, Platform, Pressable, StyleSheet, Text, View } from 'react-native';
import { Theme } from '@/constants/Theme';
import { api, onConfigStale, type AppConfig, type I18nText } from '@/lib/api';
import { LanguageSwitcher, useLanguage, type Lang } from '@/lib/i18n';

type Ctx = { config: AppConfig | null; feature: (key: string) => boolean; reload: () => void };
const AppConfigContext = createContext<Ctx>({ config: null, feature: () => true, reload: () => {} });

export function pickText(t: I18nText | undefined, lang: Lang): string {
  if (!t) return '';
  return t[lang] || t.en || t.mr || t.hi || '';
}

export function AppConfigProvider({ children }: { children: ReactNode }) {
  const [config, setConfig] = useState<AppConfig | null>(null);
  const reload = useCallback(() => {
    api.config().then(setConfig).catch(() => { /* offline: keep the last settings */ });
  }, []);

  useEffect(() => {
    reload();
    const timer = setInterval(reload, 60_000);
    const sub = AppState.addEventListener('change', (s) => { if (s === 'active') reload(); });
    const off = onConfigStale(reload);
    return () => { clearInterval(timer); sub.remove(); off(); };
  }, [reload]);

  // A feature is on unless the server said it is off (no config yet = don't hide anything).
  const feature = useCallback((key: string) => config?.features?.[key] !== false, [config]);
  return <AppConfigContext.Provider value={{ config, feature, reload }}>{children}</AppConfigContext.Provider>;
}

export function useAppConfig(): Ctx {
  return useContext(AppConfigContext);
}

/** Full-screen notice instead of the app while the team has stopped it, or this version is too old. */
export function AppGate({ children }: { children: ReactNode }) {
  const { config, reload } = useAppConfig();
  const { lang, t } = useLanguage();
  if (config?.maintenance?.enabled) {
    return (
      <Blocker icon="🛠️" title={t('app.maintenanceTitle')} body={pickText(config.maintenance.message, lang)} button={t('common.retry')} onPress={reload} />
    );
  }
  if (config?.app_version?.update_required) {
    const v = config.app_version;
    const url = Platform.OS === 'ios' ? v.store_url_ios : v.store_url_android;
    return (
      <Blocker icon="⬆️" title={t('app.updateTitle')} body={t('app.updateBody')} button={t('app.updateButton')}
        onPress={() => (url ? Linking.openURL(url).catch(() => {}) : reload())} />
    );
  }
  return <>{children}</>;
}

function Blocker({ icon, title, body, button, onPress }: { icon: string; title: string; body: string; button: string; onPress: () => void }) {
  return (
    <View style={styles.blocker}>
      <View style={{ alignSelf: 'flex-end' }}><LanguageSwitcher /></View>
      <View style={styles.blockerBody}>
        <Text style={{ fontSize: 56 }}>{icon}</Text>
        <Text style={styles.blockerTitle}>{title}</Text>
        <Text style={styles.blockerText}>{body}</Text>
        <Pressable style={styles.btn} onPress={onPress} accessibilityRole="button">
          <Text style={styles.btnText}>{button}</Text>
        </Pressable>
      </View>
    </View>
  );
}

const DISMISS_KEY = 'admiro_dismissed_notices';

/** Announcements from the admin panel, shown at the top of the home screen. */
export function AnnouncementBar() {
  const { config } = useAppConfig();
  const { lang, t } = useLanguage();
  const [dismissed, setDismissed] = useState<string[] | null>(null);

  useEffect(() => {
    AsyncStorage.getItem(DISMISS_KEY).then((v) => setDismissed(v ? JSON.parse(v) : [])).catch(() => setDismissed([]));
  }, []);

  if (dismissed === null) return null;
  const items = (config?.announcements || []).filter((a) => !dismissed.includes(a.id));
  if (!items.length) return null;
  const tone = { info: [Theme.skyLight, Theme.sky], warning: [Theme.coralLight, Theme.coral], success: [Theme.mintLight, Theme.mint] } as const;
  return (
    <View style={{ gap: 8 }}>
      {items.map((a) => {
        const [bg, border] = tone[a.level] || tone.info;
        return (
          <View key={a.id} style={[styles.notice, { backgroundColor: bg, borderColor: border }]}>
            <View style={{ flex: 1 }}>
              <Text style={styles.noticeTitle}>{pickText(a.title, lang)}</Text>
              {!!pickText(a.body, lang) && <Text style={styles.noticeBody}>{pickText(a.body, lang)}</Text>}
            </View>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={t('app.dismiss')}
              hitSlop={10}
              onPress={() => {
                const next = [...dismissed, a.id].slice(-50);
                setDismissed(next);
                AsyncStorage.setItem(DISMISS_KEY, JSON.stringify(next)).catch(() => {});
              }}
            >
              <Text style={styles.noticeX}>✕</Text>
            </Pressable>
          </View>
        );
      })}
    </View>
  );
}

/** Shown in place of a screen whose feature the team switched off. */
export function FeatureOff() {
  const { t } = useLanguage();
  return (
    <View style={styles.off}>
      <Text style={{ fontSize: 40 }}>⏸️</Text>
      <Text style={styles.offText}>{t('app.featureOff')}</Text>
    </View>
  );
}

/** Wrap a screen: renders FeatureOff when the given feature is switched off for the app. */
export function FeatureGate({ feature: key, children }: { feature: string; children: ReactNode }) {
  const { feature } = useAppConfig();
  return feature(key) ? <>{children}</> : <FeatureOff />;
}

const styles = StyleSheet.create({
  blocker: { flex: 1, backgroundColor: Theme.paper, padding: 24, paddingTop: 56 },
  blockerBody: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 14, maxWidth: 480, alignSelf: 'center' },
  blockerTitle: { fontSize: 28, fontWeight: '800', color: Theme.ink2, textAlign: 'center' },
  blockerText: { fontSize: 16, color: Theme.muted, textAlign: 'center', lineHeight: 23 },
  btn: { backgroundColor: Theme.ink, borderRadius: 999, paddingVertical: 14, paddingHorizontal: 28, marginTop: 8 },
  btnText: { color: Theme.paper, fontSize: 15, fontWeight: '700' },
  notice: { flexDirection: 'row', gap: 10, borderWidth: 1, borderRadius: 16, padding: 12, alignItems: 'flex-start' },
  noticeTitle: { fontSize: 14, fontWeight: '700', color: Theme.ink },
  noticeBody: { fontSize: 13, color: Theme.ink2, marginTop: 2, lineHeight: 18 },
  noticeX: { fontSize: 14, color: Theme.ink, fontWeight: '700' },
  off: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24, gap: 12, backgroundColor: Theme.paper },
  offText: { fontSize: 15, color: Theme.muted, textAlign: 'center', maxWidth: 320 },
});

/** Screen wrapper: `export default withAccess(withFeature('simulator', SimulatorScreen))`. */
export function withFeature<P extends object>(key: string, Screen: React.ComponentType<P>) {
  function Gated(props: P) {
    return (
      <FeatureGate feature={key}>
        <Screen {...props} />
      </FeatureGate>
    );
  }
  Gated.displayName = `withFeature(${key})`;
  return Gated;
}
