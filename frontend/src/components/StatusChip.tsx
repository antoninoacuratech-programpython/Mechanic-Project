import { StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { fontFamily } from '@/theme/fonts';
import { radius, statusColors, type StatusTone } from '@/theme/tokens';

interface StatusChipProps {
  label: string;
  tone: StatusTone;
}

/**
 * Badge de estado (GUIA-DE-ESTILO.md §4.7): pill 24 px, 11 px 500, ponto de
 * 6 px da cor do texto. Estado sempre com texto, nunca só cor (§8).
 */
export function StatusChip({ label, tone }: StatusChipProps) {
  const palette = statusColors[tone];
  return (
    <View
      style={[styles.badge, { backgroundColor: palette.background }]}
      accessibilityLabel={label}
    >
      <View style={[styles.dot, { backgroundColor: palette.text }]} />
      <Text style={[styles.text, { color: palette.text }]} numberOfLines={1}>
        {label}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  badge: {
    alignSelf: 'flex-start',
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    height: 24,
    borderRadius: radius.pill,
    paddingHorizontal: 10,
  },
  dot: { width: 6, height: 6, borderRadius: 3 },
  text: { fontSize: 11, lineHeight: 16, fontFamily: fontFamily(500), fontWeight: '500' },
});
