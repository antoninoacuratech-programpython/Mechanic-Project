import { useRouter } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Card, Icon, Searchbar, SegmentedButtons, Text } from 'react-native-paper';

import { Button } from '@/components/Button';

import { EmptyState } from '@/components/EmptyState';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { useDebounced } from '@/hooks/useDebounced';
import { colors, spacing } from '@/theme/tokens';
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
            <View style={styles.list}>
              {page.results.map((d) => (
                <Card key={d.id} mode="outlined" onPress={() => router.push(`/diagnostics/${d.id}`)}>
                  <Card.Content style={styles.row}>
                    <View style={styles.icon}>
                      <Icon source="car-wrench" size={26} color={colors.navy700} />
                    </View>
                    <View style={styles.texts}>
                      <Text variant="titleMedium">
                        {d.vehicle.plate} · {d.vehicle.make} {d.vehicle.model}
                      </Text>
                      <Text style={styles.muted} numberOfLines={1}>
                        {d.customer.name} · {d.mileage_in.toLocaleString('pt-PT')} km · {d.customer_complaint}
                      </Text>
                      <View style={styles.chips}>
                        <StatusChip label={d.status_label} tone={d.status === 'CONCLUIDO' ? 'success' : 'warning'} />
                        <Text style={styles.muted}>
                          {formatDate(d.created_at)}
                          {d.performed_by ? ` · ${d.performed_by.full_name}` : ''}
                        </Text>
                      </View>
                    </View>
                    <Icon source="chevron-right" size={22} color={colors.textMuted} />
                  </Card.Content>
                </Card>
              ))}
            </View>
          )
        }
      </QueryState>
      <NewDiagnosticDialog visible={creating} onDismiss={() => setCreating(false)} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  list: { gap: spacing.md },
  row: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  icon: { width: 44, height: 44, borderRadius: 22, backgroundColor: colors.background, alignItems: 'center', justifyContent: 'center' },
  texts: { flex: 1, gap: spacing.xs },
  muted: { color: colors.textMuted },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
});
