import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { Chip, Dialog, Portal, Searchbar, SegmentedButtons, Switch, Text, TextInput } from 'react-native-paper';

import { Button } from '@/components/Button';
import { Cell, DataTable } from '@/components/DataTable';
import { EmptyState } from '@/components/EmptyState';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { SectionCard } from '@/components/SectionCard';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { useDebounced } from '@/hooks/useDebounced';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import type { CatalogItem, ServiceCategory } from '@/types/api';
import { formatKz } from '@/utils/format';

import { useCatalog, useSaveCatalogItem, useSaveServiceCategory, useServiceCategories } from './queries';

const MONEY = /^\d+([.,]\d{1,2})?$/;

function CatalogItemDialog({ visible, item, onDismiss }: { visible: boolean; item: CatalogItem | null; onDismiss: () => void }) {
  const save = useSaveCatalogItem();
  const categories = useServiceCategories();
  const saveCategory = useSaveServiceCategory();
  const { notify } = useFeedback();
  const [name, setName] = useState('');
  const [code, setCode] = useState('');
  const [price, setPrice] = useState('');
  const [hours, setHours] = useState('');
  const [category, setCategory] = useState<string | null>(null);
  const [newCategory, setNewCategory] = useState('');
  const [active, setActive] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!visible) return;
    setName(item?.name ?? '');
    setCode(item?.code ?? '');
    setPrice(item ? String(Number(item.default_price)) : '');
    setHours(item?.estimated_hours ? String(Number(item.estimated_hours)) : '');
    setCategory(item?.category?.id ?? null);
    setNewCategory('');
    setActive(item?.is_active ?? true);
    setError(null);
  }, [visible, item]);

  const ready = name.trim() && MONEY.test(price.trim()) && (!hours.trim() || MONEY.test(hours.trim()));

  const addCategory = async () => {
    if (!newCategory.trim()) return;
    try {
      const created = await saveCategory.mutateAsync({ name: newCategory.trim() });
      setCategory(created.id);
      setNewCategory('');
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const submit = async () => {
    if (!ready) return;
    setError(null);
    try {
      await save.mutateAsync({
        id: item?.id,
        input: {
          name: name.trim(),
          code: code.trim(),
          category,
          default_price: price.trim().replace(',', '.'),
          estimated_hours: hours.trim() ? hours.trim().replace(',', '.') : null,
          ...(item ? { is_active: active } : {}),
        },
      });
      notify(item ? 'Serviço actualizado.' : 'Serviço adicionado ao catálogo.');
      onDismiss();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <Portal>
      <Dialog visible={visible} onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>{item ? 'Editar tipo de serviço' : 'Novo tipo de serviço'}</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.dialogContent} keyboardShouldPersistTaps="handled">
            <View style={styles.row}>
              <TextInput dense mode="outlined" label="Serviço" value={name} onChangeText={setName} style={styles.grow} />
              <TextInput dense mode="outlined" label="Código" value={code} onChangeText={setCode} style={styles.small} autoCapitalize="characters" />
            </View>
            <View style={styles.row}>
              <TextInput dense mode="outlined" label="Preço de referência (Kz)" value={price} onChangeText={setPrice} keyboardType="decimal-pad" style={styles.grow} error={price.trim() !== '' && !MONEY.test(price.trim())} />
              <TextInput dense mode="outlined" label="Horas previstas" value={hours} onChangeText={setHours} keyboardType="decimal-pad" style={styles.grow} error={hours.trim() !== '' && !MONEY.test(hours.trim())} />
            </View>
            <Text variant="labelLarge">Categoria</Text>
            <View style={styles.chips}>
              <Chip selected={category === null} showSelectedOverlay onPress={() => setCategory(null)}>
                Sem categoria
              </Chip>
              {(categories.data?.results ?? []).map((c) => (
                <Chip key={c.id} selected={category === c.id} showSelectedOverlay onPress={() => setCategory(c.id)}>
                  {c.name}
                </Chip>
              ))}
            </View>
            <View style={styles.row}>
              <TextInput dense mode="outlined" label="Nova categoria" value={newCategory} onChangeText={setNewCategory} style={styles.grow} />
              <Button onPress={() => void addCategory()} disabled={!newCategory.trim()} loading={saveCategory.isPending}>
                Adicionar
              </Button>
            </View>
            {item ? (
              <View style={styles.switchRow}>
                <Switch value={active} onValueChange={setActive} />
                <Text>{active ? 'Activo (aparece nos orçamentos)' : 'Inactivo'}</Text>
              </View>
            ) : null}
            <Text style={styles.muted}>Mudar um preço não altera orçamentos nem OS já emitidos.</Text>
            {error ? <Text style={styles.error}>{error}</Text> : null}
          </ScrollView>
        </Dialog.ScrollArea>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button mode="contained" disabled={!ready || save.isPending} loading={save.isPending} onPress={() => void submit()}>
            Guardar
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

function CategoryDialog({ category, onDismiss }: { category: ServiceCategory | null; onDismiss: () => void }) {
  const save = useSaveServiceCategory();
  const { notify } = useFeedback();
  const [name, setName] = useState('');
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setName(category?.name ?? '');
    setError(null);
  }, [category]);

  const submit = async () => {
    if (!category || !name.trim()) return;
    setError(null);
    try {
      await save.mutateAsync({ id: category.id, name: name.trim() });
      notify('Categoria renomeada.');
      onDismiss();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <Portal>
      <Dialog visible={category !== null} onDismiss={onDismiss} style={styles.smallDialog}>
        <Dialog.Title>Renomear categoria</Dialog.Title>
        <Dialog.Content style={styles.dialogContentPlain}>
          <TextInput dense mode="outlined" label="Nome" value={name} onChangeText={setName} />
          {error ? <Text style={styles.error}>{error}</Text> : null}
        </Dialog.Content>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button mode="contained" disabled={!name.trim() || save.isPending} loading={save.isPending} onPress={() => void submit()}>
            Guardar
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

/** Catálogo de tipos de serviço (mão-de-obra com preço de referência). */
export function ServicesScreen() {
  const canManage = usePermission('catalog.manage');
  const { notifyError } = useFeedback();
  const [search, setSearch] = useState('');
  const [showInactive, setShowInactive] = useState(false);
  const [editing, setEditing] = useState<CatalogItem | null>(null);
  const [creating, setCreating] = useState(false);
  const [renaming, setRenaming] = useState<ServiceCategory | null>(null);
  const term = useDebounced(search.trim());
  const catalog = useCatalog(term);
  const categories = useServiceCategories();
  const save = useSaveCatalogItem();

  const toggle = (item: CatalogItem) =>
    save.mutateAsync({ id: item.id, input: { is_active: !item.is_active } }).catch(notifyError);

  return (
    <Screen>
      <PageHeader
        title="Tipos de serviço"
        subtitle="Catálogo de serviços com preço de referência e horas previstas."
        actions={
          canManage ? (
            <Button mode="contained" icon="plus" onPress={() => setCreating(true)}>
              Novo serviço
            </Button>
          ) : null
        }
      />
      <View style={styles.filters}>
        <Searchbar placeholder="Nome ou código" value={search} onChangeText={setSearch} style={styles.search} />
        <SegmentedButtons
          value={showInactive ? 'all' : 'active'}
          onValueChange={(v) => setShowInactive(v === 'all')}
          buttons={[
            { value: 'active', label: 'Activos' },
            { value: 'all', label: 'Todos' },
          ]}
          style={styles.segment}
        />
      </View>
      <QueryState query={catalog} loadingMessage="A carregar catálogo…">
        {(page) => {
          const rows = showInactive ? page.results : page.results.filter((i) => i.is_active);
          return rows.length === 0 ? (
            <EmptyState
              icon="format-list-checks"
              title={term ? 'Nenhum resultado' : 'Sem tipos de serviço'}
              description={term ? 'Tente outro termo.' : 'Registe os serviços que a oficina presta para os usar nos orçamentos.'}
            />
          ) : (
            <SectionCard title="Serviços" icon="list-check" tag={rows.length} flush>
              <DataTable
                rows={rows}
                rowKey={(i) => i.id}
                onRowPress={canManage ? setEditing : undefined}
                columns={[
                  { key: 'code', title: 'Código', minWidth: 110, render: (i) => <Cell id>{i.code || '—'}</Cell> },
                  { key: 'name', title: 'Serviço', flex: 2, minWidth: 220, render: (i) => <Cell strong sub={i.category?.name}>{i.name}</Cell> },
                  { key: 'hours', title: 'Horas', align: 'right', minWidth: 90, render: (i) => <Cell>{i.estimated_hours ? `${Number(i.estimated_hours).toLocaleString('pt-PT')} h` : '—'}</Cell> },
                  { key: 'price', title: 'Preço', align: 'right', minWidth: 130, render: (i) => <Cell strong>{formatKz(i.default_price)}</Cell> },
                  {
                    key: 'status',
                    title: 'Estado',
                    minWidth: 130,
                    render: (i) =>
                      canManage ? (
                        <View style={styles.switchRow}>
                          <Switch value={i.is_active} onValueChange={() => void toggle(i)} />
                          <Text style={styles.muted}>{i.is_active ? 'Activo' : 'Inactivo'}</Text>
                        </View>
                      ) : (
                        <StatusChip label={i.is_active ? 'Activo' : 'Inactivo'} tone={i.is_active ? 'success' : 'danger'} />
                      ),
                  },
                ]}
              />
            </SectionCard>
          );
        }}
      </QueryState>
      {canManage && (categories.data?.results.length ?? 0) > 0 ? (
        <SectionCard title="Categorias" icon="tags">
          <View style={styles.chips}>
            {categories.data!.results.map((c) => (
              <Chip key={c.id} icon="pencil-outline" onPress={() => setRenaming(c)}>
                {c.name}
              </Chip>
            ))}
          </View>
        </SectionCard>
      ) : null}
      <CatalogItemDialog
        visible={creating || editing !== null}
        item={editing}
        onDismiss={() => {
          setCreating(false);
          setEditing(null);
        }}
      />
      <CategoryDialog category={renaming} onDismiss={() => setRenaming(null)} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  filters: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md, alignItems: 'center' },
  search: { flexGrow: 1, flexBasis: 320 },
  segment: { minWidth: 220 },
  dialog: { maxWidth: 620, width: '94%', alignSelf: 'center', maxHeight: '94%' },
  smallDialog: { maxWidth: 440, width: '94%', alignSelf: 'center' },
  scrollArea: { paddingHorizontal: 0 },
  dialogContent: { gap: spacing.md, padding: spacing.lg },
  dialogContentPlain: { gap: spacing.md },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
  grow: { flexGrow: 1, flexBasis: 200 },
  small: { width: 140 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  switchRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
});
