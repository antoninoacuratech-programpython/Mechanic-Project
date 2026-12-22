import { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { ActivityIndicator, Avatar, Icon, Text } from 'react-native-paper';

import { TextInput } from '@/components/paper';
import { IconButton } from '@/components/IconButton';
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

function initials(name: string): string {
  const parts = name.trim().split(/\s+/);
  return ((parts[0]?.[0] ?? '') + (parts.length > 1 ? parts[parts.length - 1][0] : '')).toUpperCase();
}

/** Selecciona um cliente activo por nome, telefone, NIF ou matrícula. */
export function CustomerPicker({ label, value, onChange, excludeId, error }: Props) {
  const [term, setTerm] = useState('');
  const [hovered, setHovered] = useState<string | null>(null);
  const search = useDebounced(term.trim());
  const results = useCustomers({ search, is_active: true, page_size: 8 }, !value && search.length > 0);

  if (value) {
    return (
      <View style={styles.field}>
        <Text variant="labelLarge">{label}</Text>
        <View style={styles.selected}>
          <Avatar.Text size={36} label={initials(value.name)} style={styles.avatar} />
          <View style={styles.grow}>
            <Text variant="titleSmall">{value.name}</Text>
            {value.phone ? <Text style={styles.muted}>{value.phone}</Text> : null}
          </View>
          <IconButton icon="close" accessibilityLabel="Escolher outro cliente" onPress={() => onChange(null)} />
        </View>
      </View>
    );
  }

  const options = (results.data?.results ?? []).filter((c) => c.id !== excludeId);
  const searching = search.length > 0;
  const loading = results.isFetching;

  return (
    <View style={styles.field}>
      <Text variant="labelLarge">{label}</Text>
      <TextInput
        mode="outlined"
        dense
        value={term}
        onChangeText={setTerm}
        placeholder="Pesquisar por nome, telefone, NIF ou matrícula"
        style={styles.input}
        outlineStyle={[styles.outline, error ? styles.outlineError : null]}
        left={<TextInput.Icon icon="magnify" color={colors.textMuted} />}
        right={
          loading ? (
            <TextInput.Icon icon={() => <ActivityIndicator size={16} />} />
          ) : term ? (
            <TextInput.Icon icon="close-circle" color={colors.textMuted} onPress={() => setTerm('')} accessibilityLabel="Limpar pesquisa" />
          ) : undefined
        }
      />
      {!searching ? (
        <Text variant="bodySmall" style={styles.muted}>
          Comece a escrever para ver os clientes.
        </Text>
      ) : null}
      {searching && !loading && options.length === 0 ? (
        <View style={styles.empty}>
          <Icon source="account-search-outline" size={20} color={colors.textMuted} />
          <Text style={styles.muted}>Nenhum cliente activo encontrado para «{search}».</Text>
        </View>
      ) : null}
      {options.length > 0 ? (
        <ScrollView style={styles.results} nestedScrollEnabled>
          {options.map((c, index) => {
            const details = [c.phone, c.nif && `NIF ${c.nif}`].filter(Boolean).join(' · ');
            return (
              <Pressable
                key={c.id}
                accessibilityRole="button"
                accessibilityLabel={`Escolher ${c.name}`}
                onHoverIn={() => setHovered(c.id)}
                onHoverOut={() => setHovered(null)}
                onPress={() => {
                  onChange({ id: c.id, name: c.name, phone: c.phone });
                  setTerm('');
                }}
                style={[styles.option, index > 0 && styles.divider, hovered === c.id && styles.optionHover]}
              >
                <View style={styles.optionIcon}>
                  <Icon source={c.customer_type === 'COMPANY' ? 'domain' : 'account'} size={20} color={colors.info} />
                </View>
                <View style={styles.grow}>
                  <Text variant="titleSmall">{c.name}</Text>
                  {details ? <Text style={styles.muted}>{details}</Text> : null}
                </View>
                <Icon source="chevron-right" size={20} color={colors.textMuted} />
              </Pressable>
            );
          })}
        </ScrollView>
      ) : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  field: { gap: spacing.sm },
  input: { backgroundColor: '#FFFFFF' },
  outline: { borderRadius: 10, borderColor: colors.borderStrong },
  outlineError: { borderColor: colors.error },
  results: {
    maxHeight: 280,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 10,
    backgroundColor: '#FFFFFF',
  },
  option: { flexDirection: 'row', alignItems: 'center', gap: spacing.md, paddingHorizontal: spacing.md, paddingVertical: spacing.sm },
  optionHover: { backgroundColor: '#F4F7FB' },
  divider: { borderTopWidth: 1, borderTopColor: colors.border },
  optionIcon: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: '#E8F0FA',
    alignItems: 'center',
    justifyContent: 'center',
  },
  selected: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    paddingLeft: spacing.md,
    paddingVertical: spacing.xs,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 10,
    backgroundColor: '#F7FAFD',
  },
  avatar: { backgroundColor: colors.info },
  grow: { flex: 1, gap: 2 },
  empty: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm, paddingVertical: spacing.xs },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
});
