import { useLocalSearchParams, useRouter } from 'expo-router';
import React, { useCallback, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { ConnectionBanner } from '@/components/ConnectionBanner';
import { GoogleSignIn } from '@/components/GoogleSignIn';
import { Theme } from '@/constants/Theme';
import { api, ApiError, session } from '@/lib/api';
import { useAppConfig } from '@/lib/appConfig';
import { LanguageSwitcher, useLanguage } from '@/lib/i18n';
import { useStudent } from '@/lib/StudentContext';

export default function MobileAuthScreen() {
  const router = useRouter();
  const { refreshProfile } = useStudent();
  const { t } = useLanguage();
  const [mode, setMode] = useState<'login' | 'signup'>('login');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const params = useLocalSearchParams<{ next?: string; ref?: string }>();
  const toFamily = params.next === '/family';
  const [refCode, setRefCode] = useState(String(params.ref || '').toUpperCase());
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  // Google sign-in found an existing password account with the same email: ask its password once to link.
  const [linkToken, setLinkToken] = useState<string | null>(null);

  async function finish(res: Awaited<ReturnType<typeof api.login>>, isNew: boolean) {
    await session.set(res.token, res.user, res.refresh_token, res.subscription ?? null);
    if (!res.subscription) await api.subscriptionStatus().catch(() => null);
    if (toFamily) {
      router.replace('/family' as never);
      return;
    }
    if (!session.hasAccess) {
      router.replace('/subscribe');
      return;
    }
    await refreshProfile();
    router.replace(isNew ? '/onboarding' : '/(tabs)/home');
  }

  const google = useCallback(async (idToken: string, linkPassword?: string) => {
    setErr('');
    setBusy(true);
    try {
      const res = await api.googleLogin({
        id_token: idToken,
        consent: true,
        ...(linkPassword ? { password: linkPassword } : {}),
        ...(refCode.trim() ? { referral_code: refCode.trim() } : {}),
      });
      setLinkToken(null);
      await finish(res, !!res.created);
    } catch (e) {
      if (e instanceof ApiError && e.code === 'google_link_required') {
        setLinkToken(idToken);
        setPassword('');
      } else {
        setErr(e instanceof Error ? e.message : t('auth.failed'));
      }
    } finally {
      setBusy(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [refCode, t]);
  const googleError = useCallback((msg: string) => setErr(msg), []);

  async function submit() {
    if (linkToken) {
      await google(linkToken, password);
      return;
    }
    setErr('');
    setBusy(true);
    try {
      const res =
        mode === 'signup'
          ? await api.register({ name, email, password, ...(refCode.trim() ? { referral_code: refCode.trim() } : {}) })
          : await api.login({ email, password });
      await session.set(res.token, res.user, res.refresh_token, res.subscription ?? null);
      if (!res.subscription) await api.subscriptionStatus().catch(() => null);
      if (toFamily) {
        // Parents only need a login: the child's plan covers the parent view.
        router.replace('/family' as never);
        return;
      }
      if (!session.hasAccess) {
        // No active plan: the paywall is the only next step (workspace routes are locked).
        router.replace('/subscribe');
        return;
      }
      await refreshProfile();
      router.replace(mode === 'signup' ? '/onboarding' : '/(tabs)/home');
    } catch (e) {
      setErr(e instanceof Error ? e.message : t('auth.failed'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <ScrollView style={styles.screen} contentContainerStyle={styles.container} keyboardShouldPersistTaps="handled">
      <ConnectionBanner showFix={false} />
      <LanguageSwitcher />
      <Text style={styles.title}>{mode === 'signup' ? t('auth.create') : t('auth.welcome')}</Text>
      <Text style={styles.sub}>{t('auth.sub')}</Text>

      {!linkToken && (
        <>
          <GoogleSignIn disabled={busy} onToken={(tok) => google(tok)} onError={googleError} />
          <GoogleDivider />
        </>
      )}
      {!!linkToken && <Text style={styles.linkNote}>{t('auth.linkGoogle')}</Text>}

      {!linkToken && (
      <View style={styles.seg}>
        <Pressable style={[styles.segBtn, mode === 'login' && styles.segOn]} onPress={() => setMode('login')}>
          <Text style={[styles.segText, mode === 'login' && { color: Theme.paper }]}>{t('auth.login')}</Text>
        </Pressable>
        <Pressable style={[styles.segBtn, mode === 'signup' && styles.segOn]} onPress={() => setMode('signup')}>
          <Text style={[styles.segText, mode === 'signup' && { color: Theme.paper }]}>{t('auth.signup')}</Text>
        </Pressable>
      </View>
      )}

      {mode === 'signup' && !linkToken && (
        <TextInput style={styles.input} value={name} onChangeText={setName} placeholder={t('auth.name')} placeholderTextColor={Theme.muted} />
      )}
      {mode === 'signup' && !linkToken && (
        <TextInput
          style={styles.input}
          value={refCode}
          onChangeText={(v) => setRefCode(v.toUpperCase())}
          placeholder={t('ref.field')}
          placeholderTextColor={Theme.muted}
          autoCapitalize="characters"
          maxLength={24}
        />
      )}
      {!linkToken && (
      <TextInput
        style={styles.input}
        value={email}
        onChangeText={setEmail}
        placeholder={t('auth.email')}
        placeholderTextColor={Theme.muted}
        autoCapitalize="none"
        keyboardType="email-address"
      />
      )}
      <TextInput
        style={styles.input}
        value={password}
        onChangeText={setPassword}
        placeholder={t('auth.password')}
        placeholderTextColor={Theme.muted}
        secureTextEntry
      />

      {!!err && <Text style={styles.err}>{err}</Text>}

      <Pressable style={[styles.btn, busy && { opacity: 0.5 }]} disabled={busy} onPress={submit}>
        <Text style={styles.btnText}>{busy ? t('common.wait') : linkToken ? t('auth.linkButton') : mode === 'signup' ? t('auth.create') : t('auth.login')}</Text>
      </Pressable>
      {!!linkToken && (
        <Pressable onPress={() => { setLinkToken(null); setErr(''); }} accessibilityRole="button">
          <Text style={styles.cancel}>{t('common.back')}</Text>
        </Pressable>
      )}
    </ScrollView>
  );
}

/** "or" line between the Google button and the email form; hidden when Google is not set up. */
function GoogleDivider() {
  const { t } = useLanguage();
  const { config, feature } = useAppConfig();
  if (!config?.google?.enabled || !feature('google_login')) return null;
  return (
    <View style={styles.orRow}>
      <View style={styles.orLine} />
      <Text style={styles.orText}>{t('auth.or')}</Text>
      <View style={styles.orLine} />
    </View>
  );
}

const styles = StyleSheet.create({
  orRow: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  orLine: { flex: 1, height: 1, backgroundColor: Theme.line },
  orText: { fontSize: 12, color: Theme.muted, fontWeight: '600' },
  linkNote: { fontSize: 14, color: Theme.ink2, backgroundColor: Theme.skyLight, borderRadius: 14, padding: 12, lineHeight: 20 },
  cancel: { textAlign: 'center', color: Theme.muted, fontSize: 14, fontWeight: '600', paddingVertical: 6 },
  screen: { flex: 1, backgroundColor: Theme.paper },
  container: { padding: 20, gap: 14, maxWidth: 520, width: '100%', alignSelf: 'center' },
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
