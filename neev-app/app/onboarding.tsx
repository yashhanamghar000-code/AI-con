import Ionicons from '@expo/vector-icons/Ionicons';
import { useRouter } from 'expo-router';
import React, { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { Theme } from '@/constants/Theme';
import { session } from '@/lib/api';
import { withAccess } from '@/components/RequireAccess';
import { LanguageSwitcher, useLanguage } from '@/lib/i18n';
import { useStudent } from '@/lib/StudentContext';

const CATEGORIES = ['OPEN', 'OBC', 'SC', 'ST', 'EWS', 'TFWS', 'SEBC', 'VJ/DT-NT(A)'];
const BRANCHES = ['Computer Engineering', 'Information Technology', 'Artificial Intelligence and Data Science', 'Mechanical Engineering', 'Civil Engineering'];
const LOCATIONS = ['Pune', 'Mumbai', 'Nagpur', 'Nashik', 'Anywhere in Maharashtra'];

function MobileOnboardingScreen() {
  const router = useRouter();
  const { t } = useLanguage();
  const { profile, updateProfile } = useStudent();
  const [step, setStep] = useState(1);
  const [role, setRole] = useState<'student' | 'parent'>(profile.role || 'student');
  const [exam, setExam] = useState(profile.exam || 'MHT-CET');
  const [pct, setPct] = useState(profile.percentile != null ? String(profile.percentile) : '');
  const [category, setCategory] = useState(profile.category || 'OPEN');
  const [branches, setBranches] = useState<string[]>(profile.branches);
  const [locations, setLocations] = useState<string[]>(profile.locations);
  const [err, setErr] = useState('');

  const toggle = (list: string[], setList: (v: string[]) => void, val: string) => {
    const next = list.includes(val) ? list.filter((x) => x !== val) : [...list, val];
    if (next.length > 0) setList(next);
  };

  async function next() {
    setErr('');
    if (step === 2) {
      const n = Number(pct);
      if (!pct.trim() || Number.isNaN(n) || n <= 0 || n > 100) {
        setErr(t('onb.errPct'));
        return;
      }
    }
    if (step === 3 && branches.length === 0) {
      setErr(t('onb.errBranch'));
      return;
    }
    if (step === 4 && locations.length === 0) {
      setErr(t('onb.errCity'));
      return;
    }
    if (step < 4) {
      setStep(step + 1);
      return;
    }
    await updateProfile({
      user_id: session.userId,
      name: profile.name || session.user?.name || t('home.student'),
      role,
      exam,
      percentile: Number(pct),
      category,
      branches,
      locations,
      district: locations[0] === 'Anywhere in Maharashtra' ? 'Maharashtra' : locations[0] || '',
      is_confirmed: true,
    });
    router.replace('/(tabs)/home');
  }

  return (
    <ScrollView style={styles.screen} contentContainerStyle={styles.container}>
      <View style={styles.topRow}>
        <Text style={styles.stepLabel}>{t('onb.step', { n: step, total: 4 })}</Text>
        <LanguageSwitcher />
      </View>
      <View style={styles.barRow}>
        {[1, 2, 3, 4].map((i) => (
          <View key={i} style={[styles.barSeg, i <= step && { backgroundColor: Theme.ink }]} />
        ))}
      </View>

      {step === 1 && (
        <View style={styles.block}>
          <Text style={styles.title}>{t('onb.who')}</Text>
          <Pressable style={[styles.selectCard, role === 'student' && styles.selectOn]} onPress={() => setRole('student')}>
            <Text style={[styles.selectTitle, role === 'student' && { color: Theme.paper }]}>{t('onb.student')}</Text>
            <Text style={styles.selectSub}>{t('onb.studentSub')}</Text>
          </Pressable>
          <Pressable style={[styles.selectCard, role === 'parent' && styles.selectOn]} onPress={() => setRole('parent')}>
            <Text style={[styles.selectTitle, role === 'parent' && { color: Theme.paper }]}>{t('onb.parent')}</Text>
            <Text style={styles.selectSub}>{t('onb.parentSub')}</Text>
          </Pressable>
        </View>
      )}

      {step === 2 && (
        <View style={styles.block}>
          <Text style={styles.title}>{t('onb.exam')}</Text>
          <View style={styles.chipRow}>
            {['MHT-CET', 'JEE Main'].map((e) => (
              <Pressable key={e} style={[styles.chip, exam === e && styles.chipOn]} onPress={() => setExam(e)}>
                <Text style={[styles.chipText, exam === e && styles.chipTextOn]}>{e}</Text>
              </Pressable>
            ))}
          </View>
          <Text style={styles.label}>{t('onb.pct')}</Text>
          <TextInput
            style={styles.input}
            value={pct}
            onChangeText={setPct}
            keyboardType="decimal-pad"
            placeholder={t('onb.pctPh')}
          />
          {!!err && <Text style={styles.err}>{err}</Text>}

          <Text style={styles.label}>{t('onb.category')}</Text>
          <View style={styles.chipRow}>
            {CATEGORIES.map((c) => (
              <Pressable key={c} style={[styles.chip, category === c && styles.chipOn]} onPress={() => setCategory(c)}>
                <Text style={[styles.chipText, category === c && styles.chipTextOn]}>{c}</Text>
              </Pressable>
            ))}
          </View>
        </View>
      )}

      {step === 3 && (
        <View style={styles.block}>
          <Text style={styles.title}>{t('onb.branches')}</Text>
          <View style={styles.chipRow}>
            {BRANCHES.map((b) => (
              <Pressable key={b} style={[styles.chip, branches.includes(b) && styles.chipOn]} onPress={() => toggle(branches, setBranches, b)}>
                <Text style={[styles.chipText, branches.includes(b) && styles.chipTextOn]}>{b}</Text>
              </Pressable>
            ))}
          </View>
          {!!err && <Text style={styles.err}>{err}</Text>}
        </View>
      )}

      {step === 4 && (
        <View style={styles.block}>
          <Text style={styles.title}>{t('onb.cities')}</Text>
          <View style={styles.chipRow}>
            {LOCATIONS.map((l) => (
              <Pressable key={l} style={[styles.chip, locations.includes(l) && styles.chipOn]} onPress={() => toggle(locations, setLocations, l)}>
                <Text style={[styles.chipText, locations.includes(l) && styles.chipTextOn]}>{l}</Text>
              </Pressable>
            ))}
          </View>
          {!!err && <Text style={styles.err}>{err}</Text>}
        </View>
      )}

      <View style={styles.footer}>
        {step > 1 && (
          <Pressable style={styles.backBtn} onPress={() => setStep(step - 1)}>
            <Ionicons name="chevron-back" size={18} color={Theme.ink} />
          </Pressable>
        )}
        <Pressable style={styles.nextBtn} onPress={next}>
          <Text style={styles.nextBtnText}>{step === 4 ? t('onb.finish') : t('common.next')}</Text>
        </Pressable>
      </View>
    </ScrollView>
  );
}

export default withAccess(MobileOnboardingScreen);

const styles = StyleSheet.create({
  topRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  screen: { flex: 1, backgroundColor: Theme.paper },
  container: { padding: 20, gap: 16 },
  stepLabel: { fontSize: 11, fontWeight: '700', color: Theme.iris },
  barRow: { flexDirection: 'row', gap: 6 },
  barSeg: { flex: 1, height: 4, borderRadius: 2, backgroundColor: Theme.line },
  block: { gap: 12, marginTop: 8 },
  title: { fontSize: 24, fontWeight: '800', color: Theme.ink },
  selectCard: { backgroundColor: Theme.white, borderWidth: 1, borderColor: Theme.line, borderRadius: 16, padding: 16, gap: 4 },
  selectOn: { backgroundColor: Theme.ink, borderColor: Theme.ink },
  selectTitle: { fontSize: 16, fontWeight: '700', color: Theme.ink },
  selectSub: { fontSize: 12, color: Theme.mutedDark },
  label: { fontSize: 13, fontWeight: '600', color: Theme.ink },
  input: { backgroundColor: Theme.white, borderWidth: 1, borderColor: Theme.line, borderRadius: 12, height: 46, paddingHorizontal: 14, fontSize: 15, color: Theme.ink },
  err: { color: '#C2410C', fontSize: 12, fontWeight: '600' },
  chipRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  chip: { backgroundColor: Theme.white, borderWidth: 1, borderColor: Theme.line, borderRadius: 999, paddingHorizontal: 12, paddingVertical: 8 },
  chipOn: { backgroundColor: Theme.ink, borderColor: Theme.ink },
  chipText: { fontSize: 13, color: Theme.ink },
  chipTextOn: { color: Theme.paper },
  footer: { flexDirection: 'row', gap: 10, marginTop: 20 },
  backBtn: { width: 48, height: 48, borderRadius: 24, borderWidth: 1, borderColor: Theme.line, backgroundColor: Theme.white, alignItems: 'center', justifyContent: 'center' },
  nextBtn: { flex: 1, height: 48, borderRadius: 999, backgroundColor: Theme.ink, alignItems: 'center', justifyContent: 'center' },
  nextBtnText: { color: Theme.paper, fontSize: 15, fontWeight: '700' },
});
