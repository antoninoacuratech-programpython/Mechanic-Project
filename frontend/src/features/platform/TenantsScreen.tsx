import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Card, IconButton, Menu, Searchbar, Text } from 'react-native-paper';

import { Button } from '@/components/Button';

import { ConfirmDialog } from '@/components/ConfirmDialog';
import { EmptyState } from '@/components/EmptyState';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { StatusChip } from '@/components/StatusChip';
import { useFeedback } from '@/contexts/FeedbackContext';
import { useDebouncedValue } from '@/hooks/useDebouncedValue';
import { colors, spacing, type StatusTone } from '@/theme/tokens';
import type { PlatformTenant, TenantStatus } from '@/types/api';
import { formatDate, formatKz } from '@/utils/format';

import { OnboardTenantDialog } from './OnboardTenantDialog';
import { usePlatformTenants, useTenantAction } from './queries';
import { type TenantDialog, TenantActionDialogs } from './TenantActionDialogs';

const TONE: Record<TenantStatus, StatusTone> = {
  EM_TESTE: 'info',
  ACTIVA: 'success',
  SUSPENSA: 'danger',
  CANCELADA: 'danger',
};

type ConfirmAction = 'suspend' | 'reactivate' | 'cancel';
const CONFIRM_TEXT: Record<ConfirmAction, { title: string; message: string; label: string }> = {
  suspend: {
    title: 'Suspender empresa',
    message: 'Todos os utilizadores da empresa perdem o acesso de imediato. Os dados são preservados.',
    label: 'Suspender',
  },
  reactivate: { title: 'Reactivar empresa', message: 'A empresa volta a ter acesso.', label: 'Reactivar' },
  cancel: {
    title: 'Cancelar assinatura',
    message: 'O acesso é bloqueado definitivamente. Os dados são preservados.',
    label: 'Cancelar assinatura',
  },
};

function subscriptionLine(tenant: PlatformTenant): string {
  const subscription = tenant.subscription;
  if (!subscription) return 'Sem assinatura';
  const plan = `${subscription.plan.name} (${formatKz(subscription.plan.monthly_price)}/mês)`;
  if (subscription.status === 'TRIAL') return `${plan} · teste até ${formatDate(subscription.trial_ends_at)}`;
  if (subscription.current_period_end) {
    return `${plan} · pago até ${formatDate(subscription.current_period_end)}`;
  }
  return `${plan} · ${subscription.status_label}`;
}

function TenantCard({
  tenant,
  onDialog,
  onConfirm,
}: {
  tenant: PlatformTenant;
  onDialog: (dialog: TenantDialog) => void;
  onConfirm: (action: ConfirmAction) => void;
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const close = (fn: () => void) => () => {
    setMenuOpen(false);
    fn();
  };
  return (
    <Card mode="outlined">
      <Card.Content style={styles.row}>
        <View style={styles.texts}>
          <Text variant="titleMedium">{tenant.trade_name}</Text>
          <Text style={styles.muted}>
            {tenant.legal_name} · NIF {tenant.nif}
          </Text>
          <Text style={styles.muted}>{subscriptionLine(tenant)}</Text>
          <StatusChip label={tenant.status_label} tone={TONE[tenant.status]} />
        </View>
        <Menu
          visible={menuOpen}
          onDismiss={() => setMenuOpen(false)}
          anchor={
            <IconButton
              icon="dots-vertical"
              accessibilityLabel={`Acções para ${tenant.trade_name}`}
              onPress={() => setMenuOpen(true)}
            />
          }
        >
          <Menu.Item
            leadingIcon="account-key-outline"
            title="Convidar Proprietário"
            onPress={close(() => onDialog('invite-owner'))}
          />
          <Menu.Item leadingIcon="cash-check" title="Registar pagamento" onPress={close(() => onDialog('activate'))} />
          <Menu.Item leadingIcon="swap-horizontal" title="Mudar de plano" onPress={close(() => onDialog('change-plan'))} />
          {tenant.status === 'SUSPENSA' ? (
            <Menu.Item leadingIcon="play-circle-outline" title="Reactivar" onPress={close(() => onConfirm('reactivate'))} />
          ) : tenant.status !== 'CANCELADA' ? (
            <Menu.Item leadingIcon="pause-circle-outline" title="Suspender" onPress={close(() => onConfirm('suspend'))} />
          ) : null}
          {tenant.status !== 'CANCELADA' ? (
            <Menu.Item leadingIcon="cancel" title="Cancelar assinatura" onPress={close(() => onConfirm('cancel'))} />
          ) : null}
        </Menu>
      </Card.Content>
    </Card>
  );
}

export function TenantsScreen() {
  const [search, setSearch] = useState('');
  const tenants = usePlatformTenants(useDebouncedValue(search));
  const action = useTenantAction();
  const { notify, notifyError } = useFeedback();
  const [onboarding, setOnboarding] = useState(false);
  const [selected, setSelected] = useState<PlatformTenant | null>(null);
  const [dialog, setDialog] = useState<TenantDialog>(null);
  const [confirm, setConfirm] = useState<ConfirmAction | null>(null);

  const runConfirm = async () => {
    if (!selected || !confirm) return;
    try {
      await action.mutateAsync({ id: selected.id, action: confirm });
      notify(`${CONFIRM_TEXT[confirm].label}: ${selected.trade_name}.`);
    } catch (error) {
      notifyError(error);
    } finally {
      setConfirm(null);
    }
  };

  return (
    <Screen>
      <PageHeader
        title="Empresas"
        subtitle="Empresas assinantes do SysMach e respectivas assinaturas."
        actions={
          <Button mode="contained" icon="domain-plus" onPress={() => setOnboarding(true)}>
            Registar empresa
          </Button>
        }
      />
      <Searchbar placeholder="Pesquisar por nome ou NIF" value={search} onChangeText={setSearch} />
      <QueryState query={tenants} loadingMessage="A carregar empresas…">
        {(page) =>
          page.results.length === 0 ? (
            <EmptyState
              icon="domain"
              title={search ? 'Nenhuma empresa encontrada' : 'Ainda não há empresas'}
              description={search ? undefined : 'Crie um plano e registe a primeira empresa.'}
            />
          ) : (
            <View style={styles.list}>
              {page.results.map((tenant) => (
                <TenantCard
                  key={tenant.id}
                  tenant={tenant}
                  onDialog={(next) => {
                    setSelected(tenant);
                    setDialog(next);
                  }}
                  onConfirm={(next) => {
                    setSelected(tenant);
                    setConfirm(next);
                  }}
                />
              ))}
            </View>
          )
        }
      </QueryState>
      <OnboardTenantDialog visible={onboarding} onDismiss={() => setOnboarding(false)} />
      <TenantActionDialogs tenant={selected} dialog={dialog} onDismiss={() => setDialog(null)} />
      <ConfirmDialog
        visible={confirm !== null}
        title={confirm ? CONFIRM_TEXT[confirm].title : ''}
        message={confirm ? `${selected?.trade_name ?? ''}: ${CONFIRM_TEXT[confirm].message}` : ''}
        confirmLabel={confirm ? CONFIRM_TEXT[confirm].label : ''}
        destructive={confirm !== 'reactivate'}
        loading={action.isPending}
        onConfirm={() => void runConfirm()}
        onDismiss={() => setConfirm(null)}
      />
    </Screen>
  );
}

const styles = StyleSheet.create({
  list: { gap: spacing.md },
  row: { flexDirection: 'row', alignItems: 'flex-start', gap: spacing.md },
  texts: { flex: 1, gap: spacing.xs },
  muted: { color: colors.textMuted },
});
