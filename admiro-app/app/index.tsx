import Ionicons from '@expo/vector-icons/Ionicons';
import { useRouter } from 'expo-router';
import React from 'react';
import { Image, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Theme } from '@/constants/Theme';
import { useAccess } from '@/lib/access';
import { LanguageSwitcher, useLanguage, type StringKey } from '@/lib/i18n';

const FEATURES: { icon: React.ComponentProps<typeof Ionicons>['name']; title: StringKey; body: StringKey }[] = [
  { icon: 'shield-checkmark-outline', title: 'landing.f1.title', body: 'landing.f1.body' },
  { icon: 'mic-outline', title: 'landing.f2.title', body: 'landing.f2.body' },
  { icon: 'document-text-outline', title: 'landing.f3.title', body: 'landing.f3.body' },
];

/** Illustrative only — the real list is computed from the student's own score after sign-in. */
const PREVIEW: { key: StringKey; n: number; bg: string; fg: string }[] = [
  { key: 'landing.preview.reach', n: 6, bg: Theme.iris, fg: Theme.white },
  { key: 'landing.preview.match', n: 9, bg: Theme.volt, fg: Theme.ink },
  { key: 'landing.preview.safe', n: 5, bg: Theme.mint, fg: Theme.ink },
];

export default function LandingScreen() {
  const router = useRouter();
  const { t } = useLanguage();
  const { signedIn, subscribed } = useAccess();

  const primary = () => {
    if (signedIn && subscribed) router.push('/(tabs)/home');
    else if (signedIn) router.push('/subscribe');
    else router.push('/auth');
  };
  const plans = () => router.push(signedIn ? '/subscribe' : '/auth');

  return (
    <SafeAreaView style={styles.safe} edges={['top', 'bottom']}>
      <ScrollView contentContainerStyle={styles.container} showsVerticalScrollIndicator={false}>
        {/* Top bar */}
        <View style={styles.topBar}>
          <View style={styles.brandRow}>
            <Image source={require('@/assets/images/logo.png')} style={styles.brandMark} accessibilityIgnoresInvertColors />
            <Text style={styles.brand}>Admiro.</Text>
          </View>
          <View style={styles.topRight}>
            <LanguageSwitcher />
            {!signedIn && (
              <Pressable onPress={() => router.push('/auth')} hitSlop={8} accessibilityRole="button">
                <Text style={styles.signIn}>{t('common.signIn')}</Text>
              </Pressable>
            )}
          </View>
        </View>

        {/* Hero */}
        <View style={styles.hero}>
          <Text style={styles.eyebrow}>{t('landing.eyebrow')}</Text>
          <Text style={styles.headline}>{t('landing.headline')}</Text>
          <Text style={styles.value}>{t('landing.value')}</Text>
          <View style={styles.ctaRow}>
            <Pressable style={styles.primaryBtn} onPress={primary} accessibilityRole="button">
              <Text style={styles.primaryText}>{signedIn && subscribed ? t('landing.resume') : t('common.getStarted')}</Text>
              <Ionicons name="arrow-forward" size={16} color={Theme.ink} />
            </Pressable>
            {!(signedIn && subscribed) && (
              <Pressable style={styles.secondaryBtn} onPress={plans} accessibilityRole="button">
                <Text style={styles.secondaryText}>{t('common.viewPlans')}</Text>
              </Pressable>
            )}
          </View>
        </View>

        {/* One compact preview card */}
        <View style={styles.preview}>
          <Text style={styles.previewLabel}>{t('landing.preview.label')}</Text>
          <View style={styles.previewRow}>
            {PREVIEW.map((p) => (
              <View key={p.key} style={styles.previewCell}>
                <View style={[styles.previewPill, { backgroundColor: p.bg }]}>
                  <Text style={[styles.previewPillText, { color: p.fg }]} numberOfLines={1}>
                    {t(p.key)}
                  </Text>
                </View>
                <Text style={styles.previewNum}>{p.n}</Text>
              </View>
            ))}
          </View>
        </View>

        {/* Three short highlights */}
        <View style={styles.features}>
          {FEATURES.map((f) => (
            <View key={f.title} style={styles.feature}>
              <View style={styles.featureIcon}>
                <Ionicons name={f.icon} size={18} color={Theme.ink} />
              </View>
              <View style={{ flex: 1 }}>
                <Text style={styles.featureTitle}>{t(f.title)}</Text>
                <Text style={styles.featureBody}>{t(f.body)}</Text>
              </View>
            </View>
          ))}
        </View>

        {/* Bottom CTA */}
        <View style={styles.bottom}>
          <View style={{ flex: 1 }}>
            <Text style={styles.bottomTitle}>{t('landing.bottom.title')}</Text>
            <Text style={styles.bottomBody}>{t('landing.bottom.body')}</Text>
          </View>
          <Pressable style={styles.bottomBtn} onPress={primary} accessibilityLabel={t('common.getStarted')}>
            <Ionicons name="arrow-forward" size={20} color={Theme.ink} />
          </Pressable>
        </View>

        <Text style={styles.footer}>{t('landing.footer')}</Text>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: Theme.paper },
  container: { paddingHorizontal: 22, paddingTop: 4, paddingBottom: 16, gap: 18, maxWidth: 640, width: '100%', alignSelf: 'center' },
  topBar: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingVertical: 6 },
  brandRow: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  brandMark: { width: 34, height: 34 },
  brand: { fontSize: 26, fontWeight: '900', color: Theme.ink, letterSpacing: -0.8 },
  topRight: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  signIn: { fontSize: 14, fontWeight: '700', color: Theme.ink },
  hero: { gap: 10, paddingTop: 6 },
  eyebrow: { fontSize: 12, fontWeight: '800', color: Theme.iris, letterSpacing: 1.2 },
  headline: { fontSize: 30, lineHeight: 36, fontWeight: '800', color: Theme.ink, letterSpacing: -0.6 },
  value: { fontSize: 15, lineHeight: 22, color: Theme.muted },
  ctaRow: { flexDirection: 'row', gap: 10, marginTop: 4, flexWrap: 'wrap' },
  primaryBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    backgroundColor: Theme.volt,
    borderRadius: 999,
    paddingHorizontal: 22,
    paddingVertical: 14,
  },
  primaryText: { fontSize: 15, fontWeight: '800', color: Theme.ink },
  secondaryBtn: { borderRadius: 999, borderWidth: 1.5, borderColor: Theme.ink, paddingHorizontal: 20, paddingVertical: 13 },
  secondaryText: { fontSize: 15, fontWeight: '700', color: Theme.ink },
  preview: { backgroundColor: Theme.ink, borderRadius: 22, padding: 14, gap: 10 },
  previewLabel: { fontSize: 11, fontWeight: '700', color: Theme.mutedDark, letterSpacing: 0.6 },
  previewRow: { flexDirection: 'row', gap: 10 },
  previewCell: { flex: 1, backgroundColor: Theme.ink2, borderRadius: 14, padding: 10, gap: 6 },
  previewPill: { alignSelf: 'flex-start', borderRadius: 999, paddingHorizontal: 8, paddingVertical: 3, maxWidth: '100%' },
  previewPillText: { fontSize: 10, fontWeight: '800' },
  previewNum: { fontSize: 24, fontWeight: '800', color: Theme.paper },
  features: { gap: 12 },
  feature: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  featureIcon: { width: 38, height: 38, borderRadius: 12, backgroundColor: Theme.irisLight, alignItems: 'center', justifyContent: 'center' },
  featureTitle: { fontSize: 15, fontWeight: '700', color: Theme.ink },
  featureBody: { fontSize: 13, color: Theme.muted, lineHeight: 18 },
  bottom: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    backgroundColor: Theme.white,
    borderRadius: 20,
    borderWidth: 1,
    borderColor: Theme.line,
    paddingHorizontal: 16,
    paddingVertical: 12,
  },
  bottomTitle: { fontSize: 16, fontWeight: '800', color: Theme.ink },
  bottomBody: { fontSize: 13, color: Theme.muted, marginTop: 2 },
  bottomBtn: { width: 46, height: 46, borderRadius: 23, backgroundColor: Theme.volt, alignItems: 'center', justifyContent: 'center' },
  footer: { fontSize: 11, color: Theme.muted, textAlign: 'center', lineHeight: 16 },
});
