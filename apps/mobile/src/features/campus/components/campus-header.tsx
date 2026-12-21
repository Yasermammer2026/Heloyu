import { color, space, tone as tones } from '@heloyu/design-tokens';
import { StyleSheet, View } from 'react-native';

import { IconButton, Text, useKeyboardVisible } from '@/ui';
import { ChevronLeft, GraduationCap } from '@/ui/icons';
import { bubbleCorners } from '@/ui/theme';

export type CampusHeaderProps = {
  title: string;
  badge?: string;
  onBack?: () => void;
  backLabel: string;
};

/** V3 p. 8: the sun band with the cap in an ink bubble, a badge, and a display title. While the keyboard
 * is open the band compacts (no bubble, a smaller title) so the field and what it recognises stay in view. */
export function CampusHeader({ title, badge, onBack, backLabel }: CampusHeaderProps) {
  const compact = useKeyboardVisible();
  return (
    <View style={styles.root}>
      <View style={styles.top}>
        {onBack ? (
          <IconButton
            icon={ChevronLeft}
            mirrored
            accessibilityLabel={backLabel}
            onPress={onBack}
            testID="campus-back"
          />
        ) : (
          <View style={styles.spacer} />
        )}
        {badge ? (
          <View style={styles.badge} testID="campus-badge">
            <Text variant="note" weight={700} color={color.textInverse}>
              {badge}
            </Text>
          </View>
        ) : null}
        <View style={styles.spacer} />
      </View>
      {compact ? null : (
        <View
          style={[styles.bubble, bubbleCorners('bottomStart', 48)]}
          importantForAccessibility="no-hide-descendants"
          testID="campus-bubble">
          <GraduationCap size={44} color={tones.sun.background} strokeWidth={2.2} />
        </View>
      )}
      <Text variant={compact ? 'title' : 'display'} align="center" color={tones.sun.foreground}>
        {title}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { alignItems: 'center', gap: space.lg },
  top: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', alignSelf: 'stretch' },
  spacer: { width: 48 },
  badge: {
    backgroundColor: color.text,
    borderRadius: 999,
    paddingHorizontal: space.md,
    paddingVertical: space.xs,
  },
  bubble: {
    width: 104,
    height: 104,
    backgroundColor: color.text,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
