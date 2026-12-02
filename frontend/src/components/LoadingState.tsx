import { StyleSheet, View } from 'react-native';
import { ActivityIndicator, Text } from 'react-native-paper';

import { spacing } from '@/theme/tokens';

interface LoadingStateProps {
  message?: string;
}

/** Estado de carregamento obrigatório em ecrãs com dados (especificação §10). */
export function LoadingState({ message = 'A carregar…' }: LoadingStateProps) {
  return (
    <View style={styles.container} accessibilityRole="progressbar" accessibilityLabel={message}>
      <ActivityIndicator />
      <Text variant="bodyMedium">{message}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { alignItems: 'center', gap: spacing.sm, padding: spacing.lg },
});
