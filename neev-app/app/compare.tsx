import { useLocalSearchParams } from 'expo-router';
import React, { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { Theme } from '@/constants/Theme';
import { api } from '@/lib/api';
import { withAccess } from '@/components/RequireAccess';
import { useLanguage } from '@/lib/i18n';
import { useStudent } from '@/lib/StudentContext';

function fmtMoney(v?: unknown) {
  if (typeof v !== 'number' || v <= 0) return 'Not published';
  if (v >= 100000) return `Rs. ${(v / 100000).toFixed(2)}L`;
  return `Rs. ${Math.round(v).toLocaleString('en-IN')}`;
}

function MobileCompareScreen() {
  const params = useLocalSearchParams<{ codes?: string }>();
  const { t } = useLanguage();
  const { profile, shortlistedCodes } = useStudent();
  const initialCodes = params.codes || shortlistedCodes.slice(0, 2).join(',') || '06006,06271';
  const [codesInput, setCodesInput] = useState(initialCodes);
  const [items, setItems] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(true);

  const load = (raw: string) => {
    const list = raw.split(',').map((s) => s.trim()).filter(Boolean);
    if (!list.length) return;
    setLoading(true);
    api
      .compareColleges(list, profile.category, profile.branches[0] || 'Computer', profile.percentile)
      .then((res) => setItems(res.results))
      .catch(() => setItems([]))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load(initialCodes);
  }, [initialCodes]);

  return (
    <ScrollView style={styles.screen} contentContainerStyle={styles.container}>
      <View style={styles.searchRow}>
        <TextInput
          style={styles.input}
          value={codesInput}
          onChangeText={setCodesInput}
          placeholder={t('compare.codes')}
        />
        <Pressable style={styles.btn} onPress={() => load(codesInput)}>
          <Text style={styles.btnText}>{t('common.compare')}</Text>
        </Pressable>
      </View>

      {loading ? (
        <ActivityIndicator size="large" color={Theme.ink} style={{ marginTop: 40 }} />
      ) : items.length === 0 ? (
        <Text style={styles.empty}>{t('compare.empty')}</Text>
      ) : (
        <View style={styles.card}>
          {[
            [t('compare.institute'), (c: Record<string, unknown>) => String(c.institute_name)],
            [t('compare.branch'), (c: Record<string, unknown>) => String(c.branch || 'N/A')],
            [t('compare.choice'), (c: Record<string, unknown>) => String(c.choice_code || 'N/A')],
            [
              t('compare.cutoff'),
              (c: Record<string, unknown>) =>
                typeof c.closing_percentile === 'number' ? `${c.closing_percentile.toFixed(2)}% (#${c.closing_rank ?? 'N/A'})` : 'N/A',
            ],
            [t('compare.autonomy'), (c: Record<string, unknown>) => String(c.autonomy_type || 'Affiliated')],
            [t('compare.fee'), (c: Record<string, unknown>) => fmtMoney(c.annual_fee)],
            [t('compare.ctc'), (c: Record<string, unknown>) => fmtMoney(c.median_package)],
          ].map(([label, fn]) => (
            <View key={String(label)} style={styles.rowBlock}>
              <Text style={styles.kicker}>{String(label)}</Text>
              <View style={styles.cols}>
                {items.map((c) => (
                  <Text key={String(c.institute_code)} style={styles.cell}>
                    {(fn as (x: Record<string, unknown>) => string)(c)}
                  </Text>
                ))}
              </View>
            </View>
          ))}
        </View>
      )}
    </ScrollView>
  );
}

export default withAccess(MobileCompareScreen);

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: Theme.paper },
  container: { padding: 16, gap: 14 },
  searchRow: { flexDirection: 'row', gap: 8 },
  input: { flex: 1, backgroundColor: Theme.white, borderWidth: 1, borderColor: Theme.line, borderRadius: 12, paddingHorizontal: 12, height: 44 },
  btn: { backgroundColor: Theme.ink, borderRadius: 12, paddingHorizontal: 16, justifyContent: 'center' },
  btnText: { color: Theme.paper, fontWeight: '700', fontSize: 13 },
  empty: { textAlign: 'center', color: Theme.muted, marginTop: 24 },
  card: { backgroundColor: Theme.white, borderRadius: 18, borderWidth: 1, borderColor: Theme.line, padding: 14, gap: 12 },
  rowBlock: { borderBottomWidth: 1, borderBottomColor: Theme.paper2, paddingBottom: 10, gap: 4 },
  kicker: { fontSize: 10, fontWeight: '700', color: Theme.iris, textTransform: 'uppercase' },
  cols: { flexDirection: 'row', gap: 10 },
  cell: { flex: 1, fontSize: 13, fontWeight: '600', color: Theme.ink },
});
