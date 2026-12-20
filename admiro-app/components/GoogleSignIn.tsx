/**
 * "Continue with Google" for the mobile app (expo-auth-session). It only renders when the Admiro team
 * has set the Google client ID for this platform on the server (GET /api/config → google).
 * The ID token goes to POST /api/auth/google; the server checks it with Google before logging in.
 */
import Ionicons from '@expo/vector-icons/Ionicons';
import * as Google from 'expo-auth-session/providers/google';
import * as WebBrowser from 'expo-web-browser';
import React, { useEffect, useRef } from 'react';
import { Platform, Pressable, StyleSheet, Text } from 'react-native';
import { Theme } from '@/constants/Theme';
import { useAppConfig } from '@/lib/appConfig';
import { useLanguage } from '@/lib/i18n';

WebBrowser.maybeCompleteAuthSession();

type Props = { disabled?: boolean; onToken: (idToken: string) => void; onError: (msg: string) => void };

export function GoogleSignIn(props: Props) {
  const { config, feature } = useAppConfig();
  const g = config?.google;
  if (!g?.enabled || !feature('google_login')) return null;
  const platformId = Platform.OS === 'ios' ? g.ios_client_id : Platform.OS === 'android' ? g.android_client_id : g.web_client_id;
  if (!platformId) return null;
  return <GoogleButton {...props} webClientId={g.web_client_id} iosClientId={g.ios_client_id} androidClientId={g.android_client_id} />;
}

function GoogleButton({ disabled, onToken, onError, webClientId, iosClientId, androidClientId }: Props & { webClientId: string; iosClientId: string; androidClientId: string }) {
  const { t } = useLanguage();
  const [request, response, promptAsync] = Google.useIdTokenAuthRequest({
    webClientId: webClientId || undefined,
    iosClientId: iosClientId || undefined,
    androidClientId: androidClientId || undefined,
    selectAccount: true,
  });
  const handled = useRef<string | null>(null);

  useEffect(() => {
    if (!response) return;
    if (response.type === 'success') {
      const token = response.params?.id_token || response.authentication?.idToken;
      if (token && handled.current !== token) {
        handled.current = token;
        onToken(token);
      } else if (!token) {
        onError(t('auth.failed'));
      }
    } else if (response.type === 'error') {
      onError(response.error?.message || t('auth.failed'));
    }
  }, [response, onToken, onError, t]);

  return (
    <Pressable
      style={[styles.btn, (!request || disabled) && { opacity: 0.5 }]}
      disabled={!request || disabled}
      onPress={() => promptAsync().catch(() => onError(t('auth.failed')))}
      accessibilityRole="button"
    >
      <Ionicons name="logo-google" size={18} color={Theme.ink} />
      <Text style={styles.text}>{t('auth.google')}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  btn: {
    flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 10, backgroundColor: Theme.white,
    borderWidth: 1, borderColor: Theme.line, borderRadius: 999, paddingVertical: 13,
  },
  text: { fontSize: 15, fontWeight: '700', color: Theme.ink },
});
