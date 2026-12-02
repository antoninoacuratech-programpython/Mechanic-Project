import { StyleSheet, View } from 'react-native';

import { QueryState } from '@/components/QueryState';
import { StatCard } from '@/components/StatCard';
import { spacing } from '@/theme/tokens';
import type { PanelKind } from '@/types/api';

import { usePanel } from './queries';

/** Grelha de indicadores de um painel. */
export function PanelView({ panel }: { panel: PanelKind }) {
  const query = usePanel(panel);
  return (
    <QueryState query={query} loadingMessage="A carregar indicadores…">
      {(data) => (
        <View style={styles.grid}>
          {data.stats.map((stat) => (
            <StatCard key={stat.key} stat={stat} />
          ))}
        </View>
      )}
    </QueryState>
  );
}

const styles = StyleSheet.create({
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md },
});
