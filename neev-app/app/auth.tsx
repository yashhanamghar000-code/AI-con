import { useRouter } from 'expo-router';
import React, { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { Theme } from '@/constants/Theme';
import { api, session } from '@/lib/api';
import { useStudent } from '@/lib/StudentContext';

export default function MobileAuthScreen() {
  const router = useRouter();
  const { refreshProfile } = useStudent();
  const [mode, setMode] = useState<'login' | 'signup'>('login');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit() {
    setErr('');
    setBusy(true);
    try {
      const res = mode === 'signup' ? await api.register({ name, email, password }) : await api.login({ email, password });
      await session.set(res.token, res.user, res.refresh_token);
      await refreshProfile();
      router.replace(mode === 'signup' ? '/onboarding' : '/(tabs)/home');
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Authentication failed.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <ScrollView style={styles.screen} contentContainerStyle={styles.container}>
      <Text style={styles.title}>{mode === 'signup' ? 'Create Account' : 'Welcome Back'}</Text>
      <Text style={styles.sub}>Sync your shortlist, CAP documents, and chat history across phone and web.</Text>

      <View style={styles.seg}>
        <Pressable style={[styles.segBtn, mode === 'login' && styles.segOn]} onPress={() => setMode('login')}>
          <Text style={[styles.segText, mode === 'login' && { color: Theme.paper }]}>Log In</Text>
        </Pressable>
        <Pressable style={[styles.segBtn, mode === 'signup' && styles.segOn]} onPress={() => setMode('signup')}>
          <Text style={[styles.segText, mode === 'signup' && { color: Theme.paper }]}>Sign Up</Text>
        </Pressable>
      </View>

      {mode === 'signup' && (
        <TextInput style={styles.input} value={name} onChangeText={setName} placeholder="Full Name" />
      )}
      <TextInput style={styles.input} value={email} onChangeText={setEmail} placeholder="Email" autoCapitalize="none" keyboardType="email-address" />
      <TextInput style={styles.input} value={password} onChangeText={setPassword} placeholder="Password (min 6 chars)" secureTextEntry />

      {!!err && <Text style={styles.err}>{err}</Text>}

      <Pressable style={[styles.btn, busy && { opacity: 0.5 }]} disabled={busy} onPress={submit}>
        <Text style={styles.btnText}>{busy ? 'Please wait…' : mode === 'signup' ? 'Create Account' : 'Log In'}</Text>
      </Pressable>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: Theme.paper },
  container: { padding: 20, gap: 14 },
  title: { fontSize: 26, fontWeight: '800', color: Theme.ink },
  sub: { fontSize: 13, color: Theme.muted },
  seg: { flexDirection: 'row', backgroundColor: Theme.white, borderRadius: 999, borderWidth: 1, borderColor: Theme.line, padding: 4 },
  segBtn: { flex: 1, paddingVertical: 10, borderRadius: 999, alignItems: 'center' },
  segOn: { backgroundColor: Theme.ink },
  segText: { fontSize: 13, fontWeight: '700', color: Theme.ink },
  input: { backgroundColor: Theme.white, borderWidth: 1, borderColor: Theme.line, borderRadius: 14, height: 48, paddingHorizontal: 14, fontSize: 15, color: Theme.ink },
  err: { color: '#C2410C', fontSize: 13, fontWeight: '600' },
  btn: { backgroundColor: Theme.ink, borderRadius: 999, paddingVertical: 14, alignItems: 'center', marginTop: 6 },
  btnText: { color: Theme.paper, fontSize: 15, fontWeight: '700' },
});
