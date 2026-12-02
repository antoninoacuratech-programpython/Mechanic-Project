import { StyleSheet, View } from 'react-native';

import { colors } from '@/theme/tokens';

import { LoadingState } from './LoadingState';

/** Ecrã de espera enquanto a sessão é restaurada. */
export function FullScreenLoading() {
  return (
    <View style={styles.center}>
      <LoadingState message="A preparar o SysMach…" />
    </View>
  );
}

const styles = StyleSheet.create({
  center: { flex: 1, justifyContent: 'center', backgroundColor: colors.background },
});
