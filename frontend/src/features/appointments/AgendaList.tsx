import type { ReactNode } from 'react';
import { useState } from 'react';
import { StyleSheet, useWindowDimensions, View } from 'react-native';
import { Text } from 'react-native-paper';

import { Button } from '@/components/Button';
import { Cell } from '@/components/DataTable';
import { Plate } from '@/components/Plate';
import { StatusChip } from '@/components/StatusChip';
import { fontFamily } from '@/theme/fonts';
import { colors, radius, spacing, type StatusTone, statusColors } from '@/theme/tokens';
import type { Appointment, AppointmentStatus } from '@/types/api';
import { dayKey, formatDayLabel, formatMonthShort, formatTime, formatWeekday } from '@/utils/calendar';

export const STATUS_TONE: Record<AppointmentStatus, StatusTone> = {
  AGENDADO: 'info',
  CONFIRMADO: 'progress',
  EM_ATENDIMENTO: 'warning',
  CONCLUIDO: 'success',
  CANCELADO: 'danger',
  NAO_COMPARECEU: 'danger',
};

/** Largura do cartão a partir da qual cada agendamento cabe numa só linha. */
const WIDE = 900;

interface DayGroup {
  key: string;
  date: Date;
  items: Appointment[];
}

interface AgendaListProps {
  days: DayGroup[];
  renderActions: (appointment: Appointment) => ReactNode;
  /** Marcar nesse dia; só aparece de hoje em diante. Omitir se o perfil não puder marcar. */
  onAdd?: (date: Date) => void;
}

/** Agenda agrupada por dia: a data à esquerda e os agendamentos desse dia à direita. */
export function AgendaList({ days, renderActions, onAdd }: AgendaListProps) {
  const window = useWindowDimensions();
  const [measured, setMeasured] = useState<number | null>(null);
  const width = measured ?? window.width;
  const wide = width >= WIDE;
  const today = dayKey(new Date());
  const hasItems = days.some((day) => day.items.length > 0);

  return (
    <View onLayout={(event) => setMeasured(event.nativeEvent.layout.width)}>
      {wide && hasItems ? (
        <View style={styles.head}>
          <Text style={[styles.headText, styles.dayWide]}>Dia</Text>
          <View style={styles.headColumns}>
            <Text style={[styles.headText, styles.time]}>Hora</Text>
            <Text style={[styles.headText, styles.vehicle]}>Veículo</Text>
            <Text style={[styles.headText, styles.service]}>Serviço</Text>
            <Text style={[styles.headText, styles.customer]}>Cliente</Text>
            <Text style={[styles.headText, styles.status]}>Estado</Text>
            <Text style={[styles.headText, styles.actions]}>Acções</Text>
          </View>
        </View>
      ) : null}
      {days.map((day, index) => {
        const isToday = day.key === today;
        const isPast = day.key < today;
        const canAdd = onAdd && !isPast;
        const addButton = canAdd ? (
          <Button
            compact
            icon="plus"
            accessibilityLabel={`Marcar em ${formatDayLabel(day.date)}`}
            onPress={() => onAdd(day.date)}
          >
            Marcar
          </Button>
        ) : null;
        return (
          <View
            key={day.key}
            style={[styles.day, !wide && styles.dayStacked, wide && day.items.length > 0 && styles.dayTop, index > 0 && styles.divider, isToday && styles.dayToday]}
          >
            <View style={[styles.date, wide && styles.dayWide]}>
              <View style={[styles.tile, isPast && styles.tilePast, isToday && styles.tileToday]}>
                <Text style={[styles.number, isPast && styles.numberPast, isToday && styles.onToday]}>{day.date.getDate()}</Text>
                <Text style={[styles.month, isToday && styles.onToday]}>{formatMonthShort(day.date)}</Text>
              </View>
              <View style={styles.dateTexts}>
                <Text style={[styles.weekday, isPast && styles.muted]}>{formatWeekday(day.date)}</Text>
                {isToday ? <Text style={styles.todayText}>Hoje</Text> : null}
                {day.items.length > 0 ? (
                  <Text style={styles.count}>
                    {day.items.length} {day.items.length === 1 ? 'agendamento' : 'agendamentos'}
                  </Text>
                ) : !wide ? (
                  <Text style={styles.count}>Sem agendamentos</Text>
                ) : null}
                {wide && day.items.length > 0 && addButton ? <View style={styles.addInDay}>{addButton}</View> : null}
              </View>
              {!wide ? <View style={styles.dateAdd}>{addButton}</View> : null}
            </View>
            {day.items.length === 0 ? (
              wide ? (
                <View style={styles.free}>
                  <Text style={styles.freeText}>Sem agendamentos</Text>
                  {addButton}
                </View>
              ) : null
            ) : (
              <View style={styles.items}>
                {day.items.map((a) => (
                  <Entry key={a.id} appointment={a} wide={wide} actions={renderActions(a)} />
                ))}
              </View>
            )}
          </View>
        );
      })}
    </View>
  );
}

function Entry({ appointment: a, wide, actions }: { appointment: Appointment; wide: boolean; actions: ReactNode }) {
  const start = formatTime(new Date(a.start_at));
  const end = formatTime(new Date(a.end_at));
  const model = `${a.vehicle.make} ${a.vehicle.model}`.trim();
  const accent = { borderLeftColor: statusColors[STATUS_TONE[a.status]].text };
  const vehicle = (
    <View style={styles.texts}>
      <Plate plate={a.vehicle.plate} />
      {model ? <Text style={styles.small}>{model}</Text> : null}
    </View>
  );
  const service = (
    <View style={styles.texts}>
      <Cell strong sub={a.assigned_mechanic?.full_name ?? 'Responsável por atribuir'}>
        {a.service}
      </Cell>
      {a.notes ? <Text style={styles.small}>Obs.: {a.notes}</Text> : null}
    </View>
  );
  const status = (
    <View style={styles.statusTexts}>
      <StatusChip label={a.status_label} tone={STATUS_TONE[a.status]} />
      {a.cancel_reason ? <Text style={styles.small}>Motivo: {a.cancel_reason}</Text> : null}
    </View>
  );

  if (wide) {
    return (
      <View style={[styles.entry, styles.entryWide, accent]}>
        <View style={styles.time}>
          <Text style={styles.start}>{start}</Text>
          <Text style={styles.small}>até {end}</Text>
        </View>
        <View style={styles.vehicle}>{vehicle}</View>
        <View style={styles.service}>{service}</View>
        <View style={styles.customer}>
          <Cell sub={a.customer.phone}>{a.customer.name}</Cell>
        </View>
        <View style={styles.status}>{status}</View>
        <View style={styles.actions}>{actions}</View>
      </View>
    );
  }
  return (
    <View style={[styles.entry, styles.entryStacked, accent]}>
      <View style={styles.entryTop}>
        <Text style={styles.start}>
          {start} – {end}
        </Text>
        {status}
      </View>
      {service}
      <View style={styles.entryPeople}>
        {vehicle}
        <Cell sub={a.customer.phone}>{a.customer.name}</Cell>
      </View>
      {actions}
    </View>
  );
}

const styles = StyleSheet.create({
  head: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.lg,
    backgroundColor: colors.gray100,
    paddingVertical: spacing.md,
    paddingLeft: 20,
    paddingRight: spacing.lg,
  },
  // Alinha com as células: borda de 3 px + padding de cada agendamento.
  headColumns: { flex: 1, flexDirection: 'row', gap: spacing.md, paddingLeft: spacing.md + 3, paddingRight: spacing.md },
  headText: { fontSize: 12, color: colors.label, fontFamily: fontFamily(500), fontWeight: '500' },
  day: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.lg,
    paddingVertical: spacing.md,
    paddingLeft: spacing.lg,
    paddingRight: spacing.lg,
    borderLeftWidth: 4,
    borderLeftColor: 'transparent',
  },
  dayStacked: { flexDirection: 'column', alignItems: 'stretch', gap: spacing.md },
  dayTop: { alignItems: 'flex-start' },
  divider: { borderTopWidth: 1, borderTopColor: colors.border },
  dayToday: { backgroundColor: colors.orange50, borderLeftColor: colors.orange500 },
  date: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  dayWide: { width: 164 },
  tile: {
    width: 46,
    paddingVertical: 5,
    borderRadius: radius.md,
    alignItems: 'center',
    backgroundColor: colors.background,
  },
  tilePast: { backgroundColor: colors.gray100 },
  tileToday: { backgroundColor: colors.orange700 },
  number: { fontSize: 18, lineHeight: 22, color: colors.navy, fontFamily: fontFamily(600), fontWeight: '600' },
  numberPast: { color: colors.textMuted },
  month: { fontSize: 11, lineHeight: 14, color: colors.label },
  onToday: { color: colors.white },
  dateTexts: { gap: 1 },
  // Anula o recuo do botão, para o texto alinhar com a data.
  addInDay: { alignItems: 'flex-start', marginLeft: -spacing.sm },
  dateAdd: { marginLeft: 'auto' },
  weekday: { fontSize: 14, color: colors.text, fontFamily: fontFamily(600), fontWeight: '600' },
  todayText: { fontSize: 12, color: colors.orange700, fontFamily: fontFamily(600), fontWeight: '600' },
  count: { fontSize: 11, color: colors.label },
  muted: { color: colors.textMuted },
  free: { flex: 1, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: spacing.sm, minHeight: 32 },
  freeText: { flexShrink: 1, fontSize: 13, color: colors.label },
  items: { flexGrow: 1, flexShrink: 1, minWidth: 0, gap: spacing.sm },
  entry: {
    backgroundColor: colors.white,
    borderWidth: 1,
    borderColor: colors.border,
    borderLeftWidth: 3,
    borderRadius: radius.sm,
    padding: spacing.md,
    gap: spacing.md,
  },
  entryWide: { flexDirection: 'row', alignItems: 'center' },
  entryStacked: { gap: spacing.sm },
  entryTop: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: spacing.sm },
  entryPeople: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.lg },
  start: { fontSize: 15, color: colors.ink, fontFamily: fontFamily(600), fontWeight: '600', fontVariant: ['tabular-nums'] },
  small: { fontSize: 11, color: colors.label },
  texts: { gap: 3 },
  statusTexts: { gap: spacing.xs, alignItems: 'flex-start' },
  time: { width: 62 },
  vehicle: { width: 112 },
  service: { flex: 1.2, minWidth: 0 },
  customer: { flex: 1, minWidth: 0 },
  status: { width: 118 },
  actions: { flex: 1.9, minWidth: 0 },
});
