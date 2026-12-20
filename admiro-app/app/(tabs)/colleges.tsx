import { withFeature } from '@/lib/appConfig';
import Ionicons from '@expo/vector-icons/Ionicons';
import { useLocalSearchParams, useRouter } from 'expo-router';
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Theme, tierColors, type Tier } from '@/constants/Theme';
import { ChanceBadge } from '@/components/Admission';
import { api, normalizeCollegeItem, type CollegeItem } from '@/lib/api';
import { ConnectionBanner } from '@/components/ConnectionBanner';
import { useLanguage } from '@/lib/i18n';
import { useStudent } from '@/lib/StudentContext';

type Filter = 'all' | Tier;
const CITIES = ['Pune', 'Mumbai', 'Nagpur', 'Nashik', 'Anywhere in Maharashtra'];
const BRANCHES = ['Computer Engineering', 'Information Technology', 'Artificial Intelligence and Data Science', 'Mechanical Engineering'];

function MobileCollegesScreen() {
  const router = useRouter();
  const params = useLocalSearchParams<{ tier?: string }>();
  const { profile, shortlistedCodes, bookmarkedCodes, toggleShortlist, toggleBookmark } = useStudent();

  const [filter, setFilter] = useState<Filter>((params.tier as Filter) || 'all');
  const [city, setCity] = useState(profile.locations[0] || 'Pune');
  const [branch, setBranch] = useState(profile.branches[0] || 'Computer Engineering');
  const [query, setQuery] = useState('');
  const [items, setItems] = useState<CollegeItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<string | null>(null);
  const { t, tierLabel } = useLanguage();

  const load = useCallback(async () => {
    setLoading(true);
    setErr(null);
    try {
      const res = await api.searchColleges({
        branch,
        category: profile.category,
        location: city,
        percentile: profile.percentile,
        limit: 25,
      });
      setItems(res.results.map((r, i) => normalizeCollegeItem(r, profile.percentile, i)));
    } catch (e) {
      setItems([]);
      setErr(e instanceof Error ? e.message : 'Unable to reach Admiro API.');
    } finally {
      setLoading(false);
    }
  }, [branch, city, profile.category, profile.percentile]);

  useEffect(() => {
    load();
  }, [load]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return items.filter((c) => {
      if (filter !== 'all' && c.tier !== filter) return false;
      if (!q) return true;
      return c.institute_name.toLowerCase().includes(q) || c.institute_code.toLowerCase().includes(q);
    });
  }, [items, filter, query]);

  return (
    <SafeAreaView style={styles.safe} edges={['top']}>
      <ConnectionBanner />
      <ScrollView contentContainerStyle={styles.container} showsVerticalScrollIndicator={false}>
        <Text style={styles.title}>{t('col.title')}</Text>
        <Text style={styles.sub}>
          {t('col.count', { n: filtered.length })} · {branch} · {city} · {profile.category}
        </Text>

        <TextInput
          style={styles.searchInput}
          value={query}
          onChangeText={setQuery}
          placeholder={t('col.search')}
          placeholderTextColor={Theme.muted}
        />

        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.pillRow}>
          {CITIES.map((c) => (
            <Pressable key={c} style={[styles.chip, city === c && styles.chipOn]} onPress={() => setCity(c)}>
              <Text style={[styles.chipText, city === c && styles.chipTextOn]}>{c}</Text>
            </Pressable>
          ))}
        </ScrollView>

        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.pillRow}>
          {BRANCHES.map((b) => (
            <Pressable key={b} style={[styles.chip, branch === b && styles.chipOn]} onPress={() => setBranch(b)}>
              <Text style={[styles.chipText, branch === b && styles.chipTextOn]}>{b}</Text>
            </Pressable>
          ))}
        </ScrollView>

        <View style={styles.segRow}>
          {(['all', 'reach', 'match', 'safe'] as Filter[]).map((f) => (
            <Pressable key={f} style={[styles.segBtn, filter === f && styles.segBtnOn]} onPress={() => setFilter(f)}>
              <Text style={[styles.segText, filter === f && styles.segTextOn]} numberOfLines={1}>
                {f === 'all' ? t('tier.all') : tierLabel(f)}
              </Text>
            </Pressable>
          ))}
        </View>

        {err ? (
          <View style={styles.errBox}>
            <Text style={styles.errTitle}>{t('col.unreachable')}</Text>
            <Text style={styles.errBody}>{err}</Text>
            <Pressable style={styles.darkBtn} onPress={load}>
              <Text style={styles.darkBtnText}>{t('common.retry')}</Text>
            </Pressable>
          </View>
        ) : loading ? (
          <ActivityIndicator size="large" color={Theme.ink} style={{ marginTop: 40 }} />
        ) : filtered.length === 0 ? (
          <View style={styles.emptyBox}>
            <Text style={styles.emptyTitle}>{t('col.none')}</Text>
            <Text style={styles.sub}>{t('col.noneHint')}</Text>
          </View>
        ) : (
          filtered.map((c) => {
            const tc = tierColors(c.tier);
            const saved = bookmarkedCodes.includes(c.institute_code);
            const listed = shortlistedCodes.includes(c.institute_code);
            return (
              <View key={`${c.institute_code}-${c.branch}`} style={styles.card}>
                <View style={styles.rowBetween}>
                  <View style={styles.rowGap}>
                    <View style={[styles.badge, { backgroundColor: tc.bg }]}>
                      <Text style={[styles.badgeText, { color: tc.fg }]}>{tierLabel(c.tier)}</Text>
                    </View>
                    <ChanceBadge chance={c.chance_percent} band={c.chance_band} compact />
                    <Text style={styles.codeBadge}>{c.institute_code}</Text>
                    {c.choice_code && <Text style={styles.choiceBadge}>CAP {c.choice_code}</Text>}
                  </View>
                  <Pressable onPress={() => toggleBookmark(c.institute_code)}>
                    <Ionicons name={saved ? 'bookmark' : 'bookmark-outline'} size={20} color={Theme.ink} />
                  </Pressable>
                </View>

                <Pressable onPress={() => router.push(`/college/${c.institute_code}`)}>
                  <Text style={styles.cardName}>{c.institute_name}</Text>
                </Pressable>
                <Text style={styles.cardMeta}>
                  {c.city} · {c.autonomy_type} · {c.branch}
                </Text>

                <View style={styles.cutoffBox}>
                  <View>
                    <Text style={styles.mono}>HISTORICAL CLOSING (OFFICIAL)</Text>
                    <Text style={styles.pctVal}>
                      {c.closing_percentile != null ? `${c.closing_percentile.toFixed(2)}%` : 'N/A'}
                    </Text>
                  </View>
                  <View style={{ alignItems: 'flex-end' }}>
                    <Text style={styles.mono}>CLOSING RANK</Text>
                    <Text style={styles.rankVal}>
                      {c.closing_rank != null ? `#${Math.round(c.closing_rank).toLocaleString('en-IN')}` : 'N/A'}
                    </Text>
                  </View>
                </View>

                <View style={styles.cutoffBox}>
                  <View style={{ flex: 1 }}>
                    <Text style={styles.mono}>
                      {c.prediction?.status === 'ok' ? `PREDICTED CUTOFF ${c.prediction.target_cycle ?? ''}` : tierLabel('unavailable')}
                    </Text>
                    {c.prediction?.status === 'ok' && c.prediction.predicted_cutoff != null ? (
                      <Text style={styles.pctVal}>~{c.prediction.predicted_cutoff.toFixed(2)}%</Text>
                    ) : (
                      <Text style={styles.cardMeta}>{c.prediction?.reason ?? 'The model could not produce a reliable prediction.'}</Text>
                    )}
                    {c.prediction?.status === 'ok' && (
                      <Text style={styles.cardMeta}>
                        Model {c.prediction.model_version} · trained {c.prediction.training_period}
                      </Text>
                    )}
                    <Text style={[styles.cardMeta, { fontStyle: 'italic' }]}>Admiro Model Prediction — Not an Official CAP Cutoff</Text>
                  </View>
                </View>

                <View style={styles.btnRow}>
                  <Pressable
                    style={styles.outlineBtn}
                    onPress={() => {
                      const second = filtered.find((x) => x.institute_code !== c.institute_code)?.institute_code;
                      router.push(`/compare?codes=${second ? `${c.institute_code},${second}` : c.institute_code}`);
                    }}
                  >
                    <Text style={styles.outlineText}>{t('common.compare')}</Text>
                  </Pressable>
                  <Pressable
                    style={[styles.darkBtn, { flex: 1, alignItems: 'center' }, listed && { backgroundColor: Theme.volt }]}
                    onPress={() => toggleShortlist(c.institute_code)}
                  >
                    <Text style={[styles.darkBtnText, listed && { color: Theme.ink }]}>
                      {listed ? t('common.shortlisted') : t('common.shortlist')}
                    </Text>
                  </Pressable>
                </View>
              </View>
            );
          })
        )}
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: Theme.paper },
  container: { padding: 16, gap: 12, paddingBottom: 24 },
  title: { fontSize: 26, fontWeight: '800', color: Theme.ink },
  sub: { fontSize: 13, color: Theme.muted },
  searchInput: { backgroundColor: Theme.white, borderWidth: 1, borderColor: Theme.line, borderRadius: 12, paddingHorizontal: 14, height: 42, fontSize: 14, color: Theme.ink },
  pillRow: { gap: 8 },
  chip: { backgroundColor: Theme.white, borderWidth: 1, borderColor: Theme.line, borderRadius: 999, paddingHorizontal: 12, paddingVertical: 6 },
  chipOn: { backgroundColor: Theme.ink, borderColor: Theme.ink },
  chipText: { fontSize: 12, color: Theme.ink, fontWeight: '500' },
  chipTextOn: { color: Theme.paper },
  segRow: { flexDirection: 'row', backgroundColor: Theme.white, borderRadius: 999, borderWidth: 1, borderColor: Theme.line, padding: 4, gap: 4 },
  segBtn: { flex: 1, borderRadius: 999, paddingVertical: 8, alignItems: 'center' },
  segBtnOn: { backgroundColor: Theme.ink },
  segText: { fontSize: 11, fontWeight: '700', color: Theme.ink },
  segTextOn: { color: Theme.paper },
  card: { backgroundColor: Theme.white, borderRadius: 18, borderWidth: 1, borderColor: Theme.line, padding: 14, gap: 8 },
  rowBetween: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  rowGap: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  badge: { borderRadius: 999, paddingHorizontal: 8, paddingVertical: 3 },
  badgeText: { fontSize: 10, fontWeight: '700' },
  codeBadge: { fontSize: 11, color: Theme.muted, borderWidth: 1, borderColor: Theme.line, borderRadius: 6, paddingHorizontal: 6, paddingVertical: 2 },
  choiceBadge: { fontSize: 11, color: Theme.ink, backgroundColor: Theme.irisLight, borderRadius: 6, paddingHorizontal: 6, paddingVertical: 2 },
  cardName: { fontSize: 16, fontWeight: '700', color: Theme.ink },
  cardMeta: { fontSize: 12, color: Theme.muted },
  cutoffBox: { flexDirection: 'row', justifyContent: 'space-between', backgroundColor: Theme.paper, borderRadius: 12, padding: 12 },
  mono: { fontSize: 10, fontWeight: '700', color: Theme.muted },
  pctVal: { fontSize: 20, fontWeight: '800', color: Theme.ink, marginTop: 2 },
  rankVal: { fontSize: 16, fontWeight: '700', color: Theme.iris, marginTop: 2 },
  btnRow: { flexDirection: 'row', gap: 10, marginTop: 4 },
  outlineBtn: { flex: 1, borderWidth: 1.5, borderColor: Theme.ink, borderRadius: 999, paddingVertical: 10, alignItems: 'center' },
  outlineText: { fontSize: 13, fontWeight: '600', color: Theme.ink },
  darkBtn: { backgroundColor: Theme.ink, borderRadius: 999, paddingHorizontal: 16, paddingVertical: 10 },
  darkBtnText: { fontSize: 13, fontWeight: '600', color: Theme.paper },
  errBox: { backgroundColor: Theme.coralLight, borderRadius: 16, padding: 18, alignItems: 'center', gap: 8 },
  errTitle: { fontSize: 16, fontWeight: '700', color: Theme.ink },
  errBody: { fontSize: 13, color: Theme.muted, textAlign: 'center' },
  emptyBox: { backgroundColor: Theme.white, borderRadius: 16, padding: 24, alignItems: 'center', gap: 6 },
  emptyTitle: { fontSize: 16, fontWeight: '700', color: Theme.ink },
});

export default withFeature('colleges', MobileCollegesScreen);
