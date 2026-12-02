import { StyleSheet, View } from 'react-native';
import { Card, Text } from 'react-native-paper';

import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { useAuth, usePermission } from '@/contexts/AuthContext';
import { useCompanySubscription } from '@/features/company/queries';
import { SubscriptionCard } from '@/features/company/SubscriptionCard';
import { SystemStatusCard } from '@/features/system/SystemStatusCard';
import { colors, spacing } from '@/theme/tokens';

/**
 * Início da empresa. Só dados reais: os indicadores operacionais e financeiros
 * (dashboard, RF-DSH) chegam na Fase 5, quando existirem OS e pagamentos.
 */
export function HomeScreen() {
  const { session } = useAuth();
  const canSeeSubscription = usePermission('subscription.view');
  const subscription = useCompanySubscription(canSeeSubscription);
  const membership = session!.active_membership!;

  return (
    <Screen>
      <PageHeader
        title={`Olá, ${session!.user.first_name || session!.user.full_name}`}
        subtitle={`${membership.tenant.trade_name} · ${membership.role_label}`}
      />
      <Card mode="outlined">
        <Card.Content style={styles.notice}>
          <Text variant="titleMedium">Indicadores da oficina</Text>
          <Text style={styles.muted}>
            Serviços, ordens, receitas e despesas aparecem aqui quando os módulos de operação
            (Fase 3), financeiro (Fase 4) e dashboard (Fase 5) estiverem disponíveis.
          </Text>
        </Card.Content>
      </Card>
      <View style={styles.grid}>
        {canSeeSubscription ? (
          <View style={styles.cell}>
            <QueryState query={subscription} loadingMessage="A carregar a assinatura…">
              {(data) => <SubscriptionCard subscription={data} />}
            </QueryState>
          </View>
        ) : null}
        <View style={styles.cell}>
          <SystemStatusCard />
        </View>
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  notice: { gap: spacing.xs },
  muted: { color: colors.textMuted },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.lg },
  cell: { flexGrow: 1, flexBasis: 320 },
});
