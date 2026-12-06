import { useFonts } from 'expo-font';
import { Stack } from 'expo-router';
import * as SplashScreen from 'expo-splash-screen';
import { StatusBar } from 'expo-status-bar';
import { useEffect } from 'react';
import 'react-native-reanimated';
import { Theme } from '@/constants/Theme';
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
    <StudentProvider>
      <StatusBar style="dark" />
      <Stack
        screenOptions={{
          headerStyle: { backgroundColor: Theme.paper },
          headerTintColor: Theme.ink,
          headerShadowVisible: false,
          contentStyle: { backgroundColor: Theme.paper },
        }}
      >
        <Stack.Screen name="index" options={{ headerShown: false }} />
        <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
        <Stack.Screen name="onboarding" options={{ title: 'Student Onboarding', presentation: 'modal' }} />
        <Stack.Screen name="auth" options={{ title: 'Sign In / Create Account', presentation: 'modal' }} />
        <Stack.Screen name="college/[id]" options={{ title: 'College Details' }} />
        <Stack.Screen name="compare" options={{ title: 'Compare Colleges' }} />
        <Stack.Screen name="documents" options={{ title: 'CAP Document Checklist' }} />
      </Stack>
    </StudentProvider>
  );
}
