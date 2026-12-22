import { StyleSheet, View } from 'react-native';

import { ChartCard } from '@/components/ChartCard';
import { QueryState } from '@/components/QueryState';
import { StatCard } from '@/components/StatCard';
import { spacing } from '@/theme/tokens';
import type { PanelKind } from '@/types/api';

import { ReceptionLists } from './ReceptionLists';
import { usePanel } from './queries';

/** Indicadores e gráficos de um painel. */
export function PanelView({ panel }: { panel: PanelKind }) {
  const query = usePanel(panel);
  return (
    <QueryState query={query} loadingMessage="A carregar indicadores…">
      {(data) => (
        <View style={styles.panel}>
          <View style={styles.grid}>
            {data.stats.map((stat) => (
              <StatCard key={stat.key} stat={stat} />
            ))}
          </View>
          {panel === 'reception' ? <ReceptionLists /> : null}
          <View style={styles.charts}>
            {data.charts.map((chart) => (
              <ChartCard key={chart.key} chart={chart} />
            ))}
          </View>
        </View>
      )}
    </QueryState>
  );
}

const styles = StyleSheet.create({
  panel: { gap: spacing.xl },
  charts: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.xl },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md },
});
