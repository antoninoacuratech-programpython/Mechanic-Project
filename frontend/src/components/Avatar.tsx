import { StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { fontFamily } from '@/theme/fonts';
import { colors } from '@/theme/tokens';

/** Iniciais do primeiro e do último nome: "Maria Fernanda Lopes" → "ML". */
export function initialsOf(name: string): string {
  const words = name.split(' ').filter(Boolean);
  const last = words.length > 1 ? words[words.length - 1] : '';
  return `${words[0]?.[0] ?? ''}${last[0] ?? ''}`.toUpperCase();
}

/** Círculo com as iniciais de uma pessoa (decorativo: o nome está sempre ao lado). */
export function Avatar({ name, onDark, muted }: { name: string; onDark?: boolean; muted?: boolean }) {
  return (
    <View aria-hidden style={[styles.circle, onDark && styles.dark, muted && styles.muted]}>
      <Text style={[styles.text, onDark && styles.textDark, muted && styles.textMuted]}>{initialsOf(name)}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  circle: { width: 36, height: 36, borderRadius: 18, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.orange50 },
  dark: { backgroundColor: colors.navy700 },
  muted: { backgroundColor: colors.gray100 },
  text: { fontSize: 13, color: colors.orange700, fontFamily: fontFamily(600), fontWeight: '600' },
  textDark: { color: colors.white },
  textMuted: { color: colors.textMuted },
});
