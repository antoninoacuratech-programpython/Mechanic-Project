import { useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { Chip, Dialog, Portal, Searchbar, SegmentedButtons, Switch, Text, TextInput } from 'react-native-paper';

import { Button } from '@/components/Button';

import { Cell, DataTable } from '@/components/DataTable';
import { EmptyState } from '@/components/EmptyState';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Plate } from '@/components/Plate';
import { Screen } from '@/components/Screen';
import { SectionCard } from '@/components/SectionCard';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { CustomerPicker } from '@/features/customers/CustomerPicker';
import { useVehicles } from '@/features/vehicles/queries';
import { useWorkshops } from '@/features/workshops/queries';
import { useDebounced } from '@/hooks/useDebounced';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import type { CatalogItem, CustomerRef } from '@/types/api';
import { formatDate, formatKz } from '@/utils/format';

import { useCatalog, useCreateQuote, useQuotes, useSaveCatalogItem } from './queries';
import { QUOTE_TONE } from './QuoteEditorScreen';

type Filter = 'open' | 'APROVADO' | 'all';

function NewQuoteDialog({ visible, onDismiss }: { visible: boolean; onDismiss: () => void }) {
  const router = useRouter();
  const create = useCreateQuote();
  const workshops = useWorkshops('');
  const [workshopId, setWorkshopId] = useState<string | null>(null);
  const [customer, setCustomer] = useState<CustomerRef | null>(null);
  const [vehicleId, setVehicleId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const vehicles = useVehicles({ customer: customer?.id, is_active: true }, Boolean(customer));
  const active = (workshops.data?.results ?? []).filter((w) => w.is_active);

  useEffect(() => {
    if (!visible) return;
    setCustomer(null);
    setVehicleId(null);
    setError(null);
    setWorkshopId(null);
  }, [visible]);
  useEffect(() => {
    if (visible && !workshopId && active.length === 1) setWorkshopId(active[0].id);
  }, [visible, workshopId, active]);

  const submit = async () => {
    if (!workshopId || !customer || !vehicleId) return;
    setError(null);
    try {
      const quote = await create.mutateAsync({ workshop: workshopId, customer: customer.id, vehicle: vehicleId, items: [] });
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
            {active.length > 1 ? (
              <View style={styles.chips}>
                {active.map((w) => (
                  <Chip key={w.id} icon="garage" selected={workshopId === w.id} showSelectedOverlay onPress={() => setWorkshopId(w.id)}>
                    {w.name}
                  </Chip>
                ))}
              </View>
            ) : null}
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
          <Button mode="contained" disabled={!workshopId || !customer || !vehicleId || create.isPending} loading={create.isPending} onPress={() => void submit()}>
            Criar
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

function CatalogDialog({ visible, onDismiss }: { visible: boolean; onDismiss: () => void }) {
  const catalog = useCatalog('');
  const save = useSaveCatalogItem();
  const { notifyError } = useFeedback();
  const [name, setName] = useState('');
  const [code, setCode] = useState('');
  const [price, setPrice] = useState('');
  const [hours, setHours] = useState('');
  const [error, setError] = useState<string | null>(null);

  const add = async () => {
    setError(null);
    try {
      await save.mutateAsync({
        input: {
          name: name.trim(),
          code: code.trim(),
          default_price: price.replace(',', '.'),
          estimated_hours: hours ? hours.replace(',', '.') : null,
        },
      });
      setName('');
      setCode('');
      setPrice('');
      setHours('');
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const toggle = (item: CatalogItem) => save.mutateAsync({ id: item.id, input: { is_active: !item.is_active } }).catch(notifyError);

  return (
    <Portal>
      <Dialog visible={visible} onDismiss={onDismiss} style={styles.wideDialog}>
        <Dialog.Title>Catálogo de serviços</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.dialogContent}>
            <Text style={styles.muted}>Preços de referência da mão-de-obra. Mudar um preço não altera orçamentos nem OS já emitidos.</Text>
            <QueryState query={catalog} loadingMessage="A carregar…">
              {(page) => (
                <View>
                  {page.results.map((item) => (
                    <View key={item.id} style={styles.catalogRow}>
                      <Text style={[styles.grow, !item.is_active && styles.inactive]}>
                        {item.code ? `${item.code} · ` : ''}
                        {item.name}
                        {item.estimated_hours ? ` · ${Number(item.estimated_hours)} h` : ''}
                      </Text>
                      <Text style={styles.price}>{formatKz(item.default_price)}</Text>
                      <Switch value={item.is_active} onValueChange={() => void toggle(item)} />
                    </View>
                  ))}
                  {page.results.length === 0 ? <Text style={styles.muted}>Ainda sem serviços.</Text> : null}
                </View>
              )}
            </QueryState>
            <View style={styles.addRow}>
              <TextInput dense mode="outlined" label="Serviço" value={name} onChangeText={setName} style={styles.grow} />
              <TextInput dense mode="outlined" label="Código" value={code} onChangeText={setCode} style={styles.small} autoCapitalize="characters" />
              <TextInput dense mode="outlined" label="Preço (Kz)" value={price} onChangeText={setPrice} keyboardType="decimal-pad" style={styles.small} />
              <TextInput dense mode="outlined" label="Horas" value={hours} onChangeText={setHours} keyboardType="decimal-pad" style={styles.tiny} />
              <Button mode="outlined" icon="plus" disabled={!name.trim() || !/^\d+([.,]\d{1,2})?$/.test(price.trim()) || save.isPending} onPress={() => void add()}>
                Adicionar
              </Button>
            </View>
            {error ? <Text style={styles.error}>{error}</Text> : null}
          </ScrollView>
        </Dialog.ScrollArea>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Fechar</Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

export function QuotesScreen() {
  const router = useRouter();
  const canManage = usePermission('quotes.manage');
  const canCatalog = usePermission('catalog.manage');
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<Filter>('open');
  const [creating, setCreating] = useState(false);
  const [catalogOpen, setCatalogOpen] = useState(false);
  const term = useDebounced(search.trim());
  const quotes = useQuotes({
    search: term || undefined,
    status: filter === 'open' ? 'RASCUNHO,ENVIADO' : filter === 'all' ? undefined : filter,
  });

  return (
    <Screen>
      <PageHeader
        title="Orçamentos"
        subtitle="Propostas ao cliente: linhas, totais e aprovação."
        actions={
          <View style={styles.headerActions}>
            {canCatalog ? (
              <Button icon="book-open-variant" onPress={() => setCatalogOpen(true)}>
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
      <Searchbar placeholder="Número, matrícula ou cliente" value={search} onChangeText={setSearch} />
      <SegmentedButtons
        value={filter}
        onValueChange={(v) => setFilter(v as Filter)}
        buttons={[
          { value: 'open', label: 'Por decidir' },
          { value: 'APROVADO', label: 'Aprovados' },
          { value: 'all', label: 'Todos' },
        ]}
      />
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
      <CatalogDialog visible={catalogOpen} onDismiss={() => setCatalogOpen(false)} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  headerActions: { flexDirection: 'row', gap: spacing.sm, flexWrap: 'wrap' },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
  dialog: { maxWidth: 560, width: '94%', alignSelf: 'center', maxHeight: '92%' },
  wideDialog: { maxWidth: 760, width: '96%', alignSelf: 'center', maxHeight: '92%' },
  scrollArea: { paddingHorizontal: 0 },
  dialogContent: { gap: spacing.md, padding: spacing.lg },
  catalogRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.md, paddingVertical: spacing.xs, borderBottomWidth: 1, borderBottomColor: colors.border },
  price: { fontVariant: ['tabular-nums'], minWidth: 110, textAlign: 'right' },
  inactive: { color: colors.textMuted, textDecorationLine: 'line-through' },
  addRow: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
  grow: { flexGrow: 1, flexBasis: 200 },
  small: { width: 130 },
  tiny: { width: 80 },
});
