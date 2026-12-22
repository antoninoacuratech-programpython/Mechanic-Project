import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, View } from 'react-native';
import { Portal, Text } from 'react-native-paper';

import { SegmentedButtons } from '@/components/SegmentedButtons';
import { Dialog, TextInput } from '@/components/paper';
import { Button } from '@/components/Button';
import { Cell, DataTable } from '@/components/DataTable';
import { EmptyState } from '@/components/EmptyState';
import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { SectionCard } from '@/components/SectionCard';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { useAddCompensation, useCompensations, usePayroll, useStaff } from '@/features/reports/queries';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import type { StaffMember } from '@/types/api';
import { formatDate, formatKz } from '@/utils/format';

const AMOUNT = /^\d+([.,]\d{1,2})?$/;
const DATE = /^\d{4}-\d{2}-\d{2}$/;
const MONTHS = ['Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho', 'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro'];

function todayIso(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

/** Histórico do colaborador e nova condição (os registos não se editam). */
function MemberDialog({ member, onDismiss }: { member: StaffMember | null; onDismiss: () => void }) {
  const canManage = usePermission('hr.manage');
  const params = member ? (member.kind === 'user' ? { user: member.id } : { mechanic: member.id }) : {};
  const history = useCompensations(params, member !== null);
  const add = useAddCompensation();
  const { notify } = useFeedback();
  const [salary, setSalary] = useState('');
  const [rate, setRate] = useState('0');
  const [from, setFrom] = useState(todayIso());
  const [notes, setNotes] = useState('');
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!member) return;
    setSalary(member.current?.base_salary ?? '');
    setRate(member.current?.commission_rate ?? '0');
    setFrom(todayIso());
    setNotes('');
    setError(null);
  }, [member]);

  const valid = AMOUNT.test(salary.trim()) && AMOUNT.test(rate.trim()) && Number(rate.replace(',', '.')) <= 100 && DATE.test(from);

  const submit = async () => {
    if (!member) return;
    setError(null);
    try {
      await add.mutateAsync({
        ...(member.kind === 'user' ? { user: member.id } : { mechanic: member.id }),
        base_salary: salary.replace(',', '.'),
        commission_rate: rate.replace(',', '.'),
        valid_from: from,
        notes: notes.trim(),
      });
      notify(`Remuneração de ${member.name} registada.`);
      onDismiss();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <Portal>
      <Dialog visible={member !== null} onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>{member?.name}</Dialog.Title>
        <Dialog.ScrollArea style={styles.scrollArea}>
          <ScrollView contentContainerStyle={styles.form}>
            <Text style={styles.muted}>{member?.role}</Text>
            {canManage ? (
              <>
                <Text style={styles.label}>Nova condição</Text>
                <TextInput mode="outlined" dense label="Salário base (Kz/mês) *" keyboardType="decimal-pad" value={salary} onChangeText={setSalary} />
                <TextInput mode="outlined" dense label="Comissão sobre a mão-de-obra (%)" keyboardType="decimal-pad" value={rate} onChangeText={setRate} />
                <TextInput mode="outlined" dense label="Em vigor desde (AAAA-MM-DD) *" value={from} onChangeText={setFrom} />
                <TextInput mode="outlined" dense label="Notas (ex.: promoção, revisão anual)" value={notes} onChangeText={setNotes} />
                <Text style={styles.small}>Os registos anteriores ficam no histórico; não se alteram.</Text>
                {error ? <Text style={styles.error}>{error}</Text> : null}
              </>
            ) : null}
            <Text style={styles.label}>Histórico</Text>
            {history.data?.results.length ? (
              history.data.results.map((c) => (
                <View key={c.id} style={styles.history}>
                  <Text style={styles.strong}>
                    Desde {formatDate(c.valid_from)}: {formatKz(c.base_salary)} + {Number(c.commission_rate)}%
                  </Text>
                  <Text style={styles.small}>
                    {c.notes ? `${c.notes} · ` : ''}registado {formatDate(c.created_at)}
                    {c.created_by ? ` por ${c.created_by}` : ''}
                  </Text>
                </View>
              ))
            ) : (
              <Text style={styles.muted}>{history.isLoading ? 'A carregar…' : 'Sem remuneração registada.'}</Text>
            )}
          </ScrollView>
        </Dialog.ScrollArea>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Fechar</Button>
          {canManage ? (
            <Button mode="contained" disabled={!valid || add.isPending} loading={add.isPending} onPress={() => void submit()}>
              Registar
            </Button>
          ) : null}
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

function StaffView() {
  const staff = useStaff();
  const [member, setMember] = useState<StaffMember | null>(null);
  return (
    <>
      <QueryState query={staff} loadingMessage="A carregar colaboradores…">
        {(rows) => (
          <SectionCard title="Colaboradores" icon="account-group-outline" tag={rows.length} flush>
            <DataTable
              rows={rows}
              rowKey={(m) => `${m.kind}-${m.id}`}
              onRowPress={setMember}
              columns={[
                { key: 'name', title: 'Nome', flex: 2, minWidth: 200, render: (m) => <Cell strong sub={m.email || undefined}>{m.name}</Cell> },
                { key: 'role', title: 'Perfil', minWidth: 150, render: (m) => <Cell>{m.role}</Cell> },
                { key: 'salary', title: 'Salário base', align: 'right', minWidth: 130, render: (m) => <Cell strong>{m.current ? formatKz(m.current.base_salary) : '—'}</Cell> },
                { key: 'rate', title: 'Comissão', align: 'right', minWidth: 100, render: (m) => <Cell>{m.current && Number(m.current.commission_rate) ? `${Number(m.current.commission_rate)}%` : '—'}</Cell> },
                { key: 'since', title: 'Desde', minWidth: 110, render: (m) => <Cell>{m.current ? formatDate(m.current.valid_from) : 'Por definir'}</Cell> },
              ]}
            />
          </SectionCard>
        )}
      </QueryState>
      <MemberDialog member={member} onDismiss={() => setMember(null)} />
    </>
  );
}

function PayrollView() {
  const now = new Date();
  const [cursor, setCursor] = useState({ year: now.getFullYear(), month: now.getMonth() + 1 });
  const key = `${cursor.year}-${String(cursor.month).padStart(2, '0')}`;
  const payroll = usePayroll(key);
  const move = (delta: number) => {
    const d = new Date(cursor.year, cursor.month - 1 + delta, 1);
    setCursor({ year: d.getFullYear(), month: d.getMonth() + 1 });
  };
  return (
    <View style={styles.stack}>
      <View style={styles.row}>
        <Button mode="outlined" compact icon="chevron-left" onPress={() => move(-1)}>
          Anterior
        </Button>
        <Text style={styles.month}>
          {MONTHS[cursor.month - 1]} de {cursor.year}
        </Text>
        <Button mode="outlined" compact icon="chevron-right" onPress={() => move(1)}>
          Seguinte
        </Button>
      </View>
      <QueryState query={payroll} loadingMessage="A calcular a folha…">
        {(p) =>
          p.rows.length === 0 ? (
            <EmptyState icon="cash-multiple" title="Sem remunerações" description="Registe o salário dos colaboradores no separador Colaboradores." />
          ) : (
            <SectionCard title="Folha do mês" icon="cash-multiple" tag={formatKz(p.total)} flush>
              <DataTable
                rows={p.rows}
                rowKey={(r) => r.compensation}
                columns={[
                  { key: 'name', title: 'Colaborador', flex: 2, minWidth: 200, render: (r) => <Cell strong sub={r.role}>{r.name}</Cell> },
                  { key: 'base', title: 'Salário base', align: 'right', minWidth: 130, render: (r) => <Cell>{formatKz(r.base_salary)}</Cell> },
                  {
                    key: 'labour',
                    title: 'Mão-de-obra',
                    align: 'right',
                    minWidth: 130,
                    render: (r) => <Cell sub={r.orders ? `${r.orders} OS` : undefined}>{Number(r.labour) ? formatKz(r.labour) : '—'}</Cell>,
                  },
                  { key: 'commission', title: 'Comissão', align: 'right', minWidth: 130, render: (r) => <Cell sub={Number(r.commission_rate) ? `${Number(r.commission_rate)}%` : undefined}>{Number(r.commission) ? formatKz(r.commission) : '—'}</Cell> },
                  { key: 'total', title: 'Total', align: 'right', minWidth: 140, render: (r) => <Cell strong>{formatKz(r.total)}</Cell> },
                ]}
              />
              <Text style={styles.note}>
                Base {formatKz(p.base_total)} · comissões {formatKz(p.commission_total)}. Salário em vigor no último dia do mês; comissão sobre a mão-de-obra
                (sem IVA) das OS entregues no mês, repartida pelo tempo trabalhado.
              </Text>
            </SectionCard>
          )
        }
      </QueryState>
    </View>
  );
}

/** Recursos humanos: salário base e comissão com histórico, e folha mensal. */
export function HrScreen() {
  const [tab, setTab] = useState<'staff' | 'payroll'>('staff');
  return (
    <Screen>
      <PageHeader title="Recursos humanos" subtitle="Salários e comissões. Cada alteração fica no histórico." />
      <SegmentedButtons
        value={tab}
        onValueChange={(v) => setTab(v as 'staff' | 'payroll')}
        buttons={[
          { value: 'staff', label: 'Colaboradores' },
          { value: 'payroll', label: 'Folha do mês' },
        ]}
      />
      {tab === 'staff' ? <StaffView /> : <PayrollView />}
    </Screen>
  );
}

const styles = StyleSheet.create({
  dialog: { maxWidth: 560, width: '94%', alignSelf: 'center', maxHeight: '90%' },
  scrollArea: { paddingHorizontal: 0 },
  form: { gap: spacing.sm, padding: spacing.lg },
  stack: { gap: spacing.md },
  row: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  month: { fontSize: 16, fontWeight: '700', minWidth: 160, textAlign: 'center' },
  label: { fontSize: 12, fontWeight: '700', color: colors.textMuted, textTransform: 'uppercase', marginTop: spacing.sm },
  history: { gap: 2, borderTopWidth: 1, borderTopColor: colors.border, paddingTop: spacing.xs },
  strong: { fontWeight: '600' },
  muted: { color: colors.textMuted },
  small: { fontSize: 12, color: colors.textMuted },
  note: { padding: spacing.md, fontSize: 12, color: colors.textMuted },
  error: { color: colors.error },
});
