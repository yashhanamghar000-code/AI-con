import { useLocalSearchParams, useRouter } from 'expo-router';
import React, { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { Theme, tierColors } from '@/constants/Theme';
import { api, mapRawTier } from '@/lib/api';
import { AddToFormButton, ChanceBadge, CollegeExtrasCard } from '@/components/Admission';
import { withAccess } from '@/components/RequireAccess';
import { useLanguage } from '@/lib/i18n';
import { useStudent } from '@/lib/StudentContext';

function fmtMoney(v?: number | null) {
  if (!v || v <= 0) return 'Not published';
  if (v >= 100000) return `Rs. ${(v / 100000).toFixed(2)}L`;
  return `Rs. ${Math.round(v).toLocaleString('en-IN')}`;
}

function MobileCollegeDetailScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t, tierLabel } = useLanguage();
  const router = useRouter();
  const { profile, shortlistedCodes, toggleShortlist } = useStudent();
  const [detail, setDetail] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(true);

  const code = String(id || '');
  const listed = shortlistedCodes.includes(code);

  useEffect(() => {
    let off = false;
    if (!code) return;
    api
      .getCollegeDetail(code, profile.category, profile.percentile)
      .then((res) => {
        if (!off) setDetail(res.college);
      })
      .catch(() => {
        if (!off) setDetail(null);
      })
      .finally(() => {
        if (!off) setLoading(false);
      });
    return () => {
      off = true;
    };
  }, [code, profile.category, profile.percentile]);

  if (loading) {
    return (
      <View style={styles.center}>
        <ActivityIndicator size="large" color={Theme.ink} />
      </View>
    );
  }

  if (!detail) {
    return (
      <View style={styles.center}>
        <Text style={styles.title}>{t('college.notFound', { code })}</Text>
      </View>
    );
  }

  const branches = (detail.branches as Record<string, unknown>[]) || [];
  const feeData = (detail.fee_data as Record<string, unknown>) || {};
  const plcData = (detail.placement_data as Record<string, unknown>) || {};
  const concession = detail.concession_data as Record<string, unknown> | null;
  const trend = (detail.historical_trend as Record<string, unknown>[]) || [];

  return (
    <ScrollView style={styles.screen} contentContainerStyle={styles.container}>
      <View style={styles.inkCard}>
        <Text style={styles.code}>
          CODE {String(detail.institute_code)} · {String(detail.autonomy_type || 'Affiliated')}
          {detail.naac_grade ? ` · NAAC ${String(detail.naac_grade)}` : ''}
        </Text>
        <Text style={styles.name}>{String(detail.institute_name)}</Text>
        <Text style={styles.loc}>{String(detail.district || 'Maharashtra')}</Text>

        <View style={styles.statGrid}>
          <View style={styles.statBox}>
            <Text style={styles.statLabel}>{t('college.fee')}</Text>
            <Text style={styles.statVal}>{fmtMoney((feeData.total_annual_fee || feeData.annual_tuition_fee) as number)}</Text>
          </View>
          <View style={styles.statBox}>
            <Text style={styles.statLabel}>{t('college.ctc')}</Text>
            <Text style={styles.statVal}>{fmtMoney((plcData.median_package || plcData.average_package) as number)}</Text>
          </View>
        </View>

        {concession && Number(concession.waiver_percentage) > 0 && (
          <Text style={styles.waiver}>
            MahaDBT {String(concession.category)}: Pay {fmtMoney(concession.effective_annual_fee as number)}/yr (
            {String(concession.waiver_percentage)}% off)
          </Text>
        )}

        <View style={styles.btnRow}>
          <Pressable style={styles.lightBtn} onPress={() => router.push(`/compare?codes=${code}`)}>
            <Text style={styles.lightBtnText}>{t('common.compare')}</Text>
          </Pressable>
          <Pressable style={[styles.voltBtn, listed && { backgroundColor: Theme.mint }]} onPress={() => toggleShortlist(code)}>
            <Text style={styles.voltBtnText}>{listed ? t('common.shortlisted') : t('common.shortlist')}</Text>
          </Pressable>
        </View>
      </View>

      {trend.length > 0 && (
        <View style={styles.card}>
          <Text style={styles.sectionTitle}>{t('college.trend')}</Text>
          {trend.map((t, i) => (
            <View key={i} style={styles.rowBetween}>
              <Text style={styles.rowLabel}>
                {String(t.academic_year)} (R{String(t.round)} · {String(t.category)})
              </Text>
              <Text style={styles.rowVal}>
                {typeof t.closing_percentile === 'number' ? `${t.closing_percentile.toFixed(2)}%` : 'N/A'}
              </Text>
            </View>
          ))}
        </View>
      )}

      <View style={styles.card}>
        <Text style={styles.sectionTitle}>{t('college.branches')}</Text>
        {branches.map((b, i) => {
          const cut = typeof b.closing_percentile === 'number' ? b.closing_percentile : null;
          const tier = mapRawTier(b.tier, cut, profile.percentile);
          const tc = tierColors(tier);
          return (
            <View key={i} style={styles.branchRow}>
              <View style={{ flex: 1 }}>
                <Text style={styles.branchName}>{String(b.branch)}</Text>
                <Text style={styles.branchMeta}>CAP {String(b.choice_code || 'N/A')} · {String(b.category)}</Text>
              </View>
              <View style={{ alignItems: 'flex-end', gap: 3 }}>
                <Text style={styles.rowVal}>{cut != null ? `${cut.toFixed(2)}%` : 'N/A'}</Text>
                <View style={[styles.badge, { backgroundColor: tc.bg }]}>
                  <Text style={[styles.badgeText, { color: tc.fg }]}>{tierLabel(tier)}</Text>
                </View>
                <ChanceBadge chance={(b.prediction as { chance_percent?: number | null } | undefined)?.chance_percent} compact />
                <AddToFormButton
                  c={{ institute_code: String(detail.institute_code), institute_name: String(detail.institute_name || ''), branch: String(b.branch), choice_code: b.choice_code ? String(b.choice_code) : null, district: detail.district ? String(detail.district) : null }}
                />
              </View>
            </View>
          );
        })}
      </View>
      <CollegeExtrasCard code={String(detail.institute_code)} district={detail.district ? String(detail.district) : undefined} />
    </ScrollView>
  );
}

export default withAccess(MobileCollegeDetailScreen);

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: Theme.paper },
  container: { padding: 16, gap: 14, paddingBottom: 28 },
  center: { flex: 1, backgroundColor: Theme.paper, alignItems: 'center', justifyContent: 'center', padding: 20 },
  title: { fontSize: 17, fontWeight: '700', color: Theme.ink },
  inkCard: { backgroundColor: Theme.ink, borderRadius: 22, padding: 18, gap: 10 },
  code: { fontSize: 11, fontWeight: '700', color: Theme.volt },
  name: { fontSize: 20, fontWeight: '800', color: Theme.paper },
  loc: { fontSize: 13, color: Theme.mutedDark },
  statGrid: { flexDirection: 'row', gap: 10, marginTop: 4 },
  statBox: { flex: 1, backgroundColor: Theme.ink2, borderRadius: 12, padding: 12 },
  statLabel: { fontSize: 10, fontWeight: '700', color: Theme.mutedDark },
  statVal: { fontSize: 15, fontWeight: '700', color: Theme.paper, marginTop: 3 },
  waiver: { fontSize: 12, fontWeight: '600', color: Theme.volt },
  btnRow: { flexDirection: 'row', gap: 10, marginTop: 4 },
  lightBtn: { flex: 1, backgroundColor: Theme.paper, borderRadius: 999, paddingVertical: 11, alignItems: 'center' },
  lightBtnText: { fontSize: 13, fontWeight: '700', color: Theme.ink },
  voltBtn: { flex: 1, backgroundColor: Theme.volt, borderRadius: 999, paddingVertical: 11, alignItems: 'center' },
  voltBtnText: { fontSize: 13, fontWeight: '700', color: Theme.ink },
  card: { backgroundColor: Theme.white, borderRadius: 18, borderWidth: 1, borderColor: Theme.line, padding: 16, gap: 10 },
  sectionTitle: { fontSize: 15, fontWeight: '700', color: Theme.ink },
  rowBetween: { flexDirection: 'row', justifyContent: 'space-between', borderTopWidth: 1, borderTopColor: Theme.paper2, paddingTop: 8 },
  rowLabel: { fontSize: 13, color: Theme.muted },
  rowVal: { fontSize: 13, fontWeight: '700', color: Theme.iris },
  branchRow: { flexDirection: 'row', alignItems: 'center', gap: 10, borderTopWidth: 1, borderTopColor: Theme.paper2, paddingTop: 10 },
  branchName: { fontSize: 14, fontWeight: '600', color: Theme.ink },
  branchMeta: { fontSize: 11, color: Theme.muted },
  badge: { borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2 },
  badgeText: { fontSize: 9, fontWeight: '700' },
});
