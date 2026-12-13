import { Redirect } from 'expo-router';
import React from 'react';
import { ActivityIndicator, View } from 'react-native';
import { FamilyScreen } from '@/components/Admission';
import { Theme } from '@/constants/Theme';
import { useAccess } from '@/lib/access';

/** Parent view: a login is enough (the child's plan covers it). */
export default function FamilyRoute() {
  const { ready, signedIn } = useAccess();
  if (!ready) {
    return (
      <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: Theme.paper }}>
        <ActivityIndicator size="large" color={Theme.ink} />
      </View>
    );
  }
  if (!signedIn) return <Redirect href={{ pathname: '/auth', params: { next: '/family' } }} />;
  return <FamilyScreen />;
}
