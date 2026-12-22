import { useState } from 'react';
import { StyleSheet, useWindowDimensions, View } from 'react-native';
import { Text } from 'react-native-paper';

import { Avatar } from '@/components/Avatar';
import { Button } from '@/components/Button';
import { ConfirmDialog } from '@/components/ConfirmDialog';
import { Cell, type Column, DataTable } from '@/components/DataTable';
import { EmptyState } from '@/components/EmptyState';
import { IconButton } from '@/components/IconButton';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { Searchbar } from '@/components/Searchbar';
import { SectionCard } from '@/components/SectionCard';
import { StatusChip } from '@/components/StatusChip';
import { ADMIN_ONLY_ROLES, assignableRoles, ROLES } from '@/constants/roles';
import { useAuth, usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { colors, layout, spacing } from '@/theme/tokens';
import type { TeamMember } from '@/types/api';
import { formatDate, formatDateTime } from '@/utils/format';

import { MemberDialog } from './MemberDialog';
import { RolePanel, type RoleFilter } from './RolePanel';
import { useMembers, useSetMemberActive } from './queries';

/** Procura no nome, e-mail e telefone, sem distinguir maiúsculas nem acentos. */
const plain = (text: string) => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

const ROLE_ORDER = ROLES.map((role) => role.value);

export function TeamScreen() {
  const { session } = useAuth();
  const canManage = usePermission('users.manage');
  const [filter, setFilter] = useState<RoleFilter>('ALL');
  const [search, setSearch] = useState('');
  const { width } = useWindowDimensions();
  const compact = width < 1200;
  const members = useMembers();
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
      title: 'Utilizador',
      flex: 3.4,
      minWidth: 270,
      render: (member) => (
        <View style={styles.person}>
          <Avatar name={member.full_name} muted={!member.is_active} />
          <View style={styles.personText}>
            <Cell strong sub={[member.email, member.phone].filter(Boolean).join(' · ')}>
              {member.full_name}
              {isSelf(member) ? ' (você)' : ''}
            </Cell>
          </View>
        </View>
      ),
    },
    // Com um perfil escolhido, a coluna repetia o mesmo valor em todas as linhas.
    ...(filter === 'ALL'
      ? [{ key: 'role', title: 'Perfil', flex: 1.2, minWidth: 130, render: (member: TeamMember) => <Cell>{member.role_label}</Cell> }]
      : []),
    {
      key: 'last_login',
      title: 'Último acesso',
      minWidth: 115,
      render: (member) =>
        member.last_login ? (
          <Cell sub={formatDateTime(member.last_login).split(' ')[1]}>{formatDate(member.last_login)}</Cell>
        ) : (
          <Cell>Nunca entrou</Cell>
        ),
    },
    {
      key: 'status',
      title: 'Estado',
      minWidth: 105,
      render: (member) => (
        <StatusChip label={member.is_active ? 'Activo' : 'Inactivo'} tone={member.is_active ? 'success' : 'danger'} />
      ),
    },
  ];
  if (canManage) {
    columns.push({
      key: 'actions',
      title: '',
      flex: 0.7,
      minWidth: 100,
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
        subtitle="Quem entra no sistema e com que perfil."
        actions={
          canManage ? (
            <Button mode="contained" icon="account-plus-outline" onPress={() => setDialog({ member: null })}>
              Novo utilizador
            </Button>
          ) : null
        }
      />
      <QueryState query={members} loadingMessage="A carregar utilizadores…">
        {(page) => {
          const counts: Record<string, number> = { ALL: page.results.length };
          for (const member of page.results) counts[member.role] = (counts[member.role] ?? 0) + 1;
          const term = plain(search.trim());
          const rows = page.results
            .filter((m) => filter === 'ALL' || m.role === filter)
            .filter((m) => !term || plain(`${m.full_name} ${m.email} ${m.phone}`).includes(term))
            .sort((a, b) => ROLE_ORDER.indexOf(a.role) - ROLE_ORDER.indexOf(b.role) || a.full_name.localeCompare(b.full_name, 'pt'));
          const role = ROLES.find((item) => item.value === filter);
          return (
            <View style={[styles.layout, compact && styles.layoutCompact]}>
              <RolePanel value={filter} onChange={setFilter} counts={counts} compact={compact} />
              <View style={[styles.main, compact && styles.mainCompact]}>
                <Searchbar placeholder="Nome, e-mail ou telefone" value={search} onChangeText={setSearch} />
                <SectionCard title={role?.plural ?? 'Todos os utilizadores'} icon="users-gear" tag={rows.length} flush>
                  {role ? <Text style={styles.description}>{role.description}</Text> : null}
                  {rows.length === 0 ? (
                    <EmptyState
                      icon="account-group-outline"
                      title={term ? 'Nenhum resultado' : 'Ninguém com este perfil'}
                      description={term ? 'Tente outro nome, e-mail ou telefone.' : 'Crie o acesso com «Novo utilizador».'}
                    />
                  ) : (
                    <DataTable rows={rows} rowKey={(member) => member.id} columns={columns} />
                  )}
                </SectionCard>
              </View>
            </View>
          );
        }}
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
  layout: { flexDirection: 'row', alignItems: 'flex-start', gap: layout.cardGap },
  layoutCompact: { flexDirection: 'column', alignItems: 'stretch', gap: spacing.md },
  main: { flex: 1, minWidth: 0, gap: spacing.lg },
  // Em coluna, `flex: 1` prendia a altura à do ecrã.
  mainCompact: { flex: undefined, gap: spacing.lg },
  person: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  personText: { flex: 1, minWidth: 0 },
  description: { fontSize: 13, color: colors.textMuted, paddingHorizontal: 20, paddingVertical: spacing.md },
  actions: { flexDirection: 'row' },
  action: { margin: 0 },
});
