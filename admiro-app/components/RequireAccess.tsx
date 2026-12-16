import { Redirect } from 'expo-router';
import React from 'react';
import { ActivityIndicator, StyleSheet, View } from 'react-native';
import { Theme } from '@/constants/Theme';
import { useAccess } from '@/lib/access';

/**
 * Auth + active-subscription guard for every workspace screen.
 * Nothing protected renders until access is confirmed, so deep links
 * (admiroapp://college/06006, /compare?codes=…) cannot bypass the paywall.
 */
export function RequireAccess({ children }: { children: React.ReactNode }) {
  const { ready, signedIn, subscribed } = useAccess();
  if (!ready) {
    return (
      <View style={styles.center}>
        <ActivityIndicator size="large" color={Theme.ink} />
      </View>
    );
  }
  if (!signedIn) return <Redirect href="/auth" />;
  if (!subscribed) return <Redirect href="/subscribe" />;
  return <>{children}</>;
}

export function withAccess<P extends object>(Screen: React.ComponentType<P>) {
  function Guarded(props: P) {
    return (
      <RequireAccess>
        <Screen {...props} />
      </RequireAccess>
    );
  }
  Guarded.displayName = `withAccess(${Screen.displayName || Screen.name || 'Screen'})`;
  return Guarded;
}

const styles = StyleSheet.create({
  center: { flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: Theme.paper },
});
