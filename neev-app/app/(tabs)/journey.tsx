import Ionicons from '@expo/vector-icons/Ionicons';
import { useRouter } from 'expo-router';
import React, { useEffect, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Theme } from '@/constants/Theme';
import { api, type JourneyFeed } from '@/lib/api';
import { useStudent } from '@/lib/StudentContext';

export default function MobileJourneyScreen() {
  const router = useRouter();
  const { profile, shortlistedCodes, documents } = useStudent();
  const mandatory = documents.filter((d) => d.status !== 'notNeeded' && d.status !== 'conditional');
  const pending = mandatory.filter((d) => d.status !== 'done').length;
  const [feed, setFeed] = useState<JourneyFeed | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    api.journeyEvents().then(setFeed).catch(() => setFailed(true));
  }, []);

  return (
    <SafeAreaView style={styles.safe} edges={['top']}>
      <ScrollView contentContainerStyle={styles.container} showsVerticalScrollIndicator={false}>
        <Text style={styles.title}>Admission Journey</Text>
        <Text style={styles.sub}>
          {profile.exam} · {profile.category}
          {profile.locations.length ? ` · ${profile.locations.join(', ')}` : ' · Preferences not set'}
        </Text>

        <View style={styles.inkCard}>
          <Text style={styles.voltLabel}>YOUR CHECKLIST</Text>
          <Text style={styles.inkTitle}>Your progress</Text>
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
          <Text style={styles.stepKicker}>OFFICIAL UPDATES</Text>
          <Text style={styles.stepDesc}>
            {failed ? 'Unable to verify official updates right now. Check the official CAP portal.' : feed?.verification.message ?? 'Checking official sources…'}
          </Text>
          {feed?.events.map((e) => (
            <View key={e.event_id} style={styles.stepRow}>
              <View style={{ flex: 1, gap: 2 }}>
                <Text style={styles.stepKicker}>
                  {e.event_type.replace('_', ' ').toUpperCase()} · {e.status.toUpperCase()}
                  {e.revision > 1 ? ` · REVISED v${e.revision}` : ''}
                </Text>
                <Text style={styles.stepTitle}>{e.title}</Text>
                <Text style={styles.stepDesc}>
                  {e.date_known ? [e.scheduled_start, e.scheduled_end].filter(Boolean).join(' → ') : 'Date not published in the source notice'}
                </Text>
                <Text style={styles.stepDesc}>Last verified {new Date(e.last_verified_at).toLocaleString('en-IN')}</Text>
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
