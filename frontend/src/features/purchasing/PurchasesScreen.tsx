import { useRouter } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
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
import { Screen } from '@/components/Screen';
import { SectionCard } from '@/components/SectionCard';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { useDebounced } from '@/hooks/useDebounced';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing, type StatusTone } from '@/theme/tokens';
import type { PurchaseStatus } from '@/types/api';
import { formatDate, formatKz } from '@/utils/format';

import { useCreatePurchaseOrder, usePurchaseOrders, useSuppliers } from './queries';

export const PURCHASE_TONE: Record<PurchaseStatus, StatusTone> = {
  RASCUNHO: 'info',
  PENDENTE: 'warning',
  APROVADO: 'progress',
  PARCIAL: 'progress',
  RECEBIDO: 'success',
  REJEITADO: 'danger',
  CANCELADO: 'delivered',
};

type Filter = 'open' | 'PENDENTE' | 'receive' | 'all';

const FILTER_STATUS: Record<Filter, string | undefined> = {
  open: 'RASCUNHO,PENDENTE,APROVADO,PARCIAL',
  PENDENTE: 'PENDENTE',
  receive: 'APROVADO,PARCIAL',
  all: undefined,
};

/**
 * Escolher o fornecedor e criar o pedido de compra (rascunho). Com `partRequests`,
 * as peças em falta entram como linhas e os pedidos ficam ligados.
 */
export function NewPurchaseDialog({ visible, partRequests, onDismiss }: { visible: boolean; partRequests?: string[]; onDismiss: () => void }) {
  const router = useRouter();
  const [search, setSearch] = useState('');
  const term = useDebounced(search.trim());
  const suppliers = useSuppliers({ search: term || undefined, is_active: 'true' });
  const create = useCreatePurchaseOrder();
  const { notify } = useFeedback();
  const [supplierId, setSupplierId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const submit = async () => {
    if (!supplierId) return;
    setError(null);
    try {
      const order = await create.mutateAsync({ supplier: supplierId, part_requests: partRequests ?? [], items: [] });
      notify(`Pedido de compra ${order.number} criado (rascunho).`);
      onDismiss();
      router.push(`/purchases/${order.id}`);
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <Portal>
      <Dialog visible={visible} onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>Novo pedido de compra</Dialog.Title>
        <Dialog.Content style={styles.content}>
          {partRequests?.length ? (
            <Text style={styles.muted}>As peças em falta de {partRequests.length} pedido(s) entram como linhas.</Text>
          ) : (
            <Text style={styles.muted}>Depois de criado, acrescente as peças no rascunho.</Text>
          )}
          <Searchbar placeholder="Procurar fornecedor" value={search} onChangeText={setSearch} />
          <View style={styles.chips}>
            {(suppliers.data?.results ?? []).slice(0, 12).map((s) => (
              <Chip key={s.id} icon="truck" selected={supplierId === s.id} showSelectedOverlay onPress={() => setSupplierId(s.id)}>
                {s.name}
              </Chip>
            ))}
            {suppliers.data && suppliers.data.results.length === 0 ? <Text style={styles.muted}>Sem fornecedores activos. Registe-os em Fornecedores.</Text> : null}
          </View>
          {error ? <Text style={styles.error}>{error}</Text> : null}
        </Dialog.Content>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button mode="contained" disabled={!supplierId || create.isPending} loading={create.isPending} onPress={() => void submit()}>
            Criar rascunho
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

export function PurchasesScreen() {
  const router = useRouter();
  const canManage = usePermission('purchases.manage');
  const canApprove = usePermission('purchases.approve');
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<Filter>(canApprove && !canManage ? 'PENDENTE' : 'open');
  const [creating, setCreating] = useState(false);
  const term = useDebounced(search.trim());
  const orders = usePurchaseOrders({ search: term || undefined, status: FILTER_STATUS[filter] });

  return (
    <Screen>
      <PageHeader
        title="Compras"
        subtitle="Armazém pede, gerente aprova, armazém recebe a mercadoria."
        actions={
          canManage ? (
            <Button mode="contained" icon="plus" onPress={() => setCreating(true)}>
              Novo pedido de compra
            </Button>
          ) : null
        }
      />
      <FilterBar>
        <Searchbar placeholder="Número ou fornecedor" value={search} onChangeText={setSearch} />
        <SegmentedButtons
          value={filter}
          onValueChange={(v) => setFilter(v as Filter)}
          buttons={[
            { value: 'open', label: 'Em curso' },
            { value: 'PENDENTE', label: 'A aprovar' },
            { value: 'receive', label: 'A receber' },
            { value: 'all', label: 'Todos' },
          ]}
        />
      </FilterBar>
      <QueryState query={orders} loadingMessage="A carregar compras…">
        {(page) =>
          page.results.length === 0 ? (
            <EmptyState icon="cart-outline" title="Sem pedidos de compra" description="Crie um pedido aqui ou a partir dos pedidos de peças sem stock." />
          ) : (
            <SectionCard title="Pedidos de compra" icon="cart-outline" tag={page.count} flush>
              <DataTable
                rows={page.results}
                rowKey={(o) => o.id}
                onRowPress={(o) => router.push(`/purchases/${o.id}`)}
                columns={[
                  { key: 'number', title: 'Número', minWidth: 160, render: (o) => <Cell strong sub={formatDate(o.created_at)}>{o.number}</Cell> },
                  { key: 'supplier', title: 'Fornecedor', flex: 2, minWidth: 180, render: (o) => <Cell>{o.supplier.name}</Cell> },
                  { key: 'expected', title: 'Entrega prevista', minWidth: 130, render: (o) => <Cell>{o.expected_date ? formatDate(o.expected_date) : '—'}</Cell> },
                  { key: 'total', title: 'Total estimado', align: 'right', minWidth: 130, render: (o) => <Cell>{formatKz(o.total)}</Cell> },
                  { key: 'status', title: 'Estado', minWidth: 150, render: (o) => <StatusChip label={o.status_label} tone={PURCHASE_TONE[o.status]} /> },
                ]}
              />
            </SectionCard>
          )
        }
      </QueryState>
      <NewPurchaseDialog visible={creating} onDismiss={() => setCreating(false)} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  dialog: { maxWidth: 560, width: '94%', alignSelf: 'center' },
  content: { gap: spacing.md },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.xs },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
});
