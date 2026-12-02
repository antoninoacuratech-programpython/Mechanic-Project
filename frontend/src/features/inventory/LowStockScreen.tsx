import { useRouter } from 'expo-router';

import { Cell, DataTable } from '@/components/DataTable';
import { EmptyState } from '@/components/EmptyState';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { SectionCard } from '@/components/SectionCard';
import { StatusChip } from '@/components/StatusChip';
import { formatQty } from '@/utils/format';

import { useLowStock } from './queries';

/** Peças activas no estoque mínimo ou abaixo dele (`parts/?low_stock=true`). */
export function LowStockList() {
  const router = useRouter();
  const parts = useLowStock();
  return (
    <QueryState query={parts} loadingMessage="A verificar estoque…">
      {(page) =>
        page.results.length === 0 ? (
          <EmptyState icon="check-circle-outline" title="Sem alertas" description="Nenhuma peça está abaixo do estoque mínimo." />
        ) : (
          <SectionCard title="Abaixo do mínimo" icon="triangle-exclamation" tag={page.count} flush>
            <DataTable
              rows={page.results}
              rowKey={(p) => p.id}
              onRowPress={(p) => router.push(`/inventory/parts/${p.id}`)}
              total={page.count}
              columns={[
                { key: 'sku', title: 'Código', minWidth: 120, render: (p) => <Cell id>{p.sku}</Cell> },
                { key: 'part', title: 'Peça', flex: 2, minWidth: 220, render: (p) => <Cell strong sub={p.brand || undefined}>{p.name}</Cell> },
                {
                  key: 'qty',
                  title: 'Estoque',
                  align: 'right',
                  minWidth: 110,
                  render: (p) => (
                    <StatusChip label={formatQty(p.quantity, p.unit)} tone={Number(p.quantity) <= 0 ? 'danger' : 'warning'} />
                  ),
                },
                { key: 'min', title: 'Mínimo', align: 'right', minWidth: 100, render: (p) => <Cell>{formatQty(p.min_stock, p.unit)}</Cell> },
                { key: 'location', title: 'Localização', minWidth: 140, render: (p) => <Cell>{p.location || '—'}</Cell> },
              ]}
            />
          </SectionCard>
        )
      }
    </QueryState>
  );
}

export function LowStockScreen() {
  return (
    <Screen>
      <PageHeader title="Estoque baixo" subtitle="Peças no estoque mínimo ou abaixo dele — a repor." />
      <LowStockList />
    </Screen>
  );
}
