import Ionicons from '@expo/vector-icons/Ionicons';
import type { Tabs } from 'expo-router';
import type { ComponentProps } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { Theme } from '@/constants/Theme';

type TabBarProps = Parameters<NonNullable<ComponentProps<typeof Tabs>['tabBar']>>[0];
type IconName = ComponentProps<typeof Ionicons>['name'];

export const TAB_ICONS: Record<string, IconName> = {
  home: 'home-outline',
  chat: 'sparkles-outline',
  colleges: 'business-outline',
  tools: 'compass-outline',
  journey: 'git-branch-outline',
  profile: 'person-outline',
};

/** Floating dark dock, the same as the website's bottom bar: the open tab is a yellow pill with its name. */
export function TabBar({ state, descriptors, emitter, navigateToTab, insets }: TabBarProps) {
  return (
    <View style={[styles.wrap, { paddingBottom: 12 + insets.bottom }]}>
      <View style={styles.dock} accessibilityRole="tablist">
        {state.routes.map((route, index) => {
          const on = state.index === index;
          const { options } = descriptors[route.key];
          const label = typeof options.title === 'string' ? options.title : route.name;
          const press = () => {
            const event = emitter.emit({ type: 'tabPress', target: route.key, canPreventDefault: true });
            if (!on && !event.defaultPrevented) navigateToTab(route.key);
          };
          return (
            <Pressable
              key={route.key}
              onPress={press}
              onLongPress={() => emitter.emit({ type: 'tabLongPress', target: route.key })}
              accessibilityRole="tab"
              accessibilityState={{ selected: on }}
              accessibilityLabel={label}
              style={[styles.tab, on && styles.tabOn]}
              hitSlop={4}
            >
              <Ionicons name={TAB_ICONS[route.name] ?? 'ellipse-outline'} size={20} color={on ? Theme.ink : Theme.mutedDark} />
              {on && <Text style={styles.label} numberOfLines={1}>{label}</Text>}
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { backgroundColor: Theme.paper, paddingHorizontal: 12, paddingTop: 6 },
  dock: {
    alignSelf: 'center',
    width: '100%',
    maxWidth: 460,
    height: 62,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    padding: 8,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: 'rgba(46,82,64,0.7)',
    backgroundColor: Theme.ink,
    shadowColor: '#14261C',
    shadowOpacity: 0.18,
    shadowRadius: 16,
    shadowOffset: { width: 0, height: 8 },
    elevation: 8,
  },
  tab: { height: 44, minWidth: 48, borderRadius: 999, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6, paddingHorizontal: 12 },
  tabOn: { backgroundColor: Theme.volt },
  label: { color: Theme.ink, fontSize: 13, fontWeight: '600' },
});
