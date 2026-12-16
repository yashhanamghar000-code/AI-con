import { useRouter } from 'expo-router';
import React, { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { ConnectionBanner } from '@/components/ConnectionBanner';
import { Theme } from '@/constants/Theme';
import { useAccess } from '@/lib/access';
import { api, detectApiUrl, session, type ConnectionDiagnosis } from '@/lib/api';
import { LanguageSwitcher, useLanguage } from '@/lib/i18n';
import { useStudent } from '@/lib/StudentContext';

const CATEGORIES = ['OPEN', 'OBC', 'SC', 'ST', 'EWS', 'TFWS', 'SEBC'];
const BRANCHES = ['Computer Engineering', 'Information Technology', 'Artificial Intelligence and Data Science', 'Mechanical Engineering'];
const LOCATIONS = ['Pune', 'Mumbai', 'Nagpur', 'Nashik', 'Anywhere in Maharashtra'];

export default function MobileProfileScreen() {
  const router = useRouter();
  const { t } = useLanguage();
  const { subscription } = useAccess();
  const { profile, completion, updateProfile, resetProfile } = useStudent();

  const [name, setName] = useState(profile.name || session.user?.name || '');
  const [percentile, setPercentile] = useState(profile.percentile != null ? String(profile.percentile) : '');
  const [category, setCategory] = useState(profile.category || 'OPEN');
  const [branches, setBranches] = useState<string[]>(profile.branches);
  const [locations, setLocations] = useState<string[]>(profile.locations);
  // Only a value the user typed is ever persisted as an override; the field shows the live URL.
  const [apiUrl, setApiUrl] = useState(session.apiUrl);
  const [statusMsg, setStatusMsg] = useState('');
  const [diag, setDiag] = useState<ConnectionDiagnosis | null>(null);
  const [testing, setTesting] = useState(false);

  useEffect(() => {
    setName(profile.name || session.user?.name || '');
    setPercentile(profile.percentile != null ? String(profile.percentile) : '');
    setCategory(profile.category || 'OPEN');
    setBranches(profile.branches);
    setLocations(profile.locations);
  }, [profile]);

  const toggle = (list: string[], setList: (x: string[]) => void, val: string) => {
    const next = list.includes(val) ? list.filter((x) => x !== val) : [...list, val];
    if (next.length > 0) setList(next);
  };

  async function testConnection(urlOverride?: string) {
    setTesting(true);
    setDiag(null);
    try {
      const typed = (urlOverride ?? apiUrl).trim();
      if (typed !== session.apiUrl) await session.setApiUrl(typed);
      const d = await api.diagnose();
      setDiag(d);
      setApiUrl(session.apiUrl);
    } finally {
      setTesting(false);
    }
  }

  async function resetToAuto() {
    await session.setApiUrl('');
    setApiUrl(session.apiUrl);
    await testConnection(session.apiUrl);
  }

  async function saveProfile() {
    setStatusMsg('');
    const pctNum = percentile.trim() === '' ? null : Number(percentile);
    await updateProfile({
      user_id: session.userId,
      name: name.trim() || t('home.student'),
      percentile: pctNum != null && !Number.isNaN(pctNum) ? pctNum : null,
      category,
      branches,
      locations,
      district: locations[0] === 'Anywhere in Maharashtra' ? 'Maharashtra' : locations[0] || '',
      is_confirmed: true,
    });
    try {
      await api.health();
      setStatusMsg(t('profile.saved'));
    } catch {
      setStatusMsg(t('profile.savedLocal'));
    }
  }

  const auto = detectApiUrl();
  const sub = subscription?.subscription;

  return (
    <SafeAreaView style={styles.safe} edges={['top']}>
      <ConnectionBanner showFix={false} />
      <ScrollView contentContainerStyle={styles.container} showsVerticalScrollIndicator={false} keyboardShouldPersistTaps="handled">
        <View style={styles.headerRow}>
          <View style={styles.avatar}>
            <Text style={styles.avatarText}>{(name || 'ST').slice(0, 2).toUpperCase()}</Text>
          </View>
          <View style={{ flex: 1 }}>
            <Text style={styles.name}>{name || t('profile.title')}</Text>
            <Text style={styles.sub}>{t('profile.complete', { n: Math.round(completion * 100) })}</Text>
          </View>
        </View>

        <View style={styles.langRow}>
          <Text style={styles.kicker}>{t('common.language').toUpperCase()}</Text>
          <LanguageSwitcher />
        </View>

        <View style={styles.card}>
          <Text style={styles.kicker}>{t('profile.plan')}</Text>
          {sub ? (
            <>
              <Text style={styles.planName}>{sub.plan_name}</Text>
              <Text style={styles.sub}>
                {t('pay.activeUntil', { plan: sub.plan_name, date: new Date(sub.expires_at).toLocaleDateString('en-IN') })} ·{' '}
                {t('pay.daysLeft', { n: sub.days_left })}
              </Text>
            </>
          ) : (
            <Text style={styles.sub}>{subscription?.active ? '✓' : t('pay.notActive')}</Text>
          )}
          <Pressable style={styles.smallBtn} onPress={() => router.push('/subscribe')}>
            <Text style={styles.outlineText}>{t('profile.managePlan')}</Text>
          </Pressable>
        </View>

        <View style={styles.card}>
          <Text style={styles.kicker}>{t('profile.academic')}</Text>
          <Text style={styles.label}>{t('profile.name')}</Text>
          <TextInput style={styles.input} value={name} onChangeText={setName} placeholder={t('profile.namePh')} placeholderTextColor={Theme.muted} />

          <Text style={styles.label}>{t('profile.pct', { exam: profile.exam })}</Text>
          <TextInput
            style={styles.input}
            value={percentile}
            onChangeText={setPercentile}
            keyboardType="decimal-pad"
            placeholder={t('onb.pctPh')}
            placeholderTextColor={Theme.muted}
          />

          <Text style={styles.label}>{t('onb.category')}</Text>
          <View style={styles.chipRow}>
            {CATEGORIES.map((c) => (
              <Pressable key={c} style={[styles.chip, category === c && styles.chipOn]} onPress={() => setCategory(c)}>
                <Text style={[styles.chipText, category === c && styles.chipTextOn]}>{c}</Text>
              </Pressable>
            ))}
          </View>

          <Text style={styles.label}>{t('onb.branches')}</Text>
          <View style={styles.chipRow}>
            {BRANCHES.map((b) => (
              <Pressable key={b} style={[styles.chip, branches.includes(b) && styles.chipOn]} onPress={() => toggle(branches, setBranches, b)}>
                <Text style={[styles.chipText, branches.includes(b) && styles.chipTextOn]}>{b}</Text>
              </Pressable>
            ))}
          </View>

          <Text style={styles.label}>{t('onb.cities')}</Text>
          <View style={styles.chipRow}>
            {LOCATIONS.map((l) => (
              <Pressable key={l} style={[styles.chip, locations.includes(l) && styles.chipOn]} onPress={() => toggle(locations, setLocations, l)}>
                <Text style={[styles.chipText, locations.includes(l) && styles.chipTextOn]}>{l}</Text>
              </Pressable>
            ))}
          </View>
        </View>

        {!!statusMsg && (
          <View style={styles.msgBox}>
            <Text style={styles.msgText}>{statusMsg}</Text>
          </View>
        )}

        <Pressable style={styles.darkBtn} onPress={saveProfile}>
          <Text style={styles.darkBtnText}>{t('profile.save')}</Text>
        </Pressable>

        <View style={styles.card}>
          <Text style={styles.kicker}>{t('conn.title')}</Text>
          <Text style={styles.label}>{t('conn.url')}</Text>
          <TextInput
            style={styles.input}
            value={apiUrl}
            onChangeText={setApiUrl}
            autoCapitalize="none"
            autoCorrect={false}
            keyboardType="url"
            onSubmitEditing={() => testConnection()}
          />
          <Text style={styles.hint}>
            {session.customApiUrl ? t('conn.custom') : t('conn.auto')} · {session.apiUrlSource}
            {session.customApiUrl ? ` · ${t('conn.auto')}: ${auto.url}` : ''}
          </Text>
          {!!auto.note && <Text style={styles.hint}>{auto.note}</Text>}

          <View style={styles.connRow}>
            <Pressable style={[styles.darkBtnSm, testing && { opacity: 0.6 }]} disabled={testing} onPress={() => testConnection()}>
              {testing ? <ActivityIndicator size="small" color={Theme.paper} /> : <Text style={styles.darkBtnText}>{t('conn.test')}</Text>}
            </Pressable>
            {!!session.customApiUrl && (
              <Pressable style={styles.smallBtn} onPress={resetToAuto}>
                <Text style={styles.outlineText}>{t('conn.useAuto')}</Text>
              </Pressable>
            )}
          </View>

          {diag && (
            <View style={[styles.diag, { backgroundColor: diag.ok ? Theme.mintLight : Theme.coralLight }]} accessibilityLiveRegion="polite">
              <View style={[styles.dot, { backgroundColor: diag.ok ? Theme.iris : '#C2410C' }]} />
              <View style={{ flex: 1, gap: 2 }}>
                <Text style={styles.diagTitle}>
                  {diag.ok ? t('conn.ok', { ms: diag.latencyMs ?? 0, version: diag.version ?? '?' }) : t('conn.fail', { url: diag.url })}
                </Text>
                <Text style={styles.hint}>{diag.url}</Text>
                {diag.healed && <Text style={styles.hint}>↺ {t('conn.useAuto')}</Text>}
                {!diag.ok && (
                  <>
                    {!!diag.error && <Text style={styles.hint}>{diag.error}</Text>}
                    <Text style={styles.hint}>{t('conn.hint')}</Text>
                  </>
                )}
              </View>
            </View>
          )}
        </View>

        <Pressable style={styles.logoutBtn} onPress={() => router.push('/')}>
          <Text style={styles.outlineText}>{t('profile.landing')}</Text>
        </Pressable>

        <Pressable
          style={styles.logoutBtn}
          onPress={async () => {
            router.replace('/');
            await api.logout();
            await resetProfile();
          }}
        >
          <Text style={styles.outlineText}>{t('profile.reset')}</Text>
        </Pressable>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: Theme.paper },
  container: { padding: 16, gap: 14, paddingBottom: 28 },
  headerRow: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  avatar: { width: 52, height: 52, borderRadius: 26, backgroundColor: Theme.volt, alignItems: 'center', justifyContent: 'center' },
  avatarText: { fontSize: 18, fontWeight: '800', color: Theme.ink },
  name: { fontSize: 20, fontWeight: '700', color: Theme.ink },
  sub: { fontSize: 12, color: Theme.muted },
  outlineBtn: { borderWidth: 1.5, borderColor: Theme.ink, borderRadius: 999, paddingHorizontal: 14, paddingVertical: 8 },
  outlineText: { fontSize: 13, fontWeight: '600', color: Theme.ink },
  card: { backgroundColor: Theme.white, borderRadius: 18, borderWidth: 1, borderColor: Theme.line, padding: 16, gap: 8 },
  kicker: { fontSize: 11, fontWeight: '700', color: Theme.iris },
  label: { fontSize: 13, fontWeight: '600', color: Theme.ink, marginTop: 4 },
  input: { borderWidth: 1, borderColor: Theme.line, borderRadius: 12, paddingHorizontal: 12, height: 44, fontSize: 14, color: Theme.ink, backgroundColor: Theme.paper },
  chipRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  chip: { borderWidth: 1, borderColor: Theme.line, borderRadius: 999, paddingHorizontal: 11, paddingVertical: 6, backgroundColor: Theme.white },
  chipOn: { backgroundColor: Theme.ink, borderColor: Theme.ink },
  chipText: { fontSize: 12, color: Theme.ink },
  chipTextOn: { color: Theme.paper },
  hint: { fontSize: 11, color: Theme.muted },
  msgBox: { backgroundColor: Theme.mintLight, borderRadius: 12, padding: 12 },
  msgText: { fontSize: 13, fontWeight: '600', color: Theme.ink },
  darkBtn: { backgroundColor: Theme.ink, borderRadius: 999, paddingVertical: 14, alignItems: 'center' },
  darkBtnText: { fontSize: 14, fontWeight: '700', color: Theme.paper },
  langRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  planName: { fontSize: 17, fontWeight: '800', color: Theme.ink },
  smallBtn: { alignSelf: 'flex-start', borderWidth: 1.5, borderColor: Theme.ink, borderRadius: 999, paddingHorizontal: 14, paddingVertical: 7 },
  connRow: { flexDirection: 'row', gap: 10, alignItems: 'center', marginTop: 4 },
  darkBtnSm: { backgroundColor: Theme.ink, borderRadius: 999, paddingHorizontal: 16, paddingVertical: 9, minWidth: 130, alignItems: 'center' },
  diag: { flexDirection: 'row', gap: 10, borderRadius: 12, padding: 12, marginTop: 6 },
  dot: { width: 10, height: 10, borderRadius: 5, marginTop: 4 },
  diagTitle: { fontSize: 13, fontWeight: '700', color: Theme.ink },
  logoutBtn: { borderWidth: 1.5, borderColor: Theme.ink, borderRadius: 999, paddingVertical: 12, alignItems: 'center' },
});
