import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Chip } from 'react-native-paper';

import { Button } from '@/components/Button';
import { ConfirmDialog } from '@/components/ConfirmDialog';
import { Cell, type Column, DataTable } from '@/components/DataTable';
import { EmptyState } from '@/components/EmptyState';
import { IconButton } from '@/components/IconButton';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { SectionCard } from '@/components/SectionCard';
import { StatusChip } from '@/components/StatusChip';
import { ADMIN_ONLY_ROLES, assignableRoles, ROLES } from '@/constants/roles';
import { useAuth, usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { spacing } from '@/theme/tokens';
import type { Role, TeamMember } from '@/types/api';
import { formatDateTime } from '@/utils/format';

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

  const isSelf = (member: TeamMember) => member.id === session?.user.id;
  const isEditable = (member: TeamMember) =>
    canManage && (session?.role === 'ADMIN' || !ADMIN_ONLY_ROLES.includes(member.role));

  const columns: Column<TeamMember>[] = [
    {
      key: 'name',
      title: 'Nome',
      flex: 1.3,
      minWidth: 170,
      render: (member) => (
        <Cell strong>
          {member.full_name}
          {isSelf(member) ? ' (você)' : ''}
        </Cell>
      ),
    },
    { key: 'email', title: 'E-mail', flex: 1.9, minWidth: 260, render: (member) => <Cell>{member.email}</Cell> },
    { key: 'phone', title: 'Telefone', flex: 0.8, minWidth: 120, render: (member) => <Cell>{member.phone || '—'}</Cell> },
    { key: 'role', title: 'Perfil', minWidth: 140, render: (member) => <StatusChip label={member.role_label} tone="info" /> },
    {
      key: 'status',
      title: 'Estado',
      minWidth: 120,
      render: (member) => (
        <StatusChip label={member.is_active ? 'Activo' : 'Desactivado'} tone={member.is_active ? 'success' : 'danger'} />
      ),
    },
    {
      key: 'last_login',
      title: 'Último acesso',
      minWidth: 140,
      render: (member) => <Cell>{member.last_login ? formatDateTime(member.last_login) : 'Nunca entrou'}</Cell>,
    },
  ];
  if (canManage) {
    columns.push({
      key: 'actions',
      title: 'Acções',
      flex: 0.7,
      minWidth: 110,
      align: 'right',
      render: (member) =>
        isEditable(member) ? (
          <View style={styles.actions}>
            <IconButton
              icon="account-edit-outline"
              size={18}
              style={styles.action}
              accessibilityLabel={`Editar ${member.full_name}`}
              onPress={() => setDialog({ member })}
            />
            {!isSelf(member) ? (
              <IconButton
                icon={member.is_active ? 'account-off-outline' : 'account-check-outline'}
                size={18}
                style={styles.action}
                accessibilityLabel={member.is_active ? `Desactivar ${member.full_name}` : `Reactivar ${member.full_name}`}
                onPress={() => setToggling(member)}
              />
            ) : null}
          </View>
        ) : null,
    });
  }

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
            <SectionCard
              title={filter === 'ALL' ? 'Utilizadores' : ROLES.find((role) => role.value === filter)?.plural ?? ''}
              icon="users-gear"
              tag={page.count}
              flush
            >
              <DataTable rows={page.results} rowKey={(member) => member.id} columns={columns} total={page.count} />
            </SectionCard>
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
  filters: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  actions: { flexDirection: 'row' },
  action: { margin: 0 },
});
