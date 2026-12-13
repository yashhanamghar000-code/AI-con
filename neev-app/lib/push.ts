/**
 * Push alerts (CAP dates, results, deadlines). Asks permission only when the student taps
 * "Turn on alerts", then sends the Expo push token to the backend. Web has no Expo push.
 */
import Constants from 'expo-constants';
import { Platform } from 'react-native';
import { api } from '@/lib/api';

export type PushState = 'on' | 'off' | 'denied' | 'unsupported';

async function load() {
  if (Platform.OS === 'web') return null;
  try {
    return await import('expo-notifications');
  } catch {
    return null;
  }
}

export async function pushState(): Promise<PushState> {
  const N = await load();
  if (!N) return 'unsupported';
  const p = await N.getPermissionsAsync();
  if (p.granted) return 'on';
  return p.canAskAgain === false ? 'denied' : 'off';
}

/** Ask permission (if needed) and register this phone. Safe to call repeatedly. */
export async function enablePush(language: string, ask = true): Promise<PushState> {
  const N = await load();
  if (!N) return 'unsupported';
  let perm = await N.getPermissionsAsync();
  if (!perm.granted && ask && perm.canAskAgain !== false) perm = await N.requestPermissionsAsync();
  if (!perm.granted) return perm.canAskAgain === false ? 'denied' : 'off';
  if (Platform.OS === 'android') {
    await N.setNotificationChannelAsync('cap-alerts', { name: 'CAP alerts', importance: N.AndroidImportance.HIGH });
  }
  const extra = (Constants.expoConfig?.extra || {}) as { eas?: { projectId?: string } };
  const projectId = extra.eas?.projectId || (Constants as unknown as { easConfig?: { projectId?: string } }).easConfig?.projectId;
  const token = (await N.getExpoPushTokenAsync(projectId ? { projectId } : undefined)).data;
  await api.registerPushToken(token, Platform.OS, language);
  return 'on';
}
