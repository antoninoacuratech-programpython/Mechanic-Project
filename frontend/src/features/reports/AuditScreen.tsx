import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { Searchbar } from '@/components/Searchbar';
import { Chip } from '@/components/paper';
import { Button } from '@/components/Button';
import { EmptyState } from '@/components/EmptyState';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { SectionCard } from '@/components/SectionCard';
import { useDebounced } from '@/hooks/useDebounced';
import { colors, spacing } from '@/theme/tokens';
import type { AuditLogEntry } from '@/types/api';
import { formatDateTime } from '@/utils/format';

import { useAuditActions, useAuditLogs } from './queries';

/** Grupos de acções (prefixo antes do ponto) para filtrar depressa. */
function groupsOf(actions: string[]): string[] {
  return [...new Set(actions.map((a) => a.split('.')[0]))].sort();
}

function formatValue(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—';
  return typeof value === 'object' ? JSON.stringify(value) : String(value);
}

function Entry({ entry }: { entry: AuditLogEntry }) {
  const [open, setOpen] = useState(false);
  const changes = Object.entries(entry.changes ?? {});
  return (
    <View style={styles.entry}>
      <View style={styles.row}>
        <Text style={styles.action}>{entry.action}</Text>
        <Text style={styles.muted}>{formatDateTime(entry.created_at)}</Text>
        <Text style={styles.muted}>{entry.actor_email || 'sistema'}</Text>
        {changes.length ? (
          <Button compact icon={open ? 'chevron-up' : 'chevron-down'} onPress={() => setOpen(!open)}>
            {open ? 'Esconder' : 'Detalhes'}
          </Button>
        ) : null}
      </View>
      {entry.entity_type ? (
        <Text style={styles.small}>
          {entry.entity_type} {entry.entity_id}
          {entry.ip_address ? ` · IP ${entry.ip_address}` : ''}
        </Text>
      ) : null}
      {open
        ? changes.map(([key, value]) => (
            <Text key={key} style={styles.change}>
              {key}: {formatValue(value)}
            </Text>
          ))
        : null}
    </View>
  );
}

/** Registo de auditoria: só leitura, com filtro por grupo de acções e pesquisa. */
export function AuditScreen() {
  const [search, setSearch] = useState('');
  const [group, setGroup] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const term = useDebounced(search.trim());
  const actions = useAuditActions();
  const logs = useAuditLogs({ search: term || undefined, action: group ? `${group}.` : undefined, page });

  const choose = (value: string | null) => {
    setGroup(value);
    setPage(1);
  };

  return (
    <Screen>
      <PageHeader title="Auditoria" subtitle="Quem fez o quê e quando. Os registos não se alteram nem se apagam." />
      <Searchbar
        placeholder="Acção, e-mail ou identificador"
        value={search}
        onChangeText={(v) => {
          setSearch(v);
          setPage(1);
        }}
      />
      <View style={styles.chips}>
        <Chip selected={group === null} showSelectedOverlay onPress={() => choose(null)}>
          Tudo
        </Chip>
        {groupsOf(actions.data ?? []).map((g) => (
          <Chip key={g} selected={group === g} showSelectedOverlay onPress={() => choose(g)}>
            {g}
          </Chip>
        ))}
      </View>
      <QueryState query={logs} loadingMessage="A carregar registos…">
        {(data) =>
          data.results.length === 0 ? (
            <EmptyState icon="shield-search" title="Sem registos" description="Nenhum registo corresponde ao filtro." />
          ) : (
            <SectionCard title="Registos" icon="shield-search" tag={data.count}>
              <View style={styles.list}>
                {data.results.map((entry) => (
                  <Entry key={entry.id} entry={entry} />
                ))}
              </View>
              <View style={styles.pager}>
                <Button compact icon="chevron-left" disabled={!data.previous} onPress={() => setPage(page - 1)}>
                  Anteriores
                </Button>
                <Text style={styles.muted}>Página {page}</Text>
                <Button compact icon="chevron-right" disabled={!data.next} onPress={() => setPage(page + 1)}>
                  Seguintes
                </Button>
              </View>
            </SectionCard>
          )
        }
      </QueryState>
    </Screen>
  );
}

const styles = StyleSheet.create({
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.xs },
  list: { gap: spacing.sm },
  entry: { gap: 2, borderBottomWidth: 1, borderBottomColor: colors.border, paddingBottom: spacing.sm },
  row: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.md },
  action: { fontWeight: '700', fontFamily: 'monospace' },
  muted: { color: colors.textMuted },
  small: { fontSize: 12, color: colors.textMuted },
  change: { fontSize: 12, fontFamily: 'monospace', paddingLeft: spacing.md },
  pager: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: spacing.md, marginTop: spacing.md },
});
