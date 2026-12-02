import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Card, IconButton, SegmentedButtons, Text } from 'react-native-paper';

import { Button } from '@/components/Button';

import { ConfirmDialog } from '@/components/ConfirmDialog';
import { EmptyState } from '@/components/EmptyState';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { StatusChip } from '@/components/StatusChip';
import { useAuth, usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { colors, spacing, type StatusTone } from '@/theme/tokens';
import type { Invitation, InvitationStatus, TeamMember } from '@/types/api';
import { formatDate } from '@/utils/format';

import { InviteDialog } from './InviteDialog';
import { MemberDialog } from './MemberDialog';
import { useInvitations, useMembers, useRevokeInvitation, useSetMemberActive } from './queries';

const INVITATION_LABEL: Record<InvitationStatus, string> = {
  PENDENTE: 'Pendente',
  ACEITE: 'Aceite',
  REVOGADO: 'Revogado',
  EXPIRADO: 'Expirado',
};

const INVITATION_TONE: Record<InvitationStatus, StatusTone> = {
  PENDENTE: 'warning',
  ACEITE: 'success',
  REVOGADO: 'danger',
  EXPIRADO: 'danger',
};

function MembersList({ canManage }: { canManage: boolean }) {
  const { session } = useAuth();
  const members = useMembers();
  const setActive = useSetMemberActive();
  const { notify, notifyError } = useFeedback();
  const [editing, setEditing] = useState<TeamMember | null>(null);
  const [toggling, setToggling] = useState<TeamMember | null>(null);

  const confirmToggle = async () => {
    if (!toggling) return;
    try {
      await setActive.mutateAsync({ id: toggling.id, active: !toggling.is_active });
      notify(toggling.is_active ? 'Membro desactivado: a sessão dele terminou.' : 'Membro reactivado.');
    } catch (error) {
      notifyError(error);
    } finally {
      setToggling(null);
    }
  };

  return (
    <>
      <QueryState query={members} loadingMessage="A carregar a equipa…">
        {(page) => (
          <View style={styles.list}>
            {page.results.map((member) => {
              const isSelf = member.user.id === session?.user.id;
              return (
                <Card key={member.id} mode="outlined" style={!member.is_active && styles.inactive}>
                  <Card.Content style={styles.row}>
                    <View style={styles.texts}>
                      <Text variant="titleMedium">
                        {member.user.full_name}
                        {isSelf ? ' (você)' : ''}
                      </Text>
                      <Text style={styles.muted}>{member.user.email}</Text>
                      <View style={styles.chips}>
                        <StatusChip label={member.role_label} tone="info" />
                        <StatusChip
                          label={member.all_workshops ? 'Todas as oficinas' : 'Oficinas atribuídas'}
                          tone="progress"
                        />
                        {!member.is_active ? <StatusChip label="Desactivado" tone="danger" /> : null}
                      </View>
                    </View>
                    {canManage ? (
                      <View style={styles.actions}>
                        <IconButton
                          icon="account-edit-outline"
                          accessibilityLabel={`Editar ${member.user.full_name}`}
                          onPress={() => setEditing(member)}
                        />
                        {!isSelf ? (
                          <IconButton
                            icon={member.is_active ? 'account-off-outline' : 'account-check-outline'}
                            accessibilityLabel={
                              member.is_active ? `Desactivar ${member.user.full_name}` : `Reactivar ${member.user.full_name}`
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
        )}
      </QueryState>
      <MemberDialog member={editing} onDismiss={() => setEditing(null)} />
      <ConfirmDialog
        visible={toggling !== null}
        title={toggling?.is_active ? 'Desactivar membro' : 'Reactivar membro'}
        message={
          toggling?.is_active
            ? `${toggling.user.full_name} perde o acesso de imediato. O histórico é mantido.`
            : `${toggling?.user.full_name ?? ''} volta a ter acesso (conta para o limite do plano).`
        }
        confirmLabel={toggling?.is_active ? 'Desactivar' : 'Reactivar'}
        destructive={toggling?.is_active}
        loading={setActive.isPending}
        onConfirm={() => void confirmToggle()}
        onDismiss={() => setToggling(null)}
      />
    </>
  );
}

function InvitationsList({ canManage }: { canManage: boolean }) {
  const invitations = useInvitations(true);
  const revoke = useRevokeInvitation();
  const { notify, notifyError } = useFeedback();
  const [revoking, setRevoking] = useState<Invitation | null>(null);

  const confirmRevoke = async () => {
    if (!revoking) return;
    try {
      await revoke.mutateAsync(revoking.id);
      notify('Convite revogado.');
    } catch (error) {
      notifyError(error);
    } finally {
      setRevoking(null);
    }
  };

  return (
    <>
      <QueryState query={invitations} loadingMessage="A carregar convites…">
        {(page) =>
          page.results.length === 0 ? (
            <EmptyState icon="email-outline" title="Sem convites" description="Os convites enviados aparecem aqui." />
          ) : (
            <View style={styles.list}>
              {page.results.map((invitation) => (
                <Card key={invitation.id} mode="outlined">
                  <Card.Content style={styles.row}>
                    <View style={styles.texts}>
                      <Text variant="titleMedium">{invitation.email}</Text>
                      <Text style={styles.muted}>
                        {invitation.role_label} · enviado em {formatDate(invitation.created_at)}
                        {invitation.status === 'PENDENTE' ? ` · válido até ${formatDate(invitation.expires_at)}` : ''}
                      </Text>
                      <StatusChip
                        label={INVITATION_LABEL[invitation.status]}
                        tone={INVITATION_TONE[invitation.status]}
                      />
                    </View>
                    {canManage && invitation.status === 'PENDENTE' ? (
                      <Button onPress={() => setRevoking(invitation)}>Revogar</Button>
                    ) : null}
                  </Card.Content>
                </Card>
              ))}
            </View>
          )
        }
      </QueryState>
      <ConfirmDialog
        visible={revoking !== null}
        title="Revogar convite"
        message={`O endereço enviado a ${revoking?.email ?? ''} deixa de funcionar.`}
        confirmLabel="Revogar"
        destructive
        loading={revoke.isPending}
        onConfirm={() => void confirmRevoke()}
        onDismiss={() => setRevoking(null)}
      />
    </>
  );
}

export function TeamScreen() {
  const canManage = usePermission('users.manage');
  const [tab, setTab] = useState<'members' | 'invitations'>('members');
  const [inviting, setInviting] = useState(false);

  return (
    <Screen>
      <PageHeader
        title="Equipa"
        subtitle="Utilizadores da empresa, perfis e oficinas a que têm acesso."
        actions={
          canManage ? (
            <Button mode="contained" icon="account-plus-outline" onPress={() => setInviting(true)}>
              Convidar
            </Button>
          ) : null
        }
      />
      <SegmentedButtons
        value={tab}
        onValueChange={(value) => setTab(value as typeof tab)}
        buttons={[
          { value: 'members', label: 'Membros', icon: 'account-group-outline' },
          { value: 'invitations', label: 'Convites', icon: 'email-outline' },
        ]}
      />
      {tab === 'members' ? <MembersList canManage={canManage} /> : <InvitationsList canManage={canManage} />}
      <InviteDialog visible={inviting} onDismiss={() => setInviting(false)} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  list: { gap: spacing.md },
  inactive: { opacity: 0.7 },
  row: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  texts: { flex: 1, gap: spacing.xs },
  muted: { color: colors.textMuted },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  actions: { flexDirection: 'row' },
});
