import { useRouter } from 'expo-router';
import { useMemo, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Portal, Text } from 'react-native-paper';

import { SegmentedButtons } from '@/components/SegmentedButtons';
import { Chip, Dialog, TextInput } from '@/components/paper';
import { Button } from '@/components/Button';
import { IconButton } from '@/components/IconButton';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { SectionCard } from '@/components/SectionCard';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { NewDiagnosticDialog } from '@/features/diagnostics/NewDiagnosticDialog';
import { useMechanics } from '@/features/mechanics/queries';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import type { Appointment, AppointmentStatus } from '@/types/api';
import {
  type CalendarView,
  formatRangeTitle,
  formatTime,
  groupByDay,
  rangeFor,
  shift,
} from '@/utils/calendar';

import { AgendaList } from './AgendaList';
import { AppointmentFormDialog } from './AppointmentFormDialog';
import { useAppointments, useTransitionAppointment } from './queries';

const ACTION_LABEL: Record<AppointmentStatus, string> = {
  AGENDADO: 'Agendado',
  CONFIRMADO: 'Confirmar',
  EM_ATENDIMENTO: 'Iniciar atendimento',
  CONCLUIDO: 'Concluir',
  CANCELADO: 'Cancelar',
  NAO_COMPARECEU: 'Não compareceu',
};

function AppointmentActions({
  appointment,
  onEdit,
  onAction,
  onDiagnose,
}: {
  appointment: Appointment;
  onEdit?: () => void;
  onAction?: (to: AppointmentStatus) => void;
  onDiagnose: () => void;
}) {
  const router = useRouter();
  const canCancel = usePermission('appointments.cancel');
  const canDiagnose = usePermission('diagnostics.manage');
  const canSeeDiagnostic = usePermission('diagnostics.view');
  const diagnosable = ['AGENDADO', 'CONFIRMADO', 'EM_ATENDIMENTO'].includes(appointment.status);
  const actions = onAction
    ? appointment.allowed_transitions.filter((to) => to !== 'CANCELADO' || canCancel)
    : [];
  return (
    <View style={styles.actions}>
      {appointment.diagnostic_id && canSeeDiagnostic ? (
        <Chip compact icon="clipboard-pulse-outline" onPress={() => router.push(`/diagnostics/${appointment.diagnostic_id}`)}>
          Ver diagnóstico
        </Chip>
      ) : null}
      {!appointment.diagnostic_id && diagnosable && canDiagnose ? (
        <Chip compact icon="clipboard-plus-outline" mode="outlined" onPress={onDiagnose}>
          Abrir diagnóstico
        </Chip>
      ) : null}
      {actions.map((to) => (
        <Chip key={to} compact mode="outlined" onPress={() => onAction?.(to)}>
          {ACTION_LABEL[to]}
        </Chip>
      ))}
      {onEdit && ['AGENDADO', 'CONFIRMADO'].includes(appointment.status) ? (
        <IconButton icon="pencil-outline" size={18} style={styles.edit} accessibilityLabel={`Editar agendamento ${appointment.vehicle.plate}`} onPress={onEdit} />
      ) : null}
    </View>
  );
}

export function AgendaScreen() {
  const canManage = usePermission('appointments.manage');
  const [view, setView] = useState<CalendarView>('week');
  const [anchor, setAnchor] = useState(() => new Date());
  const [mechanic, setMechanic] = useState<string | null>(null);
  const [showClosed, setShowClosed] = useState(true);
  const range = useMemo(() => rangeFor(view, anchor), [view, anchor]);
  const appointments = useAppointments({
    start_from: range.from.toISOString(),
    start_to: range.to.toISOString(),
    mechanic: mechanic ?? undefined,
    status: showClosed ? undefined : 'AGENDADO,CONFIRMADO,EM_ATENDIMENTO',
  });
  const mechanics = useMechanics({ is_active: true });
  const transition = useTransitionAppointment();
  const { notify, notifyError } = useFeedback();
  const [creating, setCreating] = useState(false);
  /** Dia escolhido no botão "Marcar" da lista. */
  const [creatingOn, setCreatingOn] = useState<Date | null>(null);
  const [editing, setEditing] = useState<Appointment | null>(null);
  const [cancelling, setCancelling] = useState<Appointment | null>(null);
  const [diagnosing, setDiagnosing] = useState<Appointment | null>(null);
  const [reason, setReason] = useState('');
  const [cancelError, setCancelError] = useState<string | null>(null);

  const act = async (appointment: Appointment, to: AppointmentStatus) => {
    if (to === 'CANCELADO') {
      setReason('');
      setCancelError(null);
      setCancelling(appointment);
      return;
    }
    try {
      await transition.mutateAsync({ id: appointment.id, to });
      notify(`${appointment.vehicle.plate}: ${ACTION_LABEL[to].toLowerCase()}.`);
    } catch (error) {
      notifyError(error);
    }
  };

  const confirmCancel = async () => {
    if (!cancelling) return;
    try {
      await transition.mutateAsync({ id: cancelling.id, to: 'CANCELADO', reason });
      notify('Agendamento cancelado.');
      setCancelling(null);
    } catch (error) {
      setCancelError(getErrorMessage(error));
    }
  };

  return (
    <Screen>
      <PageHeader
        title="Agenda"
        subtitle="Agendamentos por dia, semana ou mês."
        actions={
          canManage ? (
            <Button mode="contained" icon="calendar-plus" onPress={() => setCreating(true)}>
              Novo agendamento
            </Button>
          ) : null
        }
      />
      <View style={styles.toolbar}>
        <SegmentedButtons
          value={view}
          onValueChange={(v) => setView(v as CalendarView)}
          buttons={[
            { value: 'day', label: 'Dia' },
            { value: 'week', label: 'Semana' },
            { value: 'month', label: 'Mês' },
          ]}
        />
        <View style={styles.nav}>
          <IconButton icon="chevron-left" accessibilityLabel="Anterior" onPress={() => setAnchor(shift(view, anchor, -1))} />
          <Button onPress={() => setAnchor(new Date())}>Hoje</Button>
          <IconButton icon="chevron-right" accessibilityLabel="Seguinte" onPress={() => setAnchor(shift(view, anchor, 1))} />
          <Text variant="titleMedium">{formatRangeTitle(view, anchor)}</Text>
        </View>
      </View>
      <View style={styles.chips}>
        {(mechanics.data?.results ?? []).map((m) => (
          <Chip key={m.id} icon="account-wrench" compact selected={mechanic === m.id} showSelectedOverlay onPress={() => setMechanic(mechanic === m.id ? null : m.id)}>
            {m.full_name}
          </Chip>
        ))}
        <Chip compact icon={showClosed ? 'eye-outline' : 'eye-off-outline'} onPress={() => setShowClosed(!showClosed)}>
          {showClosed ? 'A mostrar concluídos/cancelados' : 'Só em aberto'}
        </Chip>
      </View>
      <QueryState query={appointments} loadingMessage="A carregar agenda…">
        {(page) => {
          // Semana e dia mostram todos os dias; o mês só os dias com agendamentos.
          const groups = groupByDay(page.results, view === 'month' ? undefined : range);
          if (groups.length === 0) {
            return <Text style={styles.muted}>Sem agendamentos neste mês.</Text>;
          }
          return (
            <SectionCard title={formatRangeTitle(view, anchor)} icon="calendar-days" tag={page.results.length} flush>
              <AgendaList
                days={groups}
                onAdd={canManage ? setCreatingOn : undefined}
                renderActions={(a) => (
                  <AppointmentActions
                    appointment={a}
                    onEdit={canManage ? () => setEditing(a) : undefined}
                    onAction={canManage ? (to) => void act(a, to) : undefined}
                    onDiagnose={() => setDiagnosing(a)}
                  />
                )}
              />
            </SectionCard>
          );
        }}
      </QueryState>
      <AppointmentFormDialog
        visible={creating || creatingOn !== null || editing !== null}
        appointment={editing}
        defaultDate={creatingOn ?? (view === 'day' ? anchor : undefined)}
        onDismiss={() => {
          setCreating(false);
          setCreatingOn(null);
          setEditing(null);
        }}
      />
      <NewDiagnosticDialog visible={diagnosing !== null} appointment={diagnosing} onDismiss={() => setDiagnosing(null)} />
      <Portal>
        <Dialog visible={cancelling !== null} onDismiss={() => setCancelling(null)} style={styles.cancelDialog}>
          <Dialog.Title>Cancelar agendamento</Dialog.Title>
          <Dialog.Content style={styles.cancelContent}>
            <Text>
              {cancelling?.vehicle.plate} · {cancelling ? formatTime(new Date(cancelling.start_at)) : ''}
            </Text>
            <TextInput mode="outlined" label="Motivo" value={reason} onChangeText={setReason} />
            {cancelError ? <Text style={styles.error}>{cancelError}</Text> : null}
          </Dialog.Content>
          <Dialog.Actions>
            <Button onPress={() => setCancelling(null)}>Voltar</Button>
            <Button mode="contained" buttonColor={colors.error} disabled={!reason.trim() || transition.isPending} loading={transition.isPending} onPress={() => void confirmCancel()}>
              Cancelar agendamento
            </Button>
          </Dialog.Actions>
        </Dialog>
      </Portal>
    </Screen>
  );
}

const styles = StyleSheet.create({
  toolbar: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.md },
  nav: { flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap' },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
  actions: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.xs, alignItems: 'center' },
  edit: { margin: 0 },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
  cancelDialog: { maxWidth: 480, width: '92%', alignSelf: 'center' },
  cancelContent: { gap: spacing.sm },
});
