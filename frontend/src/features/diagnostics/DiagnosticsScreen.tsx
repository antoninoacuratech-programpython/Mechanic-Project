import { useRouter } from 'expo-router';
import { useState } from 'react';

import { Searchbar } from '@/components/Searchbar';
import { SegmentedButtons } from '@/components/SegmentedButtons';
import { Button } from '@/components/Button';

import { Cell, DataTable } from '@/components/DataTable';
import { EmptyState } from '@/components/EmptyState';
import { FilterBar } from '@/components/FilterBar';
import { PageHeader } from '@/components/PageHeader';
import { Plate } from '@/components/Plate';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { SectionCard } from '@/components/SectionCard';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { useDebounced } from '@/hooks/useDebounced';
import { formatDate } from '@/utils/format';

import { NewDiagnosticDialog } from './NewDiagnosticDialog';
import { useDiagnostics } from './queries';

type Filter = 'EM_CURSO' | 'CONCLUIDO' | 'all';

export function DiagnosticsScreen() {
  const router = useRouter();
  const canManage = usePermission('diagnostics.manage');
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<Filter>('EM_CURSO');
  const [creating, setCreating] = useState(false);
  const term = useDebounced(search.trim());
  const diagnostics = useDiagnostics({
    search: term || undefined,
    status: filter === 'all' ? undefined : filter,
  });

  return (
    <Screen>
      <PageHeader
        title="Diagnósticos"
        subtitle="Recepção técnica, inspecção, problemas encontrados e recomendações."
        actions={
          canManage ? (
            <Button mode="contained" icon="clipboard-pulse-outline" onPress={() => setCreating(true)}>
              Novo diagnóstico
            </Button>
          ) : null
        }
      />
      <FilterBar>
        <Searchbar placeholder="Matrícula ou nome do cliente" value={search} onChangeText={setSearch} />
        <SegmentedButtons
          value={filter}
          onValueChange={(v) => setFilter(v as Filter)}
          buttons={[
            { value: 'EM_CURSO', label: 'Em curso' },
            { value: 'CONCLUIDO', label: 'Concluídos' },
            { value: 'all', label: 'Todos' },
          ]}
        />
      </FilterBar>
      <QueryState query={diagnostics} loadingMessage="A carregar diagnósticos…">
        {(page) =>
          page.results.length === 0 ? (
            <EmptyState
              icon="clipboard-search-outline"
              title={term ? 'Nenhum resultado' : 'Sem diagnósticos'}
              description={
                term
                  ? 'Tente outra matrícula ou cliente.'
                  : 'Abra um diagnóstico quando o veículo chegar à oficina (ou a partir da Agenda).'
              }
            />
          ) : (
            <SectionCard title="Diagnósticos" icon="stethoscope" tag={page.count} flush>
              <DataTable
                rows={page.results}
                rowKey={(d) => d.id}
                onRowPress={(d) => router.push(`/diagnostics/${d.id}`)}
                total={page.count}
                columns={[
                  { key: 'plate', title: 'Matrícula', minWidth: 130, render: (d) => <Plate plate={d.vehicle.plate} /> },
                  {
                    key: 'vehicle',
                    title: 'Veículo',
                    flex: 1.4,
                    minWidth: 190,
                    render: (d) => <Cell strong sub={`${d.mileage_in.toLocaleString('pt-PT')} km`}>{`${d.vehicle.make} ${d.vehicle.model}`}</Cell>,
                  },
                  { key: 'customer', title: 'Cliente', flex: 1.4, minWidth: 180, render: (d) => <Cell>{d.customer.name}</Cell> },
                  { key: 'complaint', title: 'Reclamação', flex: 1.8, minWidth: 200, render: (d) => <Cell>{d.customer_complaint || '—'}</Cell> },
                  { key: 'date', title: 'Data', minWidth: 140, render: (d) => <Cell sub={d.performed_by?.full_name}>{formatDate(d.created_at)}</Cell> },
                  {
                    key: 'status',
                    title: 'Estado',
                    minWidth: 120,
                    render: (d) => <StatusChip label={d.status_label} tone={d.status === 'CONCLUIDO' ? 'success' : 'warning'} />,
                  },
                ]}
              />
            </SectionCard>
          )
        }
      </QueryState>
      <NewDiagnosticDialog visible={creating} onDismiss={() => setCreating(false)} />
    </Screen>
  );
}
