import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Card, Chip, Text } from 'react-native-paper';

import { Button } from '@/components/Button';
import { ConfirmDialog } from '@/components/ConfirmDialog';
import { EmptyState } from '@/components/EmptyState';
import { IconButton } from '@/components/IconButton';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { StatusChip } from '@/components/StatusChip';
import { ADMIN_ONLY_ROLES, assignableRoles, ROLES } from '@/constants/roles';
import { useAuth, usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { colors, spacing } from '@/theme/tokens';
import type { Role, TeamMember } from '@/types/api';

import { MemberDialog } from './MemberDialog';
import { useMembers, useSetMemberActive } from './queries';

type Filter = 'ALL' | Role;

const FILTERS: { value: Filter; label: string }[] = [
  { value: 'ALL', label: 'Todos' },
  ...ROLES.map((role) => ({ value: role.value, label: role.plural })),
];

export function TeamScreen() {
  const { session } = useAuth();
  const canManage = usePermission('users.manage');
  const [filter, setFilter] = useState<Filter>('ALL');
  const members = useMembers(filter === 'ALL' ? undefined : filter);
  const setActive = useSetMemberActive();
  const { notify, notifyError } = useFeedback();
  const [dialog, setDialog] = useState<{ member: TeamMember | null } | null>(null);
  const [toggling, setToggling] = useState<TeamMember | null>(null);

  const confirmToggle = async () => {
    if (!toggling) return;
    try {
      await setActive.mutateAsync({ id: toggling.id, active: !toggling.is_active });
      notify(toggling.is_active ? 'Utilizador desactivado: a sessão terminou.' : 'Utilizador reactivado.');
    } catch (error) {
      notifyError(error);
    } finally {
      setToggling(null);
    }
  };

  return (
    <Screen>
      <PageHeader
        title="Utilizadores"
        subtitle="Quem tem acesso ao sistema: administradores, recepcionistas e mecânicos."
        actions={
          canManage ? (
            <Button mode="contained" icon="account-plus-outline" onPress={() => setDialog({ member: null })}>
              Novo utilizador
            </Button>
          ) : null
        }
      />
      <View style={styles.filters}>
        {FILTERS.map((item) => (
          <Chip key={item.value} selected={filter === item.value} showSelectedOverlay onPress={() => setFilter(item.value)}>
            {item.label}
          </Chip>
        ))}
      </View>
      <QueryState query={members} loadingMessage="A carregar utilizadores…">
        {(page) =>
          page.results.length === 0 ? (
            <EmptyState
              icon="account-group-outline"
              title="Sem utilizadores"
              description="Crie o acesso da equipa com «Novo utilizador»."
            />
          ) : (
            <View style={styles.list}>
              {page.results.map((member) => {
                const isSelf = member.id === session?.user.id;
                const editable = canManage && (session?.role === 'ADMIN' || !ADMIN_ONLY_ROLES.includes(member.role));
                return (
                  <Card key={member.id} mode="outlined" style={!member.is_active && styles.inactive}>
                    <Card.Content style={styles.row}>
                      <View style={styles.texts}>
                        <Text variant="titleMedium">
                          {member.full_name}
                          {isSelf ? ' (você)' : ''}
                        </Text>
                        <Text style={styles.muted}>
                          {member.email}
                          {member.phone ? ` · ${member.phone}` : ''}
                        </Text>
                        <View style={styles.chips}>
                          <StatusChip label={member.role_label} tone="info" />
                          {!member.is_active ? <StatusChip label="Desactivado" tone="danger" /> : null}
                        </View>
                      </View>
                      {editable ? (
                        <View style={styles.actions}>
                          <IconButton
                            icon="account-edit-outline"
                            accessibilityLabel={`Editar ${member.full_name}`}
                            onPress={() => setDialog({ member })}
                          />
                          {!isSelf ? (
                            <IconButton
                              icon={member.is_active ? 'account-off-outline' : 'account-check-outline'}
                              accessibilityLabel={
                                member.is_active ? `Desactivar ${member.full_name}` : `Reactivar ${member.full_name}`
                              }
                              onPress={() => setToggling(member)}
                            />
                          ) : null}
                        </View>
                      ) : null}
                    </Card.Content>
                  </Card>
                );
              })}
            </View>
          )
        }
      </QueryState>
      <MemberDialog
        visible={dialog !== null}
        member={dialog?.member ?? null}
        defaultRole={filter === 'ALL' || !assignableRoles(session?.role).includes(filter) ? 'RECEPTIONIST' : filter}
        onDismiss={() => setDialog(null)}
      />
      <ConfirmDialog
        visible={toggling !== null}
        title={toggling?.is_active ? 'Desactivar utilizador' : 'Reactivar utilizador'}
        message={
          toggling?.is_active
            ? `${toggling.full_name} perde o acesso de imediato. O histórico é mantido.`
            : `${toggling?.full_name ?? ''} volta a ter acesso.`
        }
        confirmLabel={toggling?.is_active ? 'Desactivar' : 'Reactivar'}
        destructive={toggling?.is_active}
        loading={setActive.isPending}
        onConfirm={() => void confirmToggle()}
        onDismiss={() => setToggling(null)}
      />
    </Screen>
  );
}

const styles = StyleSheet.create({
  list: { gap: spacing.md },
  filters: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  inactive: { opacity: 0.7 },
  row: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  texts: { flex: 1, gap: spacing.xs },
  muted: { color: colors.textMuted },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  actions: { flexDirection: 'row' },
});
