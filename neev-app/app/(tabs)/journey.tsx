import Ionicons from '@expo/vector-icons/Ionicons';
import { useRouter } from 'expo-router';
import React from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Theme } from '@/constants/Theme';
import { useStudent } from '@/lib/StudentContext';

const CAP_STAGES = [
  { state: 'done', step: 'STEP 1', title: 'Registration & FC verification', desc: 'Online CAP registration and document scrutiny.' },
  { state: 'done', step: 'STEP 2', title: 'Provisional & final merit list', desc: 'Confirm your State Merit Rank and category.' },
  { state: 'current', step: 'CAP ROUND 1', title: 'Fill your CAP option form', desc: 'Order choices from Dream (#1) to Safety backups.' },
  { state: 'upcoming', step: 'CAP ROUND 1', title: 'Seat allotment', desc: 'Option #1 auto-freezes if allotted in Round 1.' },
  { state: 'upcoming', step: 'DECIDE', title: 'Freeze, Betterment, or Float', desc: 'Confirm seat acceptance within official window.' },
];

export default function MobileJourneyScreen() {
  const router = useRouter();
  const { profile, shortlistedCodes, documents } = useStudent();
  const mandatory = documents.filter((d) => d.status !== 'notNeeded' && d.status !== 'conditional');
  const pending = mandatory.filter((d) => d.status !== 'done').length;

  return (
    <SafeAreaView style={styles.safe} edges={['top']}>
      <ScrollView contentContainerStyle={styles.container} showsVerticalScrollIndicator={false}>
        <Text style={styles.title}>Admission Journey</Text>
        <Text style={styles.sub}>
          {profile.exam} · {profile.category}
          {profile.locations.length ? ` · ${profile.locations.join(', ')}` : ' · Preferences not set'}
        </Text>

        <View style={styles.inkCard}>
          <Text style={styles.voltLabel}>CAP WORKFLOW TRACKER</Text>
          <Text style={styles.inkTitle}>CAP Round 1 · Option Form</Text>
          <View style={styles.actionBox}>
            <Text style={styles.actionText}>
              • {shortlistedCodes.length > 0 ? `${shortlistedCodes.length} colleges shortlisted` : 'Shortlist Reach, Match & Safety colleges'}
            </Text>
            <Text style={styles.actionText}>
              • {pending > 0 ? `${pending} mandatory documents pending for ${profile.category}` : `All ${mandatory.length} documents ready!`}
            </Text>
          </View>
          <Pressable style={styles.voltBtn} onPress={() => router.push('/documents')}>
            <Text style={styles.voltBtnText}>Open Document Checklist ({profile.category}) →</Text>
          </Pressable>
        </View>

        <View style={styles.timelineCard}>
          {CAP_STAGES.map((s) => (
            <View key={s.title} style={styles.stepRow}>
              <View
                style={[
                  styles.dot,
                  s.state === 'done' && { backgroundColor: Theme.mint },
                  s.state === 'current' && { backgroundColor: Theme.volt, borderWidth: 2, borderColor: Theme.ink },
                  s.state === 'upcoming' && { backgroundColor: Theme.paper, borderWidth: 1, borderColor: Theme.line },
                ]}
              >
                {s.state === 'done' && <Ionicons name="checkmark" size={14} color={Theme.ink} />}
              </View>
              <View style={{ flex: 1, gap: 2 }}>
                <Text style={styles.stepKicker}>{s.step}</Text>
                <Text style={styles.stepTitle}>{s.title}</Text>
                <Text style={styles.stepDesc}>{s.desc}</Text>
              </View>
            </View>
          ))}
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: Theme.paper },
  container: { padding: 16, gap: 14, paddingBottom: 24 },
  title: { fontSize: 26, fontWeight: '800', color: Theme.ink },
  sub: { fontSize: 13, color: Theme.muted },
  inkCard: { backgroundColor: Theme.ink, borderRadius: 20, padding: 18, gap: 10 },
  voltLabel: { fontSize: 11, fontWeight: '700', color: Theme.volt },
  inkTitle: { fontSize: 19, fontWeight: '700', color: Theme.paper },
  actionBox: { backgroundColor: Theme.ink2, borderRadius: 12, padding: 12, gap: 6 },
  actionText: { fontSize: 13, color: Theme.paper },
  voltBtn: { backgroundColor: Theme.volt, borderRadius: 999, paddingVertical: 11, alignItems: 'center' },
  voltBtnText: { fontSize: 13, fontWeight: '700', color: Theme.ink },
  timelineCard: { backgroundColor: Theme.white, borderRadius: 20, borderWidth: 1, borderColor: Theme.line, padding: 16, gap: 16 },
  stepRow: { flexDirection: 'row', gap: 12, alignItems: 'flex-start' },
  dot: { width: 26, height: 26, borderRadius: 13, alignItems: 'center', justifyContent: 'center', marginTop: 2 },
  stepKicker: { fontSize: 10, fontWeight: '700', color: Theme.iris },
  stepTitle: { fontSize: 15, fontWeight: '700', color: Theme.ink },
  stepDesc: { fontSize: 12, color: Theme.muted },
});
