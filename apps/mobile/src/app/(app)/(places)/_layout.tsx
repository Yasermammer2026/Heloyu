import { Slot, usePathname, useRouter } from 'expo-router';
import { StyleSheet, View } from 'react-native';

import { FloatingNavBar, type NavPlace } from '@/ui';

const PATHS: Record<NavPlace, '/home' | '/talk' | '/explore'> = {
  people: '/home',
  talk: '/talk',
  explore: '/explore',
};

/** The three places of the app under the floating bar (brief 5.3; replaces "no tab bar", ADR 0013).
 * Questions, introductions and rooms live outside this group, so the bar is hidden there. */
export default function PlacesLayout() {
  const pathname = usePathname();
  const router = useRouter();
  const current: NavPlace = pathname.startsWith('/talk')
    ? 'talk'
    : pathname.startsWith('/explore')
      ? 'explore'
      : 'people';
  return (
    <View style={styles.fill}>
      <Slot />
      <FloatingNavBar
        current={current}
        onNavigate={(place) => {
          if (place !== current) router.replace(PATHS[place]);
        }}
      />
    </View>
  );
}

const styles = StyleSheet.create({ fill: { flex: 1 } });
