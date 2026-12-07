import { useRouter } from 'expo-router';
import React, { useEffect, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Theme } from '@/constants/Theme';
import { api, session } from '@/lib/api';
import { useStudent } from '@/lib/StudentContext';

const CATEGORIES = ['OPEN', 'OBC', 'SC', 'ST', 'EWS', 'TFWS', 'SEBC'];
const BRANCHES = ['Computer Engineering', 'Information Technology', 'Artificial Intelligence and Data Science', 'Mechanical Engineering'];
const LOCATIONS = ['Pune', 'Mumbai', 'Nagpur', 'Nashik', 'Anywhere in Maharashtra'];

export default function MobileProfileScreen() {
  const router = useRouter();
  const { profile, completion, updateProfile, refreshProfile, resetProfile } = useStudent();

  const [name, setName] = useState(profile.name || session.user?.name || '');
  const [percentile, setPercentile] = useState(profile.percentile != null ? String(profile.percentile) : '');
  const [category, setCategory] = useState(profile.category || 'OPEN');
  const [branches, setBranches] = useState<string[]>(profile.branches);
  const [locations, setLocations] = useState<string[]>(profile.locations);
  const [apiUrl, setApiUrl] = useState(session.apiUrl);
  const [statusMsg, setStatusMsg] = useState('');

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

  async function saveProfile() {
    setStatusMsg('');
    await session.setApiUrl(apiUrl);
    const pctNum = percentile.trim() === '' ? null : Number(percentile);
    await updateProfile({
      user_id: session.userId,
      name: name.trim() || 'Student',
      percentile: pctNum != null && !Number.isNaN(pctNum) ? pctNum : null,
      category,
      branches,
      locations,
      district: locations[0] === 'Anywhere in Maharashtra' ? 'Maharashtra' : locations[0] || 'Pune',
      is_confirmed: true,
    });
    try {
      await api.health();
      setStatusMsg('Saved & connected to Neev backend.');
    } catch {
      setStatusMsg('Saved locally (backend unreachable at this URL).');
    }
  }

  return (
    <SafeAreaView style={styles.safe} edges={['top']}>
      <ScrollView contentContainerStyle={styles.container} showsVerticalScrollIndicator={false}>
        <View style={styles.headerRow}>
          <View style={styles.avatar}>
            <Text style={styles.avatarText}>{(name || 'ST').slice(0, 2).toUpperCase()}</Text>
          </View>
          <View style={{ flex: 1 }}>
            <Text style={styles.name}>{name || 'Student Profile'}</Text>
            <Text style={styles.sub}>Profile {Math.round(completion * 100)}% complete</Text>
          </View>
          <Pressable style={styles.outlineBtn} onPress={() => router.push('/auth')}>
            <Text style={styles.outlineText}>{session.user ? 'Account' : 'Log In'}</Text>
          </Pressable>
        </View>

        <View style={styles.card}>
          <Text style={styles.kicker}>ACADEMIC PROFILE</Text>
          <Text style={styles.label}>Full Name</Text>
          <TextInput style={styles.input} value={name} onChangeText={setName} placeholder="Enter your name" />

          <Text style={styles.label}>{profile.exam} Percentile</Text>
          <TextInput
            style={styles.input}
            value={percentile}
            onChangeText={setPercentile}
            keyboardType="decimal-pad"
            placeholder="e.g. 94.50"
          />

          <Text style={styles.label}>Category / Seat Quota</Text>
          <View style={styles.chipRow}>
            {CATEGORIES.map((c) => (
              <Pressable key={c} style={[styles.chip, category === c && styles.chipOn]} onPress={() => setCategory(c)}>
                <Text style={[styles.chipText, category === c && styles.chipTextOn]}>{c}</Text>
              </Pressable>
            ))}
          </View>

          <Text style={styles.label}>Preferred Branches</Text>
          <View style={styles.chipRow}>
            {BRANCHES.map((b) => (
              <Pressable key={b} style={[styles.chip, branches.includes(b) && styles.chipOn]} onPress={() => toggle(branches, setBranches, b)}>
                <Text style={[styles.chipText, branches.includes(b) && styles.chipTextOn]}>{b}</Text>
              </Pressable>
            ))}
          </View>

          <Text style={styles.label}>Preferred Cities</Text>
          <View style={styles.chipRow}>
            {LOCATIONS.map((l) => (
              <Pressable key={l} style={[styles.chip, locations.includes(l) && styles.chipOn]} onPress={() => toggle(locations, setLocations, l)}>
                <Text style={[styles.chipText, locations.includes(l) && styles.chipTextOn]}>{l}</Text>
              </Pressable>
            ))}
          </View>
        </View>

        <View style={styles.card}>
          <Text style={styles.kicker}>BACKEND API CONNECTION (EXPO)</Text>
          <Text style={styles.label}>FastAPI Server URL</Text>
          <TextInput style={styles.input} value={apiUrl} onChangeText={setApiUrl} autoCapitalize="none" />
          <Text style={styles.hint}>Default auto-detects LAN host for Expo Go or 10.0.2.2:8000 for Android emulator.</Text>
        </View>

        {!!statusMsg && (
          <View style={styles.msgBox}>
            <Text style={styles.msgText}>{statusMsg}</Text>
          </View>
        )}

        <Pressable style={styles.darkBtn} onPress={saveProfile}>
          <Text style={styles.darkBtnText}>Save &amp; Sync Profile</Text>
        </Pressable>

        <Pressable style={styles.logoutBtn} onPress={() => router.push('/')}>
          <Text style={styles.outlineText}>View Welcome Landing Page</Text>
        </Pressable>

        <Pressable
          style={styles.logoutBtn}
          onPress={async () => {
            await resetProfile();
            setStatusMsg('Cleared cached profile & local data.');
          }}
        >
          <Text style={styles.outlineText}>Clear Cached Data &amp; Reset</Text>
        </Pressable>

        {session.user && (
          <Pressable
            style={styles.logoutBtn}
            onPress={async () => {
              await session.clear();
              await refreshProfile();
            }}
          >
            <Text style={styles.outlineText}>Log Out</Text>
          </Pressable>
        )}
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
  logoutBtn: { borderWidth: 1.5, borderColor: Theme.ink, borderRadius: 999, paddingVertical: 12, alignItems: 'center' },
});
