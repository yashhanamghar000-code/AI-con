import { Tabs } from 'expo-router';
import { RequireAccess } from '@/components/RequireAccess';
import { TabBar } from '@/components/TabBar';
import { useLanguage } from '@/lib/i18n';

// Same bottom dock as the website (components/TabBar.tsx). It stays visible on every tab, chat included.
export default function TabLayout() {
  const { t } = useLanguage();
  return (
    <RequireAccess>
      <Tabs tabBar={(props) => <TabBar {...props} />} screenOptions={{ headerShown: false }}>
        <Tabs.Screen name="home" options={{ title: t('tab.home') }} />
        <Tabs.Screen name="chat" options={{ title: t('tab.chat') }} />
        <Tabs.Screen name="colleges" options={{ title: t('tab.colleges') }} />
        <Tabs.Screen name="tools" options={{ title: t('tab.tools') }} />
        <Tabs.Screen name="journey" options={{ title: t('tab.journey') }} />
        <Tabs.Screen name="profile" options={{ title: t('tab.profile') }} />
      </Tabs>
    </RequireAccess>
  );
}
