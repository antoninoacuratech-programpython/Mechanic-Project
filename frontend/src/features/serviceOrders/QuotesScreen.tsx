import { useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { Portal, Text } from 'react-native-paper';

import { Searchbar } from '@/components/Searchbar';
import { SegmentedButtons } from '@/components/SegmentedButtons';
import { Chip, Dialog } from '@/components/paper';
import { Button } from '@/components/Button';

import { Cell, DataTable } from '@/components/DataTable';
import { EmptyState } from '@/components/EmptyState';
import { FilterBar } from '@/components/FilterBar';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Plate } from '@/components/Plate';
import { Screen } from '@/components/Screen';
import { SectionCard } from '@/components/SectionCard';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { CustomerPicker } from '@/features/customers/CustomerPicker';
import { useVehicles } from '@/features/vehicles/queries';
import { useDebounced } from '@/hooks/useDebounced';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import type { CustomerRef } from '@/types/api';
import { formatDate, formatKz } from '@/utils/format';

import { useCreateQuote, useQuotes } from './queries';
import { QUOTE_TONE } from './QuoteEditorScreen';

type Filter = 'open' | 'APROVADO' | 'all' | 'discount';

function NewQuoteDialog({ visible, onDismiss }: { visible: boolean; onDismiss: () => void }) {
  const router = useRouter();
  const create = useCreateQuote();
  const [customer, setCustomer] = useState<CustomerRef | null>(null);
  const [vehicleId, setVehicleId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const vehicles = useVehicles({ customer: customer?.id, is_active: true }, Boolean(customer));

  useEffect(() => {
    if (!visible) return;
    setCustomer(null);
    setVehicleId(null);
    setError(null);
  }, [visible]);

  const submit = async () => {
    if (!customer || !vehicleId) return;
    setError(null);
    try {
      const quote = await create.mutateAsync({ customer: customer.id, vehicle: vehicleId, items: [] });
      onDismiss();
      router.push(`/quotes/${quote.id}`);
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <Portal>
      <Dialog visible={visible} onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>Novo orçamento</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.dialogContent}>
            <CustomerPicker label="Cliente" value={customer} onChange={(c) => { setCustomer(c); setVehicleId(null); }} />
            {customer ? (
              <View style={styles.chips}>
                {(vehicles.data?.results ?? []).map((v) => (
                  <Chip key={v.id} icon="car" selected={vehicleId === v.id} showSelectedOverlay onPress={() => setVehicleId(v.id)}>
                    {v.plate} · {v.make} {v.model}
                  </Chip>
                ))}
              </View>
            ) : null}
            <Text style={styles.muted}>As linhas acrescentam-se no ecrã seguinte. Para um veículo com diagnóstico, gere o orçamento a partir do diagnóstico.</Text>
            {error ? <Text style={styles.error}>{error}</Text> : null}
          </ScrollView>
        </Dialog.ScrollArea>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button mode="contained" disabled={!customer || !vehicleId || create.isPending} loading={create.isPending} onPress={() => void submit()}>
            Criar
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

export function QuotesScreen() {
  const router = useRouter();
  const canManage = usePermission('quotes.manage');
  const canCatalog = usePermission('catalog.manage');
  const canApproveDiscounts = usePermission('quotes.approve_discount');
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<Filter>('open');
  const [creating, setCreating] = useState(false);
  const term = useDebounced(search.trim());
  const quotes = useQuotes({
    search: term || undefined,
    status: filter === 'open' ? 'RASCUNHO,ENVIADO' : filter === 'all' || filter === 'discount' ? undefined : filter,
    discount_approval: filter === 'discount' ? 'PENDENTE' : undefined,
  });

  return (
    <Screen>
      <PageHeader
        title="Orçamentos"
        subtitle="Propostas ao cliente: linhas, totais e aprovação."
        actions={
          <View style={styles.headerActions}>
            {canCatalog ? (
              <Button icon="book-open-variant" onPress={() => router.push('/services')}>
                Catálogo
              </Button>
            ) : null}
            {canManage ? (
              <Button mode="contained" icon="file-document-edit-outline" onPress={() => setCreating(true)}>
                Novo orçamento
              </Button>
            ) : null}
          </View>
        }
      />
      <FilterBar>
        <Searchbar placeholder="Número, matrícula ou cliente" value={search} onChangeText={setSearch} />
        <SegmentedButtons
          value={filter}
          onValueChange={(v) => setFilter(v as Filter)}
          buttons={[
            { value: 'open', label: 'Por decidir' },
            ...(canApproveDiscounts ? [{ value: 'discount', label: 'Descontos a aprovar' }] : []),
            { value: 'APROVADO', label: 'Aprovados' },
            { value: 'all', label: 'Todos' },
          ]}
        />
      </FilterBar>
      <QueryState query={quotes} loadingMessage="A carregar orçamentos…">
        {(page) =>
          page.results.length === 0 ? (
            <EmptyState icon="file-document-outline" title="Sem orçamentos" description="Crie um orçamento a partir de um diagnóstico, de uma OS ou aqui." />
          ) : (
            <SectionCard title="Orçamentos" icon="file-invoice-dollar" tag={page.count} flush>
              <DataTable
                rows={page.results}
                rowKey={(q) => q.id}
                onRowPress={(q) => router.push(`/quotes/${q.id}`)}
                total={page.count}
                columns={[
                  {
                    key: 'number',
                    title: 'Nº orçamento',
                    minWidth: 170,
                    render: (q) => (
                      <Cell id sub={q.revision > 1 ? `Revisão ${q.revision}` : formatDate(q.created_at)}>
                        {q.number}
                      </Cell>
                    ),
                  },
                  { key: 'customer', title: 'Cliente', flex: 1.4, minWidth: 180, render: (q) => <Cell strong sub={q.service_order_number ? `OS ${q.service_order_number}` : undefined}>{q.customer.name}</Cell> },
                  { key: 'vehicle', title: 'Veículo', minWidth: 120, render: (q) => <Plate plate={q.vehicle.plate} /> },
                  { key: 'status', title: 'Estado', minWidth: 130, render: (q) => <StatusChip label={q.status_label} tone={QUOTE_TONE[q.status]} /> },
                  { key: 'valid', title: 'Válido até', minWidth: 110, render: (q) => <Cell>{formatDate(q.valid_until)}</Cell> },
                  { key: 'total', title: 'Valor', align: 'right', minWidth: 130, render: (q) => <Cell strong>{formatKz(q.total)}</Cell> },
                ]}
              />
            </SectionCard>
          )
        }
      </QueryState>
      <NewQuoteDialog visible={creating} onDismiss={() => setCreating(false)} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  headerActions: { flexDirection: 'row', gap: spacing.sm, flexWrap: 'wrap' },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
  dialog: { maxWidth: 560, width: '94%', alignSelf: 'center', maxHeight: '92%' },
  scrollArea: { paddingHorizontal: 0 },
  dialogContent: { gap: spacing.md, padding: spacing.lg },
});
