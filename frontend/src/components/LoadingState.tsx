import { StyleSheet, View } from 'react-native';
import { ActivityIndicator, Text } from 'react-native-paper';

import { colors, spacing } from '@/theme/tokens';

interface LoadingStateProps {
  message?: string;
}

/** Estado de carregamento obrigatório em ecrãs com dados. */
export function LoadingState({ message = 'A carregar…' }: LoadingStateProps) {
  return (
    <View style={styles.container} accessibilityRole="progressbar" accessibilityLabel={message}>
      <ActivityIndicator />
      <Text variant="bodyMedium" style={styles.text}>{message}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { alignItems: 'center', gap: spacing.md, padding: spacing.xxl },
  text: { color: colors.textMuted },
});
