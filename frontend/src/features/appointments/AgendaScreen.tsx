import { useRouter } from 'expo-router';
import { useMemo, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Card, Chip, Dialog, IconButton, Portal, SegmentedButtons, Text, TextInput } from 'react-native-paper';

import { Button } from '@/components/Button';

import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { NewDiagnosticDialog } from '@/features/diagnostics/NewDiagnosticDialog';
import { useMechanics } from '@/features/mechanics/queries';
import { useWorkshops } from '@/features/workshops/queries';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing, type StatusTone } from '@/theme/tokens';
import type { Appointment, AppointmentStatus } from '@/types/api';
import {
  type CalendarView,
  dayKey,
  formatDayLabel,
  formatRangeTitle,
  formatTime,
  groupByDay,
  rangeFor,
  shift,
} from '@/utils/calendar';

import { AppointmentFormDialog } from './AppointmentFormDialog';
import { useAppointments, useTransitionAppointment } from './queries';

export const STATUS_TONE: Record<AppointmentStatus, StatusTone> = {
  AGENDADO: 'info',
  CONFIRMADO: 'progress',
  EM_ATENDIMENTO: 'warning',
  CONCLUIDO: 'success',
  CANCELADO: 'danger',
  NAO_COMPARECEU: 'danger',
};

const ACTION_LABEL: Record<AppointmentStatus, string> = {
  AGENDADO: 'Agendado',
  CONFIRMADO: 'Confirmar',
  EM_ATENDIMENTO: 'Iniciar atendimento',
  CONCLUIDO: 'Concluir',
  CANCELADO: 'Cancelar',
  NAO_COMPARECEU: 'Não compareceu',
};

function AppointmentCard({
  appointment,
  onEdit,
  onAction,
  onDiagnose,
}: {
  appointment: Appointment;
  onEdit?: () => void;
  onAction?: (to: AppointmentStatus) => void;
  onDiagnose?: () => void;
}) {
  const router = useRouter();
  const canCancel = usePermission('appointments.cancel');
  const canDiagnose = usePermission('diagnostics.manage');
  const canSeeDiagnostic = usePermission('diagnostics.view');
  const diagnosable = ['AGENDADO', 'CONFIRMADO', 'EM_ATENDIMENTO'].includes(appointment.status);
  const start = new Date(appointment.start_at);
  const end = new Date(appointment.end_at);
  const closed = appointment.allowed_transitions.length === 0;
  const actions = onAction
    ? appointment.allowed_transitions.filter((to) => to !== 'CANCELADO' || canCancel)
    : [];
  return (
    <Card mode="outlined" style={closed && styles.closed}>
      <Card.Content style={styles.cardContent}>
        <View style={styles.time}>
          <Text variant="titleMedium">{formatTime(start)}</Text>
          <Text style={styles.muted}>{formatTime(end)}</Text>
        </View>
        <View style={styles.texts}>
          <Text variant="titleMedium">
            {appointment.vehicle.plate} · {appointment.service}
          </Text>
          <Text style={styles.muted}>
            {appointment.customer.name}
            {appointment.customer.phone ? ` · ${appointment.customer.phone}` : ''}
            {' · '}
            {appointment.assigned_mechanic?.full_name ?? 'responsável por atribuir'}
          </Text>
          {appointment.cancel_reason ? <Text style={styles.muted}>Motivo: {appointment.cancel_reason}</Text> : null}
          {appointment.notes ? <Text style={styles.muted}>Obs.: {appointment.notes}</Text> : null}
          <View style={styles.chips}>
            <StatusChip label={appointment.status_label} tone={STATUS_TONE[appointment.status]} />
            {appointment.diagnostic_id && canSeeDiagnostic ? (
              <Chip compact icon="clipboard-pulse-outline" onPress={() => router.push(`/diagnostics/${appointment.diagnostic_id}`)}>
                Ver diagnóstico
              </Chip>
            ) : null}
            {!appointment.diagnostic_id && diagnosable && canDiagnose && onDiagnose ? (
              <Chip compact icon="clipboard-plus-outline" mode="outlined" onPress={onDiagnose}>
                Abrir diagnóstico
              </Chip>
            ) : null}
            {actions.map((to) => (
              <Chip key={to} compact mode="outlined" onPress={() => onAction?.(to)}>
                {ACTION_LABEL[to]}
              </Chip>
            ))}
          </View>
        </View>
        {onEdit && ['AGENDADO', 'CONFIRMADO'].includes(appointment.status) ? (
          <IconButton icon="pencil-outline" accessibilityLabel={`Editar agendamento ${appointment.vehicle.plate}`} onPress={onEdit} />
        ) : null}
      </Card.Content>
    </Card>
  );
}

export function AgendaScreen() {
  const canManage = usePermission('appointments.manage');
  const [view, setView] = useState<CalendarView>('week');
  const [anchor, setAnchor] = useState(() => new Date());
  const [workshop, setWorkshop] = useState<string | null>(null);
  const [mechanic, setMechanic] = useState<string | null>(null);
  const [showClosed, setShowClosed] = useState(true);
  const range = useMemo(() => rangeFor(view, anchor), [view, anchor]);
  const appointments = useAppointments({
    start_from: range.from.toISOString(),
    start_to: range.to.toISOString(),
    workshop: workshop ?? undefined,
    mechanic: mechanic ?? undefined,
    status: showClosed ? undefined : 'AGENDADO,CONFIRMADO,EM_ATENDIMENTO',
  });
  const workshops = useWorkshops('');
  const mechanics = useMechanics({ workshop: workshop ?? undefined, is_active: true });
  const transition = useTransitionAppointment();
  const { notify, notifyError } = useFeedback();
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState<Appointment | null>(null);
  const [cancelling, setCancelling] = useState<Appointment | null>(null);
  const [diagnosing, setDiagnosing] = useState<Appointment | null>(null);
  const [reason, setReason] = useState('');
  const [cancelError, setCancelError] = useState<string | null>(null);
  const today = dayKey(new Date());
  const activeWorkshops = (workshops.data?.results ?? []).filter((w) => w.is_active);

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
          style={styles.views}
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
        {activeWorkshops.length > 1
          ? activeWorkshops.map((w) => (
              <Chip
                key={w.id}
                icon="garage"
                compact
                selected={workshop === w.id}
                showSelectedOverlay
                onPress={() => {
                  setWorkshop(workshop === w.id ? null : w.id);
                  setMechanic(null);
                }}
              >
                {w.name}
              </Chip>
            ))
          : null}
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
            <View style={styles.days}>
              {groups.map((group) => (
                <View key={group.key} style={styles.day}>
                  <View style={styles.dayHeader}>
                    <Text variant="titleSmall" style={group.key === today && styles.today}>
                      {formatDayLabel(group.date)}
                      {group.key === today ? ' · hoje' : ''}
                    </Text>
                    <Text style={styles.muted}>
                      {group.items.length === 0 ? 'Sem agendamentos' : `${group.items.length} agendamento(s)`}
                    </Text>
                  </View>
                  {group.items.map((a) => (
                    <AppointmentCard
                      key={a.id}
                      appointment={a}
                      onEdit={canManage ? () => setEditing(a) : undefined}
                      onAction={canManage ? (to) => void act(a, to) : undefined}
                      onDiagnose={() => setDiagnosing(a)}
                    />
                  ))}
                </View>
              ))}
            </View>
          );
        }}
      </QueryState>
      <AppointmentFormDialog
        visible={creating || editing !== null}
        appointment={editing}
        defaultDate={view === 'day' ? anchor : undefined}
        onDismiss={() => {
          setCreating(false);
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
  views: { flexGrow: 0, minWidth: 280 },
  nav: { flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap' },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
  days: { gap: spacing.lg },
  day: { gap: spacing.sm },
  dayHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'baseline', borderBottomWidth: 1, borderBottomColor: colors.border, paddingBottom: spacing.xs },
  today: { color: colors.orange700 },
  cardContent: { flexDirection: 'row', gap: spacing.md, alignItems: 'flex-start' },
  time: { width: 56, alignItems: 'center' },
  texts: { flex: 1, gap: spacing.xs },
  closed: { opacity: 0.65 },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
  cancelDialog: { maxWidth: 480, width: '92%', alignSelf: 'center' },
  cancelContent: { gap: spacing.sm },
});
