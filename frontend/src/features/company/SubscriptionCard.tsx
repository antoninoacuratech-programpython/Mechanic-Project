import { StyleSheet, View } from 'react-native';
import { Card, ProgressBar, Text } from 'react-native-paper';

import { StatusChip } from '@/components/StatusChip';
import type { StatusTone } from '@/theme/tokens';
import { colors, spacing } from '@/theme/tokens';
import type { SubscriptionStatus, SubscriptionWithUsage } from '@/types/api';
import { formatDate, formatKz, formatLimit } from '@/utils/format';

const TONE: Record<SubscriptionStatus, StatusTone> = {
  TRIAL: 'info',
  ACTIVE: 'success',
  PAST_DUE: 'warning',
  SUSPENDED: 'danger',
  CANCELLED: 'danger',
};

function UsageRow({ label, used, maximum }: { label: string; used: number; maximum: number | null }) {
  return (
    <View style={styles.usage}>
      <View style={styles.usageTexts}>
        <Text variant="bodyMedium">{label}</Text>
        <Text variant="bodyMedium" style={styles.muted}>
          {formatLimit(used, maximum)}
        </Text>
      </View>
      {maximum !== null ? (
        <ProgressBar
          progress={maximum ? Math.min(used / maximum, 1) : 1}
          color={used >= (maximum ?? 0) ? colors.error : colors.orange500}
        />
      ) : null}
    </View>
  );
}

/** Plano, estado e utilização face aos limites (dados reais de /tenant/subscription/). */
export function SubscriptionCard({ subscription }: { subscription: SubscriptionWithUsage }) {
  const { plan, usage } = subscription;
  return (
    <Card mode="outlined">
      <Card.Title
        title={`Plano ${plan.name}`}
        subtitle={`${formatKz(plan.monthly_price)} / mês`}
        right={() => (
          <View style={styles.chip}>
            <StatusChip label={subscription.status_label} tone={TONE[subscription.status]} />
          </View>
        )}
      />
      <Card.Content style={styles.content}>
        {subscription.status === 'TRIAL' ? (
          <Text style={styles.muted}>Período de teste até {formatDate(subscription.trial_ends_at)}.</Text>
        ) : subscription.current_period_end ? (
          <Text style={styles.muted}>Período pago até {formatDate(subscription.current_period_end)}.</Text>
        ) : null}
        <UsageRow label="Oficinas activas" used={usage.max_workshops} maximum={plan.max_workshops} />
        <UsageRow label="Utilizadores da equipa" used={usage.max_users} maximum={plan.max_users} />
      </Card.Content>
    </Card>
  );
}

const styles = StyleSheet.create({
  content: { gap: spacing.md },
  chip: { paddingRight: spacing.lg },
  usage: { gap: spacing.xs },
  usageTexts: { flexDirection: 'row', justifyContent: 'space-between' },
  muted: { color: colors.textMuted },
});
