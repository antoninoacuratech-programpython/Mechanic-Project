import { StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { Button } from '@/components/Button';

import { colors, spacing } from '@/theme/tokens';

interface ErrorStateProps {
  message: string;
  onRetry?: () => void;
}

/** Estado de erro obrigatório em ecrãs com dados, com nova tentativa. */
export function ErrorState({ message, onRetry }: ErrorStateProps) {
  return (
    <View style={styles.container} accessibilityRole="alert">
      <Text variant="bodyMedium" style={styles.message}>
        {message}
      </Text>
      {onRetry ? (
        <Button mode="contained" icon="refresh" onPress={onRetry}>
          Tentar novamente
        </Button>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { alignItems: 'center', gap: spacing.md, padding: spacing.lg },
  message: { color: colors.error, textAlign: 'center' },
});
