import { useFonts } from 'expo-font';
import { Stack } from 'expo-router';
import * as SplashScreen from 'expo-splash-screen';
import { StatusBar } from 'expo-status-bar';
import { useEffect } from 'react';
import 'react-native-reanimated';
import { Theme } from '@/constants/Theme';
import { AccessProvider } from '@/lib/access';
import { AppConfigProvider, AppGate } from '@/lib/appConfig';
import { LanguageProvider, useLanguage } from '@/lib/i18n';
import { StudentProvider } from '@/lib/StudentContext';

export { ErrorBoundary } from 'expo-router';

export const unstable_settings = {
  initialRouteName: 'index',
};

SplashScreen.preventAutoHideAsync();

export default function RootLayout() {
  const [loaded, error] = useFonts({
    SpaceMono: require('../assets/fonts/SpaceMono-Regular.ttf'),
  });

  useEffect(() => {
    if (error) throw error;
  }, [error]);

  useEffect(() => {
    if (loaded) {
      SplashScreen.hideAsync();
    }
  }, [loaded]);

  if (!loaded) return null;

  return (
    <LanguageProvider>
      <AppConfigProvider>
        <AppGate>
          <AccessProvider>
            <StudentProvider>
              <StatusBar style="dark" />
              <RootStack />
            </StudentProvider>
          </AccessProvider>
        </AppGate>
      </AppConfigProvider>
    </LanguageProvider>
  );
}

function RootStack() {
  const { t } = useLanguage();
  return (
    <Stack
      screenOptions={{
        headerStyle: { backgroundColor: Theme.paper },
        headerTintColor: Theme.ink,
        headerShadowVisible: false,
        contentStyle: { backgroundColor: Theme.paper },
      }}
    >
      {/* Public */}
      <Stack.Screen name="index" options={{ headerShown: false }} />
      <Stack.Screen name="auth" options={{ title: t('screen.auth'), presentation: 'modal' }} />
      <Stack.Screen name="subscribe" options={{ title: t('screen.subscribe') }} />
      {/* Workspace: each screen is wrapped in <RequireAccess> (auth + active plan) */}
      <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
      <Stack.Screen name="onboarding" options={{ title: t('screen.onboarding'), presentation: 'modal' }} />
      <Stack.Screen name="college/[id]" options={{ title: t('screen.college') }} />
      <Stack.Screen name="compare" options={{ title: t('screen.compare') }} />
      <Stack.Screen name="documents" options={{ title: t('screen.documents') }} />
      <Stack.Screen name="tools/aptitude" options={{ title: t('apt.title') }} />
      <Stack.Screen name="tools/branches" options={{ title: t('br.title') }} />
      <Stack.Screen name="tools/practice" options={{ title: t('pr.title') }} />
      <Stack.Screen name="tools/option-form" options={{ title: t('of.title') }} />
      <Stack.Screen name="tools/allotment" options={{ title: t('al.title') }} />
      <Stack.Screen name="tools/simulator" options={{ title: t('sim.title') }} />
      <Stack.Screen name="tools/costs" options={{ title: t('cost.title') }} />
      <Stack.Screen name="notifications" options={{ title: t('nt.title') }} />
      <Stack.Screen name="family" options={{ title: t('fam.title') }} />
    </Stack>
  );
}
