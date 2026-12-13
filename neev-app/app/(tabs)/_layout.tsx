import Ionicons from '@expo/vector-icons/Ionicons';
import { Tabs } from 'expo-router';
import { Platform } from 'react-native';
import { RequireAccess } from '@/components/RequireAccess';
import { Theme } from '@/constants/Theme';
import { useLanguage } from '@/lib/i18n';

export default function TabLayout() {
  const { t } = useLanguage();
  return (
    <RequireAccess>
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: Theme.volt,
        tabBarInactiveTintColor: Theme.mutedDark,
        tabBarHideOnKeyboard: false,
        tabBarStyle: {
          backgroundColor: Theme.ink,
          borderTopColor: Theme.ink3,
          borderTopWidth: 1,
          height: Platform.OS === 'ios' ? 84 : 72,
          paddingBottom: Platform.OS === 'ios' ? 24 : 8,
          paddingTop: 8,
        },
        tabBarLabelStyle: {
          fontSize: 11,
          lineHeight: 14,
          fontWeight: '600',
        },
      }}
    >
      <Tabs.Screen
        name="home"
        options={{
          title: t('tab.home'),
          tabBarIcon: ({ color, size }) => <Ionicons name="home-outline" size={size} color={typeof color === 'string' ? color : Theme.volt} />,
        }}
      />
      <Tabs.Screen
        name="chat"
        options={{
          title: t('tab.chat'),
          // Keep downside dashboard ALWAYS visible even when Chatbot is open
          tabBarStyle: {
            display: 'flex',
            backgroundColor: Theme.ink,
            borderTopColor: Theme.ink3,
            borderTopWidth: 1,
            height: Platform.OS === 'ios' ? 84 : 72,
            paddingBottom: Platform.OS === 'ios' ? 24 : 8,
            paddingTop: 8,
          },
          tabBarIcon: ({ color, size }) => <Ionicons name="sparkles-outline" size={size} color={typeof color === 'string' ? color : Theme.volt} />,
        }}
      />
      <Tabs.Screen
        name="colleges"
        options={{
          title: t('tab.colleges'),
          tabBarIcon: ({ color, size }) => <Ionicons name="business-outline" size={size} color={typeof color === 'string' ? color : Theme.volt} />,
        }}
      />
      <Tabs.Screen
        name="tools"
        options={{
          title: t('tab.tools'),
          tabBarIcon: ({ color, size }) => <Ionicons name="compass-outline" size={size} color={typeof color === 'string' ? color : Theme.volt} />,
        }}
      />
      <Tabs.Screen
        name="journey"
        options={{
          title: t('tab.journey'),
          tabBarIcon: ({ color, size }) => <Ionicons name="git-branch-outline" size={size} color={typeof color === 'string' ? color : Theme.volt} />,
        }}
      />
      <Tabs.Screen
        name="profile"
        options={{
          title: t('tab.profile'),
          tabBarIcon: ({ color, size }) => <Ionicons name="person-outline" size={size} color={typeof color === 'string' ? color : Theme.volt} />,
        }}
      />
    </Tabs>
    </RequireAccess>
  );
}
