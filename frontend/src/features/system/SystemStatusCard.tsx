import { StyleSheet, View } from 'react-native';
import { Text } from 'react-native-paper';

import { Card } from '@/components/paper';
import { ErrorState } from '@/components/ErrorState';
import { LoadingState } from '@/components/LoadingState';
import { getErrorMessage } from '@/services/api/errors';
import { radius, spacing, statusColors, type StatusTone } from '@/theme/tokens';
import type { ComponentStatus } from '@/types/api';

import { useReadiness } from './useReadiness';

const LABELS = {
  api: 'API',
  database: 'Base de dados',
  redis: 'Cache e filas (Redis)',
} as const;

const STATUS_DISPLAY: Record<ComponentStatus, { tone: StatusTone; text: string }> = {
  ok: { tone: 'success', text: 'Operacional' },
  unavailable: { tone: 'danger', text: 'Indisponível' },
  not_configured: { tone: 'info', text: 'Não configurado' },
};

function StatusRow({ label, status }: { label: string; status: ComponentStatus }) {
  const { tone: toneName, text } = STATUS_DISPLAY[status];
  const tone = statusColors[toneName];
  return (
    <View style={styles.row}>
      <Text variant="bodyLarge">{label}</Text>
      <View
        style={[styles.chip, { backgroundColor: tone.background }]}
        accessibilityLabel={`${label}: ${text}`}
      >
        <Text variant="labelMedium" style={{ color: tone.text }}>
          {text}
        </Text>
      </View>
    </View>
  );
}

/** Estado real do backend, obtido de /api/health/ready/ (sem dados fictícios). */
export function SystemStatusCard() {
  const { data, error, isPending, refetch, isRefetching } = useReadiness();

  return (
    <Card mode="outlined" style={styles.card}>
      <Card.Title title="Estado do sistema" titleVariant="titleMedium" />
      <Card.Content>
        {isPending || isRefetching ? (
          <LoadingState message="A verificar o servidor…" />
        ) : error ? (
          <ErrorState message={getErrorMessage(error)} onRetry={() => void refetch()} />
        ) : data ? (
          <View style={styles.rows}>
            <StatusRow label={LABELS.api} status="ok" />
            <StatusRow label={LABELS.database} status={data.components.database} />
            <StatusRow label={LABELS.redis} status={data.components.redis} />
          </View>
        ) : null}
      </Card.Content>
    </Card>
  );
}

const styles = StyleSheet.create({
  card: { borderRadius: radius.md },
  rows: { gap: spacing.md },
  row: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  chip: { borderRadius: radius.sm, paddingHorizontal: spacing.sm, paddingVertical: spacing.xs },
});
