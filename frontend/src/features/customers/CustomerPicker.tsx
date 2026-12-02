import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { ActivityIndicator, Chip, List, Searchbar, Text } from 'react-native-paper';

import { useDebounced } from '@/hooks/useDebounced';
import { colors, spacing } from '@/theme/tokens';
import type { CustomerRef } from '@/types/api';

import { useCustomers } from './queries';

interface Props {
  label: string;
  value: CustomerRef | null;
  onChange: (customer: CustomerRef | null) => void;
  excludeId?: string;
  error?: string;
}

/** Selecciona um cliente activo por nome, telefone, NIF ou matrícula. */
export function CustomerPicker({ label, value, onChange, excludeId, error }: Props) {
  const [term, setTerm] = useState('');
  const search = useDebounced(term.trim());
  const results = useCustomers({ search, is_active: true, page_size: 8 }, !value && search.length > 0);

  if (value) {
    return (
      <View style={styles.field}>
        <Text variant="labelLarge">{label}</Text>
        <Chip icon="account" onClose={() => onChange(null)} style={styles.chip}>
          {value.name}
          {value.phone ? ` · ${value.phone}` : ''}
        </Chip>
      </View>
    );
  }

  const options = (results.data?.results ?? []).filter((c) => c.id !== excludeId);
  return (
    <View style={styles.field}>
      <Text variant="labelLarge">{label}</Text>
      <Searchbar placeholder="Nome, telefone, NIF ou matrícula" value={term} onChangeText={setTerm} />
      {results.isFetching ? <ActivityIndicator style={styles.loading} /> : null}
      {search && !results.isFetching && options.length === 0 ? (
        <Text style={styles.muted}>Nenhum cliente activo encontrado.</Text>
      ) : null}
      {options.map((c) => (
        <List.Item
          key={c.id}
          title={c.name}
          description={[c.phone, c.nif && `NIF ${c.nif}`].filter(Boolean).join(' · ')}
          left={(props) => <List.Icon {...props} icon={c.customer_type === 'COMPANY' ? 'domain' : 'account'} />}
          onPress={() => {
            onChange({ id: c.id, name: c.name, phone: c.phone });
            setTerm('');
          }}
        />
      ))}
      {error ? <Text style={styles.error}>{error}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  field: { gap: spacing.xs },
  chip: { alignSelf: 'flex-start' },
  loading: { marginVertical: spacing.sm },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
});
