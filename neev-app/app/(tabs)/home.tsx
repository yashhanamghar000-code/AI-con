import Ionicons from '@expo/vector-icons/Ionicons';
import { useRouter } from 'expo-router';
import React, { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Theme, tierColors, type Tier } from '@/constants/Theme';
import { api, normalizeCollegeItem, session, type CollegeItem } from '@/lib/api';
import { useStudent } from '@/lib/StudentContext';

export default function HomeDashboardScreen() {
  const router = useRouter();
  const { profile, completion, documents, shortlistedCodes } = useStudent();
  const [colleges, setColleges] = useState<CollegeItem[]>([]);
  const [loading, setLoading] = useState(false);

  const firstName = (profile.name || session.user?.name || 'Student').split(' ')[0];
  const hour = new Date().getHours();
  const greeting = hour < 12 ? 'Good morning,' : hour < 18 ? 'Good afternoon,' : 'Good evening,';

  useEffect(() => {
    let off = false;
    if (profile.percentile == null) {
      setColleges([]);
      return;
    }
    setLoading(true);
    api
      .searchColleges({
        branch: profile.branches[0] || 'Computer Engineering',
        category: profile.category || 'OPEN',
        location: profile.locations[0] || profile.district,
        percentile: profile.percentile,
        limit: 24,
      })
      .then((res) => {
        if (!off) setColleges(res.results.map((r, i) => normalizeCollegeItem(r, profile.percentile, i)));
      })
      .catch(() => {
        if (!off) setColleges([]);
      })
      .finally(() => {
        if (!off) setLoading(false);
      });
    return () => {
      off = true;
    };
  }, [profile.percentile, profile.category, profile.branches, profile.locations, profile.district]);

  const counts: Record<Tier, number> = {
    reach: colleges.filter((c) => c.tier === 'reach').length,
    match: colleges.filter((c) => c.tier === 'match').length,
    safe: colleges.filter((c) => c.tier === 'safe').length,
    unavailable: colleges.filter((c) => c.tier === 'unavailable').length,
  };

  const mandatoryDocs = documents.filter((d) => d.status !== 'notNeeded' && d.status !== 'conditional');
  const readyDocs = mandatoryDocs.filter((d) => d.status === 'done').length;

  return (
    <SafeAreaView style={styles.safe} edges={['top']}>
      <ScrollView contentContainerStyle={styles.container} showsVerticalScrollIndicator={false}>
        <View style={styles.header}>
          <View>
            <Text style={styles.greet}>{greeting}</Text>
            <Text style={styles.name}>{firstName}</Text>
          </View>
          <Pressable style={styles.outlineBtn} onPress={() => router.push('/onboarding')}>
            <Text style={styles.outlineBtnText}>{profile.percentile != null ? 'Edit Score' : 'Setup Score'}</Text>
          </Pressable>
        </View>

        {/* Dark Profile Card */}
        <View style={styles.inkCard}>
          <View style={styles.rowBetween}>
            <Text style={styles.monoDark}>
              {profile.exam} · {profile.category}
              {profile.locations[0] || profile.district ? ` · ${profile.locations[0] || profile.district}` : ''}
            </Text>
            <Pressable style={styles.darkPill} onPress={() => router.push('/(tabs)/profile')}>
              <Text style={styles.darkPillText}>Edit</Text>
            </Pressable>
          </View>

          {profile.percentile != null ? (
            <View style={styles.pctRow}>
              <Text style={styles.pctBig}>{profile.percentile.toFixed(2)}</Text>
              <Text style={styles.pctLabel}>percentile</Text>
            </View>
          ) : (
            <View style={styles.emptyScoreBox}>
              <Text style={styles.emptyScoreTitle}>No MHT-CET score set yet</Text>
              <Text style={styles.emptyScoreBody}>
                Tap Setup Score to enter your real percentile, category &amp; city to compute your Reach / Match / Safe colleges.
              </Text>
            </View>
          )}

          <View style={styles.chipRow}>
            {[profile.category, ...profile.branches.slice(0, 2), ...profile.locations.slice(0, 1)]
              .filter(Boolean)
              .map((t) => (
                <View key={t} style={styles.inkChip}>
                  <Text style={styles.inkChipText}>{t}</Text>
                </View>
              ))}
          </View>

          <View style={styles.progressRow}>
            <Text style={styles.monoDark}>Profile {Math.round(completion * 100)}%</Text>
            <View style={styles.progressTrack}>
              <View style={[styles.progressFill, { width: `${Math.round(completion * 100)}%` }]} />
            </View>
          </View>
        </View>

        {/* Ask Neev AI CTA */}
        <Pressable style={styles.voltCard} onPress={() => router.push('/(tabs)/chat')}>
          <View style={styles.rowBetween}>
            <View style={styles.rowCenter}>
              <View style={styles.avatar}>
                <Ionicons name="sparkles" size={16} color={Theme.volt} />
              </View>
              <Text style={styles.voltTitle}>Ask Neev AI Co-pilot</Text>
            </View>
            <Ionicons name="arrow-forward-circle" size={24} color={Theme.ink} />
          </View>
          <View style={styles.fakeInput}>
            <Text numberOfLines={1} style={styles.fakeInputText}>
              {profile.percentile != null
                ? `Suggest ${profile.branches[0] || 'engineering'} colleges${profile.locations[0] ? ` in ${profile.locations[0]}` : ''} for ${profile.percentile.toFixed(2)}%`
                : 'Ask for verified cutoffs, fees, or CAP guidance…'}
            </Text>
            <View style={styles.sendCircle}>
              <Ionicons name="send" size={14} color={Theme.paper} />
            </View>
          </View>
        </Pressable>

        {/* Live Tier Cards */}
        <View style={styles.tierGrid}>
          {(['reach', 'match', 'safe'] as Tier[]).map((t) => {
            const tc = tierColors(t);
            return (
              <Pressable key={t} style={styles.tierCard} onPress={() => router.push(`/(tabs)/colleges?tier=${t}`)}>
                <View style={[styles.tierBadge, { backgroundColor: tc.bg }]}>
                  <Text style={[styles.tierBadgeText, { color: tc.fg }]}>{tc.label}</Text>
                </View>
                {loading ? (
                  <ActivityIndicator size="small" color={Theme.ink} style={{ marginVertical: 8 }} />
                ) : (
                  <Text style={styles.tierCount}>{profile.percentile != null ? counts[t] : '—'}</Text>
                )}
                <Text style={styles.tierSub}>colleges</Text>
              </Pressable>
            );
          })}
        </View>

        {/* Next Step & CAP Docs */}
        <View style={styles.whiteCard}>
          <Text style={styles.eyebrow}>NEXT STEP · CAP OPTION FORM</Text>
          <Text style={styles.cardH2}>Arrange your preference list</Text>
          <Text style={styles.cardBody}>
            {shortlistedCodes.length > 0
              ? `${shortlistedCodes.length} college${shortlistedCodes.length === 1 ? '' : 's'} shortlisted. Review order and documents.`
              : 'Shortlist Reach, Match & Safety colleges from Explorer or Neev AI.'}
          </Text>
          <View style={[styles.rowBetween, { marginTop: 10 }]}>
            <Pressable style={styles.darkBtn} onPress={() => router.push('/(tabs)/journey')}>
              <Text style={styles.darkBtnText}>CAP Journey</Text>
            </Pressable>
            <Pressable onPress={() => router.push('/documents')}>
              <Text style={styles.linkText}>
                {readyDocs}/{mandatoryDocs.length} docs ready ({profile.category})
              </Text>
            </Pressable>
          </View>
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: Theme.paper },
  container: { padding: 16, gap: 14, paddingBottom: 24 },
  header: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  greet: { fontSize: 13, color: Theme.muted },
  name: { fontSize: 28, fontWeight: '800', color: Theme.ink },
  outlineBtn: { borderWidth: 1.5, borderColor: Theme.ink, borderRadius: 999, paddingHorizontal: 14, paddingVertical: 8, backgroundColor: Theme.white },
  outlineBtnText: { fontSize: 13, fontWeight: '600', color: Theme.ink },
  inkCard: { backgroundColor: Theme.ink, borderRadius: 22, padding: 18, gap: 12 },
  rowBetween: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  rowCenter: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  monoDark: { fontSize: 11, fontWeight: '600', color: Theme.mutedDark, textTransform: 'uppercase' },
  darkPill: { backgroundColor: Theme.ink3, borderRadius: 999, paddingHorizontal: 12, paddingVertical: 5 },
  darkPillText: { color: Theme.paper, fontSize: 12, fontWeight: '600' },
  pctRow: { flexDirection: 'row', alignItems: 'baseline', gap: 8 },
  pctBig: { fontSize: 40, fontWeight: '800', color: Theme.paper },
  pctLabel: { fontSize: 14, color: Theme.mutedDark },
  emptyScoreBox: { backgroundColor: Theme.ink2, borderRadius: 14, padding: 12 },
  emptyScoreTitle: { color: Theme.volt, fontSize: 15, fontWeight: '700' },
  emptyScoreBody: { color: Theme.mutedDark, fontSize: 12, marginTop: 4, lineHeight: 18 },
  chipRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  inkChip: { backgroundColor: Theme.ink3, borderRadius: 999, paddingHorizontal: 10, paddingVertical: 5 },
  inkChipText: { color: Theme.paper, fontSize: 12, fontWeight: '500' },
  progressRow: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  progressTrack: { flex: 1, height: 7, backgroundColor: Theme.ink3, borderRadius: 999, overflow: 'hidden' },
  progressFill: { height: '100%', backgroundColor: Theme.volt, borderRadius: 999 },
  voltCard: { backgroundColor: Theme.volt, borderRadius: 22, padding: 16, gap: 12 },
  avatar: { width: 30, height: 30, borderRadius: 8, backgroundColor: Theme.ink, alignItems: 'center', justifyContent: 'center' },
  voltTitle: { fontSize: 16, fontWeight: '700', color: Theme.ink },
  fakeInput: { flexDirection: 'row', alignItems: 'center', backgroundColor: Theme.white, borderRadius: 999, paddingLeft: 14, paddingRight: 6, paddingVertical: 6, gap: 8 },
  fakeInputText: { flex: 1, fontSize: 13, color: Theme.muted },
  sendCircle: { width: 34, height: 34, borderRadius: 17, backgroundColor: Theme.ink, alignItems: 'center', justifyContent: 'center' },
  tierGrid: { flexDirection: 'row', gap: 10 },
  tierCard: { flex: 1, backgroundColor: Theme.white, borderRadius: 18, borderWidth: 1, borderColor: Theme.line, padding: 12, gap: 6 },
  tierBadge: { alignSelf: 'flex-start', borderRadius: 999, paddingHorizontal: 8, paddingVertical: 3 },
  tierBadgeText: { fontSize: 10, fontWeight: '700' },
  tierCount: { fontSize: 26, fontWeight: '800', color: Theme.ink },
  tierSub: { fontSize: 12, color: Theme.muted },
  whiteCard: { backgroundColor: Theme.white, borderRadius: 20, borderWidth: 1, borderColor: Theme.line, padding: 16, gap: 6 },
  eyebrow: { fontSize: 11, fontWeight: '700', color: Theme.iris },
  cardH2: { fontSize: 18, fontWeight: '700', color: Theme.ink },
  cardBody: { fontSize: 13, color: Theme.muted, lineHeight: 19 },
  darkBtn: { backgroundColor: Theme.ink, borderRadius: 999, paddingHorizontal: 16, paddingVertical: 10 },
  darkBtnText: { color: Theme.paper, fontSize: 13, fontWeight: '600' },
  linkText: { fontSize: 12, fontWeight: '600', color: Theme.iris, textDecorationLine: 'underline' },
});
