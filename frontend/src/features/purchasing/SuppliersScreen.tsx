import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet } from 'react-native';
import { Portal, Switch, Text } from 'react-native-paper';

import { Searchbar } from '@/components/Searchbar';
import { Dialog, TextInput } from '@/components/paper';
import { View } from 'react-native';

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
import type { Supplier } from '@/types/api';

import { useSaveSupplier, useSuppliers } from './queries';

const EMPTY = { name: '', nif: '', phone: '', email: '', contact_name: '', address: '', notes: '' };

function SupplierDialog({ supplier, visible, onDismiss }: { supplier: Supplier | null; visible: boolean; onDismiss: () => void }) {
  const save = useSaveSupplier();
  const { notify } = useFeedback();
  const [form, setForm] = useState(EMPTY);
  const [active, setActive] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!visible) return;
    setForm(supplier ? { ...EMPTY, ...Object.fromEntries(Object.keys(EMPTY).map((k) => [k, (supplier as never)[k] ?? ''])) } : EMPTY);
    setActive(supplier?.is_active ?? true);
    setError(null);
  }, [visible, supplier]);

  const field = (key: keyof typeof EMPTY, label: string, extra: object = {}) => (
    <TextInput mode="outlined" dense label={label} value={form[key]} onChangeText={(v) => setForm({ ...form, [key]: v })} {...extra} />
  );

  const submit = async () => {
    setError(null);
    try {
      await save.mutateAsync({ id: supplier?.id, input: { ...form, is_active: active } });
      notify(supplier ? 'Fornecedor actualizado.' : 'Fornecedor registado.');
      onDismiss();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <Portal>
      <Dialog visible={visible} onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>{supplier ? supplier.name : 'Novo fornecedor'}</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.form}>
            {field('name', 'Nome *')}
            {field('nif', 'NIF')}
            {field('contact_name', 'Pessoa de contacto')}
            {field('phone', 'Telefone', { keyboardType: 'phone-pad' })}
            {field('email', 'E-mail', { keyboardType: 'email-address', autoCapitalize: 'none' })}
            {field('address', 'Morada')}
            {field('notes', 'Notas', { multiline: true })}
            {supplier ? (
              <View style={styles.switchRow}>
                <Switch value={active} onValueChange={setActive} />
                <Text>{active ? 'Activo' : 'Inactivo (não aparece em novos pedidos)'}</Text>
              </View>
            ) : null}
            {error ? <Text style={styles.error}>{error}</Text> : null}
          </ScrollView>
        </Dialog.ScrollArea>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button mode="contained" disabled={!form.name.trim() || save.isPending} loading={save.isPending} onPress={() => void submit()}>
            Guardar
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

export function SuppliersScreen() {
  const canManage = usePermission('suppliers.manage');
  const [search, setSearch] = useState('');
  const term = useDebounced(search.trim());
  const suppliers = useSuppliers({ search: term || undefined });
  const [editing, setEditing] = useState<Supplier | null>(null);
  const [open, setOpen] = useState(false);

  const edit = (supplier: Supplier | null) => {
    setEditing(supplier);
    setOpen(true);
  };

  return (
    <Screen>
      <PageHeader
        title="Fornecedores"
        subtitle="Quem fornece as peças da oficina."
        actions={
          canManage ? (
            <Button mode="contained" icon="plus" onPress={() => edit(null)}>
              Novo fornecedor
            </Button>
          ) : null
        }
      />
      <Searchbar placeholder="Nome ou NIF" value={search} onChangeText={setSearch} />
      <QueryState query={suppliers} loadingMessage="A carregar fornecedores…">
        {(page) =>
          page.results.length === 0 ? (
            <EmptyState icon="truck" title="Sem fornecedores" description="Registe os fornecedores para criar pedidos de compra." />
          ) : (
            <SectionCard title="Fornecedores" icon="truck" tag={page.count} flush>
              <DataTable
                rows={page.results}
                rowKey={(s) => s.id}
                onRowPress={canManage ? (s) => edit(s) : undefined}
                columns={[
                  { key: 'name', title: 'Nome', flex: 2, minWidth: 200, render: (s) => <Cell strong sub={s.nif ? `NIF ${s.nif}` : undefined}>{s.name}</Cell> },
                  { key: 'contact', title: 'Contacto', flex: 2, minWidth: 200, render: (s) => <Cell sub={s.email || undefined}>{[s.contact_name, s.phone].filter(Boolean).join(' · ') || '—'}</Cell> },
                  { key: 'state', title: 'Estado', minWidth: 110, render: (s) => <StatusChip label={s.is_active ? 'Activo' : 'Inactivo'} tone={s.is_active ? 'success' : 'delivered'} /> },
                ]}
              />
            </SectionCard>
          )
        }
      </QueryState>
      <SupplierDialog supplier={editing} visible={open} onDismiss={() => setOpen(false)} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  dialog: { maxWidth: 520, width: '94%', alignSelf: 'center', maxHeight: '90%' },
  scrollArea: { paddingHorizontal: 0 },
  form: { gap: spacing.sm, padding: spacing.lg },
  switchRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  error: { color: colors.error },
});
