import { Pressable, ScrollView, type StyleProp, StyleSheet, View, type ViewStyle } from 'react-native';
import { Text } from 'react-native-paper';

import { fontFamily } from '@/theme/fonts';
import { AppIcon } from '@/theme/icons';
import { colors, radius } from '@/theme/tokens';

interface SegmentedButtonsProps {
  value: string;
  onValueChange: (value: string) => void;
  buttons: { value: string; label: string; icon?: string; disabled?: boolean }[];
  density?: 'regular' | 'small';
  style?: StyleProp<ViewStyle>;
}

/**
 * Selector de uma opção: calha cinzenta com a opção activa em branco.
 * Ocupa só a largura do texto e, se não couber, desliza na horizontal.
 */
export function SegmentedButtons({ value, onValueChange, buttons, density = 'regular', style }: SegmentedButtonsProps) {
  return (
    <ScrollView horizontal showsHorizontalScrollIndicator={false} style={[styles.scroll, style]} contentContainerStyle={styles.content}>
      <View style={styles.track} accessibilityRole="radiogroup">
        {buttons.map((button) => {
          const active = button.value === value;
          return (
            <Pressable
              key={button.value}
              accessibilityRole="radio"
              accessibilityState={{ checked: active, disabled: button.disabled }}
              aria-checked={active}
              disabled={button.disabled}
              onPress={() => onValueChange(button.value)}
              style={(state) => [
                styles.segment,
                density === 'small' && styles.small,
                // `hovered` só existe na Web (react-native-web).
                (state as { hovered?: boolean }).hovered && styles.hover,
                active && styles.active,
                button.disabled && styles.disabled,
              ]}
            >
              {button.icon ? <AppIcon name={button.icon} size={13} color={active ? colors.navy900 : colors.label} /> : null}
              <Text style={[styles.label, active && styles.labelActive]} numberOfLines={1}>
                {button.label}
              </Text>
            </Pressable>
          );
        })}
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  scroll: { flexGrow: 0, flexShrink: 1, maxWidth: '100%', alignSelf: 'flex-start' },
  content: { flexGrow: 0 },
  track: { flexDirection: 'row', gap: 2, padding: 4, borderRadius: radius.sm + 2, backgroundColor: colors.gray200 },
  segment: { flexDirection: 'row', gap: 8, minHeight: 36, paddingHorizontal: 14, borderRadius: radius.sm, alignItems: 'center', justifyContent: 'center' },
  small: { minHeight: 30, paddingHorizontal: 12 },
  hover: { backgroundColor: colors.border },
  active: { backgroundColor: colors.white, boxShadow: '0 1px 3px rgba(29,41,53,0.16)' },
  disabled: { opacity: 0.5 },
  label: { fontSize: 13, lineHeight: 18, color: colors.label, fontFamily: fontFamily(500), fontWeight: '500' },
  labelActive: { color: colors.navy900, fontFamily: fontFamily(600), fontWeight: '600' },
});
