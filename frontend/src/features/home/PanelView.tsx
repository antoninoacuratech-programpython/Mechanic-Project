import { StyleSheet, View } from 'react-native';

import { ChartCard } from '@/components/ChartCard';
import { QueryState } from '@/components/QueryState';
import { StatGrid } from '@/components/StatGrid';
import { layout } from '@/theme/tokens';
import type { PanelKind } from '@/types/api';

import { ReceptionLists } from './ReceptionLists';
import { WorkshopBoard } from './WorkshopBoard';
import { usePanel } from './queries';

/** Indicadores e gráficos de um painel. */
export function PanelView({ panel }: { panel: PanelKind }) {
  const query = usePanel(panel);
  return (
    <QueryState query={query} loadingMessage="A carregar indicadores…">
      {(data) => (
        <View style={styles.panel}>
          <StatGrid stats={data.stats} />
          {panel === 'reception' ? <ReceptionLists /> : null}
          <View style={styles.charts}>
            {data.charts.map((chart) => (
              <ChartCard key={chart.key} chart={chart} />
            ))}
          </View>
          {panel === 'mechanic' ? <WorkshopBoard /> : null}
        </View>
      )}
    </QueryState>
  );
}

const styles = StyleSheet.create({
  panel: { gap: layout.cardGap },
  charts: { flexDirection: 'row', flexWrap: 'wrap', gap: layout.cardGap },
});
