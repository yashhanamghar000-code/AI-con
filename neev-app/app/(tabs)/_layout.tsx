import Ionicons from '@expo/vector-icons/Ionicons';
import { Tabs } from 'expo-router';
import { Platform } from 'react-native';
import { Theme } from '@/constants/Theme';

export default function TabLayout() {
  return (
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
          height: Platform.OS === 'ios' ? 84 : 66,
          paddingBottom: Platform.OS === 'ios' ? 24 : 10,
          paddingTop: 8,
        },
        tabBarLabelStyle: {
          fontSize: 11,
          fontWeight: '600',
        },
      }}
    >
      <Tabs.Screen
        name="index"
        options={{
          title: 'Home',
          tabBarIcon: ({ color, size }) => <Ionicons name="home-outline" size={size} color={typeof color === 'string' ? color : Theme.volt} />,
        }}
      />
      <Tabs.Screen
        name="chat"
        options={{
          title: 'Neev AI',
          // Keep downside dashboard ALWAYS visible even when Chatbot is open
          tabBarStyle: {
            display: 'flex',
            backgroundColor: Theme.ink,
            borderTopColor: Theme.ink3,
            borderTopWidth: 1,
            height: Platform.OS === 'ios' ? 84 : 66,
            paddingBottom: Platform.OS === 'ios' ? 24 : 10,
            paddingTop: 8,
          },
          tabBarIcon: ({ color, size }) => <Ionicons name="sparkles-outline" size={size} color={typeof color === 'string' ? color : Theme.volt} />,
        }}
      />
      <Tabs.Screen
        name="colleges"
        options={{
          title: 'Colleges',
          tabBarIcon: ({ color, size }) => <Ionicons name="business-outline" size={size} color={typeof color === 'string' ? color : Theme.volt} />,
        }}
      />
      <Tabs.Screen
        name="journey"
        options={{
          title: 'Journey',
          tabBarIcon: ({ color, size }) => <Ionicons name="git-branch-outline" size={size} color={typeof color === 'string' ? color : Theme.volt} />,
        }}
      />
      <Tabs.Screen
        name="profile"
        options={{
          title: 'Profile',
          tabBarIcon: ({ color, size }) => <Ionicons name="person-outline" size={size} color={typeof color === 'string' ? color : Theme.volt} />,
        }}
      />
    </Tabs>
  );
}
