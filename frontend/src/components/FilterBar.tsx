import { Children, type ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';

import { spacing } from '@/theme/tokens';

/** Barra de uma listagem: a pesquisa (primeiro filho) ocupa o espaço que os filtros deixam. */
export function FilterBar({ children }: { children: ReactNode }) {
  const [search, ...filters] = Children.toArray(children);
  return (
    <View style={styles.bar}>
      <View style={styles.search}>{search}</View>
      {filters}
    </View>
  );
}

const styles = StyleSheet.create({
  bar: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.md },
  search: { flexGrow: 1, flexShrink: 1, flexBasis: 280 },
});
