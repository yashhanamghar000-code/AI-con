import Ionicons from '@expo/vector-icons/Ionicons';
import { useRouter } from 'expo-router';
import React, { useEffect, useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import { Theme } from '@/constants/Theme';
import { api, getConnectionState, onConnectionChange, session, type ConnectionState } from '@/lib/api';
import { useLanguage } from '@/lib/i18n';

/** Actionable "backend unreachable" banner: shows the exact URL tried and how to fix it. */
export function ConnectionBanner({ showFix = true }: { showFix?: boolean }) {
  const { t } = useLanguage();
  const router = useRouter();
  const [state, setState] = useState<ConnectionState>(getConnectionState());
  const [busy, setBusy] = useState(false);

  useEffect(() => onConnectionChange(setState), []);

  if (state.status !== 'offline') return null;

  async function retry() {
    setBusy(true);
    try {
      await api.diagnose();
    } finally {
      setBusy(false);
    }
  }

  return (
    <View style={styles.box} accessibilityRole="alert">
      <View style={styles.row}>
        <Ionicons name="cloud-offline-outline" size={18} color={Theme.ink} />
        <Text style={styles.title}>{t('conn.offlineTitle')}</Text>
      </View>
      <Text style={styles.body}>{t('conn.offlineBody', { url: state.url || session.apiUrl })}</Text>
      <Text style={styles.hint}>{t('conn.hint')}</Text>
      <View style={styles.row}>
        <Pressable style={styles.btn} onPress={retry} disabled={busy}>
          {busy ? <ActivityIndicator size="small" color={Theme.paper} /> : <Text style={styles.btnText}>{t('common.retry')}</Text>}
        </Pressable>
        {showFix && (
          <Pressable style={styles.btnGhost} onPress={() => router.push('/(tabs)/profile')}>
            <Text style={styles.btnGhostText}>{t('conn.openSettings')}</Text>
          </Pressable>
        )}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  box: { backgroundColor: Theme.coralLight, borderColor: Theme.coral, borderWidth: 1, borderRadius: 14, padding: 12, gap: 6, margin: 12, marginBottom: 0 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  title: { fontSize: 14, fontWeight: '800', color: Theme.ink },
  body: { fontSize: 12, color: Theme.ink, lineHeight: 17 },
  hint: { fontSize: 11, color: Theme.muted, lineHeight: 16 },
  btn: { backgroundColor: Theme.ink, borderRadius: 999, paddingHorizontal: 14, paddingVertical: 7, minWidth: 70, alignItems: 'center' },
  btnText: { color: Theme.paper, fontSize: 12, fontWeight: '700' },
  btnGhost: { borderRadius: 999, borderWidth: 1, borderColor: Theme.ink, paddingHorizontal: 14, paddingVertical: 6 },
  btnGhostText: { color: Theme.ink, fontSize: 12, fontWeight: '700' },
});
