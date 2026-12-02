import { useRouter } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Dialog, Portal, Searchbar, SegmentedButtons, Text, TextInput } from 'react-native-paper';

import { Button } from '@/components/Button';
import { Cell, DataTable } from '@/components/DataTable';
import { EmptyState } from '@/components/EmptyState';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { SectionCard } from '@/components/SectionCard';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { useDebounced } from '@/hooks/useDebounced';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import type { Tool } from '@/types/api';
import { formatDate, formatDateTime, formatKz, formatQty } from '@/utils/format';

import { PartFormDialog, ToolDialog } from './dialogs';
import { useCounts, useLowStock, useMovements, useOpenCount, useParts, useTools } from './queries';
import { MOVEMENT_TONE, TOOL_TONE, useSingleWorkshop, WorkshopChips } from './shared';

type Tab = 'parts' | 'low' | 'movements' | 'counts' | 'tools';

function PartsTab() {
  const router = useRouter();
  const [search, setSearch] = useState('');
  const [showInactive, setShowInactive] = useState(false);
  const term = useDebounced(search.trim());
  const parts = useParts({ search: term || undefined, is_active: showInactive ? undefined : true });
  return (
    <>
      <View style={styles.filters}>
        <Searchbar placeholder="Nome, código, referência ou marca" value={search} onChangeText={setSearch} style={styles.search} />
        <SegmentedButtons
          value={showInactive ? 'all' : 'active'}
          onValueChange={(v) => setShowInactive(v === 'all')}
          buttons={[
            { value: 'active', label: 'Activas' },
            { value: 'all', label: 'Todas' },
          ]}
          style={styles.segment}
        />
      </View>
      <QueryState query={parts} loadingMessage="A carregar peças…">
        {(page) =>
          page.results.length === 0 ? (
            <EmptyState icon="package-variant" title={term ? 'Nenhum resultado' : 'Sem peças'} description={term ? 'Tente outro termo.' : 'Registe as peças que a oficina usa e dê entrada do stock.'} />
          ) : (
            <SectionCard title="Peças" icon="boxes-stacked" tag={page.count} flush>
              <DataTable
                rows={page.results}
                rowKey={(p) => p.id}
                onRowPress={(p) => router.push(`/inventory/parts/${p.id}`)}
                total={page.count}
                columns={[
                  { key: 'sku', title: 'Código', minWidth: 120, render: (p) => <Cell id sub={p.manufacturer_ref || undefined}>{p.sku}</Cell> },
                  { key: 'name', title: 'Peça', flex: 2, minWidth: 220, render: (p) => <Cell strong sub={[p.brand, p.category?.name].filter(Boolean).join(' · ') || undefined}>{p.name}</Cell> },
                  {
                    key: 'qty',
                    title: 'Stock',
                    align: 'right',
                    minWidth: 110,
                    render: (p) => {
                      const low = Number(p.total_quantity ?? 0) <= Number(p.min_stock) && Number(p.min_stock) > 0;
                      return low ? (
                        <StatusChip label={formatQty(p.total_quantity, p.unit)} tone="warning" />
                      ) : (
                        <Cell strong>{formatQty(p.total_quantity, p.unit)}</Cell>
                      );
                    },
                  },
                  { key: 'cost', title: 'Custo médio', align: 'right', minWidth: 130, render: (p) => <Cell>{formatKz(p.average_cost)}</Cell> },
                  { key: 'price', title: 'Preço de venda', align: 'right', minWidth: 140, render: (p) => <Cell strong>{formatKz(p.sale_price)}</Cell> },
                  {
                    key: 'status',
                    title: 'Estado',
                    minWidth: 110,
                    render: (p) => <StatusChip label={p.is_active ? 'Activa' : 'Inactiva'} tone={p.is_active ? 'success' : 'danger'} />,
                  },
                ]}
              />
            </SectionCard>
          )
        }
      </QueryState>
    </>
  );
}

function LowStockTab() {
  const router = useRouter();
  const levels = useLowStock();
  return (
    <QueryState query={levels} loadingMessage="A verificar stock…">
      {(page) =>
        page.results.length === 0 ? (
          <EmptyState icon="check-circle-outline" title="Sem alertas" description="Nenhuma peça está abaixo do stock mínimo." />
        ) : (
          <SectionCard title="Abaixo do mínimo" icon="triangle-exclamation" tag={page.count} flush>
            <DataTable
              rows={page.results}
              rowKey={(l) => l.id}
              onRowPress={(l) => router.push(`/inventory/parts/${l.part.id}`)}
              total={page.count}
              columns={[
                { key: 'part', title: 'Peça', flex: 2, minWidth: 220, render: (l) => <Cell strong sub={l.part.sku}>{l.part.name}</Cell> },
                { key: 'workshop', title: 'Oficina', minWidth: 150, render: (l) => <Cell sub={l.location || undefined}>{l.workshop.name}</Cell> },
                {
                  key: 'qty',
                  title: 'Stock',
                  align: 'right',
                  minWidth: 110,
                  render: (l) => <StatusChip label={formatQty(l.quantity, l.part.unit)} tone={Number(l.quantity) <= 0 ? 'danger' : 'warning'} />,
                },
                { key: 'min', title: 'Mínimo', align: 'right', minWidth: 100, render: (l) => <Cell>{formatQty(l.effective_min, l.part.unit)}</Cell> },
              ]}
            />
          </SectionCard>
        )
      }
    </QueryState>
  );
}

function MovementsTab() {
  const router = useRouter();
  const movements = useMovements({});
  return (
    <QueryState query={movements} loadingMessage="A carregar movimentos…">
      {(page) =>
        page.results.length === 0 ? (
          <EmptyState icon="swap-horizontal" title="Sem movimentos" description="As entradas, saídas e ajustes aparecem aqui." />
        ) : (
          <SectionCard title="Movimentos recentes" icon="right-left" tag={page.count} flush>
            <DataTable
              rows={page.results}
              rowKey={(m) => m.id}
              onRowPress={(m) => router.push(`/inventory/parts/${m.part.id}`)}
              total={page.count}
              columns={[
                { key: 'date', title: 'Data', minWidth: 140, render: (m) => <Cell sub={m.created_by ?? undefined}>{formatDateTime(m.created_at)}</Cell> },
                { key: 'part', title: 'Peça', flex: 2, minWidth: 200, render: (m) => <Cell strong sub={m.part.sku}>{m.part.name}</Cell> },
                { key: 'workshop', title: 'Oficina', minWidth: 130, render: (m) => <Cell>{m.workshop.name}</Cell> },
                { key: 'type', title: 'Tipo', minWidth: 170, render: (m) => <StatusChip label={m.movement_type_label} tone={MOVEMENT_TONE[m.movement_type]} /> },
                { key: 'qty', title: 'Qtd.', align: 'right', minWidth: 90, render: (m) => <Cell strong>{formatQty(m.signed_quantity, m.part.unit)}</Cell> },
                { key: 'balance', title: 'Saldo', align: 'right', minWidth: 90, render: (m) => <Cell>{formatQty(m.balance_after, m.part.unit)}</Cell> },
                { key: 'reason', title: 'Motivo', flex: 1.5, minWidth: 180, render: (m) => <Cell sub={m.is_reversed ? 'Corrigido' : undefined}>{m.reason || m.reference_type_label}</Cell> },
              ]}
            />
          </SectionCard>
        )
      }
    </QueryState>
  );
}

function OpenCountDialog({ visible, onDismiss }: { visible: boolean; onDismiss: () => void }) {
  const router = useRouter();
  const open = useOpenCount();
  const single = useSingleWorkshop();
  const [workshop, setWorkshop] = useState<string | null>(null);
  const [notes, setNotes] = useState('');
  const [error, setError] = useState<string | null>(null);
  const chosen = workshop ?? single;

  const submit = async () => {
    if (!chosen) return;
    setError(null);
    try {
      const count = await open.mutateAsync({ workshop: chosen, notes: notes.trim() });
      onDismiss();
      router.push(`/inventory/counts/${count.id}`);
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <Portal>
      <Dialog visible={visible} onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>Abrir contagem de inventário</Dialog.Title>
        <Dialog.Content style={styles.dialogContent}>
          <WorkshopChips value={chosen} onChange={setWorkshop} />
          <TextInput mode="outlined" dense label="Notas" value={notes} onChangeText={setNotes} />
          <Text style={styles.muted}>A contagem fotografa o stock de todas as peças activas. Ao fechar, as diferenças geram ajustes.</Text>
          {error ? <Text style={styles.error}>{error}</Text> : null}
        </Dialog.Content>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button mode="contained" disabled={!chosen || open.isPending} loading={open.isPending} onPress={() => void submit()}>
            Abrir
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

function CountsTab() {
  const router = useRouter();
  const counts = useCounts();
  return (
    <QueryState query={counts} loadingMessage="A carregar contagens…">
      {(page) =>
        page.results.length === 0 ? (
          <EmptyState icon="clipboard-check-outline" title="Sem contagens" description="Abra uma contagem para conferir o stock físico." />
        ) : (
          <SectionCard title="Contagens" icon="clipboard-check" tag={page.count} flush>
            <DataTable
              rows={page.results}
              rowKey={(c) => c.id}
              onRowPress={(c) => router.push(`/inventory/counts/${c.id}`)}
              total={page.count}
              columns={[
                { key: 'date', title: 'Aberta em', minWidth: 140, render: (c) => <Cell>{formatDateTime(c.created_at)}</Cell> },
                { key: 'workshop', title: 'Oficina', flex: 1.4, minWidth: 160, render: (c) => <Cell strong sub={c.notes || undefined}>{c.workshop.name}</Cell> },
                { key: 'status', title: 'Estado', minWidth: 110, render: (c) => <StatusChip label={c.status_label} tone={c.status === 'ABERTA' ? 'warning' : 'success'} /> },
                { key: 'closed', title: 'Fechada em', minWidth: 120, render: (c) => <Cell>{formatDate(c.closed_at)}</Cell> },
              ]}
            />
          </SectionCard>
        )
      }
    </QueryState>
  );
}

function ToolsTab({ onEdit }: { onEdit: (tool: Tool) => void }) {
  const canManage = usePermission('inventory.manage');
  const tools = useTools();
  return (
    <QueryState query={tools} loadingMessage="A carregar ferramentas…">
      {(page) =>
        page.results.length === 0 ? (
          <EmptyState icon="wrench-outline" title="Sem ferramentas" description="Registe os equipamentos da oficina e o seu estado." />
        ) : (
          <SectionCard title="Ferramentas e equipamentos" icon="screwdriver-wrench" tag={page.count} flush>
            <DataTable
              rows={page.results}
              rowKey={(t) => t.id}
              onRowPress={canManage ? onEdit : undefined}
              total={page.count}
              columns={[
                { key: 'code', title: 'Código', minWidth: 110, render: (t) => <Cell id>{t.code}</Cell> },
                { key: 'name', title: 'Ferramenta', flex: 2, minWidth: 200, render: (t) => <Cell strong sub={t.notes || undefined}>{t.name}</Cell> },
                { key: 'workshop', title: 'Oficina', minWidth: 140, render: (t) => <Cell sub={t.location || undefined}>{t.workshop.name}</Cell> },
                { key: 'condition', title: 'Estado', minWidth: 140, render: (t) => <StatusChip label={t.condition_label} tone={TOOL_TONE[t.condition]} /> },
              ]}
            />
          </SectionCard>
        )
      }
    </QueryState>
  );
}

export function InventoryScreen() {
  const router = useRouter();
  const canManage = usePermission('inventory.manage');
  const canAdjust = usePermission('inventory.adjust');
  const [tab, setTab] = useState<Tab>('parts');
  const [creatingPart, setCreatingPart] = useState(false);
  const [openingCount, setOpeningCount] = useState(false);
  const [tool, setTool] = useState<Tool | null>(null);
  const [creatingTool, setCreatingTool] = useState(false);

  const actions =
    tab === 'counts' && canAdjust ? (
      <Button mode="contained" icon="clipboard-check" onPress={() => setOpeningCount(true)}>
        Nova contagem
      </Button>
    ) : tab === 'tools' && canManage ? (
      <Button mode="contained" icon="plus" onPress={() => setCreatingTool(true)}>
        Nova ferramenta
      </Button>
    ) : canManage ? (
      <Button mode="contained" icon="plus" onPress={() => setCreatingPart(true)}>
        Nova peça
      </Button>
    ) : null;

  return (
    <Screen>
      <PageHeader title="Inventário" subtitle="Peças, stock por oficina, movimentos, contagens e ferramentas." actions={actions} />
      <SegmentedButtons
        value={tab}
        onValueChange={(v) => setTab(v as Tab)}
        buttons={[
          { value: 'parts', label: 'Peças' },
          { value: 'low', label: 'Stock baixo' },
          { value: 'movements', label: 'Movimentos' },
          { value: 'counts', label: 'Contagens' },
          { value: 'tools', label: 'Ferramentas' },
        ]}
      />
      {tab === 'parts' ? <PartsTab /> : null}
      {tab === 'low' ? <LowStockTab /> : null}
      {tab === 'movements' ? <MovementsTab /> : null}
      {tab === 'counts' ? <CountsTab /> : null}
      {tab === 'tools' ? <ToolsTab onEdit={setTool} /> : null}
      <PartFormDialog visible={creatingPart} part={null} onDismiss={() => setCreatingPart(false)} onSaved={(p) => router.push(`/inventory/parts/${p.id}`)} />
      <OpenCountDialog visible={openingCount} onDismiss={() => setOpeningCount(false)} />
      <ToolDialog
        visible={creatingTool || tool !== null}
        tool={tool}
        onDismiss={() => {
          setCreatingTool(false);
          setTool(null);
        }}
      />
    </Screen>
  );
}

const styles = StyleSheet.create({
  filters: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md, alignItems: 'center' },
  search: { flexGrow: 1, flexBasis: 320 },
  segment: { minWidth: 220 },
  dialog: { maxWidth: 560, width: '94%', alignSelf: 'center' },
  dialogContent: { gap: spacing.md },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
});
