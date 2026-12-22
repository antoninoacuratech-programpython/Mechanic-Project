import { useState } from 'react';
import { StyleSheet, View } from 'react-native';

import { spacing } from '@/theme/tokens';
import type { PanelStat } from '@/types/api';

import { StatCard } from './StatCard';

const GAP = spacing.lg;

/** Colunas que cabem na largura, preferindo a contagem que deixa menos lugares vazios na última linha. */
export function statColumns(width: number, count: number): number {
  const most = Math.max(1, Math.min(count, 5, Math.floor((width + GAP) / ((width < 560 ? 140 : 200) + GAP))));
  let best = most;
  for (let n = most - 1; n >= Math.max(2, most - 2); n -= 1) {
    if ((n - (count % n)) % n < (best - (count % best)) % best) best = n;
  }
  return best;
}

/** Indicadores em grelha certa: cartões todos da mesma largura. */
export function StatGrid({ stats }: { stats: PanelStat[] }) {
  const [width, setWidth] = useState(0);
  const columns = statColumns(width, stats.length);
  return (
    <View style={styles.grid} onLayout={(event) => setWidth(event.nativeEvent.layout.width)}>
      {width > 0
        ? stats.map((stat) => (
            <StatCard key={stat.key} stat={stat} style={{ width: Math.floor((width - GAP * (columns - 1)) / columns) }} />
          ))
        : null}
    </View>
  );
}

const styles = StyleSheet.create({ grid: { flexDirection: 'row', flexWrap: 'wrap', gap: GAP } });
