import { useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Switch, Text } from 'react-native-paper';

import { SegmentedButtons } from '@/components/SegmentedButtons';
import { TextInput } from '@/components/paper';
import { Button } from '@/components/Button';
import { SectionCard } from '@/components/SectionCard';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing } from '@/theme/tokens';
import type { QualityCheck, ServiceOrderDetail } from '@/types/api';
import { formatDateTime } from '@/utils/format';

import { useQualityCheck, useQualityChecklist } from './queries';

type Answer = { ok: boolean | null; note: string };

/** Formulário da inspecção: cada ponto conforme ou não conforme, com nota. */
function InspectionForm({ order }: { order: ServiceOrderDetail }) {
  const checklist = useQualityChecklist(true);
  const submit = useQualityCheck();
  const { notify } = useFeedback();
  const [answers, setAnswers] = useState<Record<string, Answer>>({});
  const [roadTest, setRoadTest] = useState(false);
  const [notes, setNotes] = useState('');
  const [mileage, setMileage] = useState('');
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (checklist.data) setAnswers(Object.fromEntries(checklist.data.map((label) => [label, { ok: null, note: '' }])));
  }, [checklist.data]);

  const labels = checklist.data ?? [];
  const complete = labels.length > 0 && labels.every((l) => answers[l]?.ok !== null && answers[l]?.ok !== undefined);
  const failed = labels.filter((l) => answers[l]?.ok === false);
  const canApprove = complete && failed.length === 0 && /^\d+$/.test(mileage) && Number(mileage) >= order.mileage_in;
  const canReject = complete && (failed.length > 0 || notes.trim().length > 0);

  const send = async (approve: boolean) => {
    setError(null);
    try {
      await submit.mutateAsync({
        id: order.id,
        input: {
          approve,
          items: labels.map((label) => ({ label, ok: Boolean(answers[label]?.ok), note: answers[label]?.note ?? '' })),
          notes: notes.trim(),
          road_test: roadTest,
          ...(approve ? { mileage_out: Number(mileage) } : {}),
        },
      });
      notify(approve ? 'Controlo de qualidade aprovado: OS concluída.' : 'Reprovada: a OS voltou à execução.');
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <View style={styles.body}>
      <Text style={styles.muted}>Responda a todos os pontos. Quem trabalhou nesta OS não pode fazer a inspecção.</Text>
      {labels.map((label) => (
        <View key={label} style={styles.item}>
          <Text style={styles.grow}>{label}</Text>
          <SegmentedButtons
            style={styles.segment}
            density="small"
            value={answers[label]?.ok === null || answers[label]?.ok === undefined ? '' : answers[label]!.ok ? 'ok' : 'nok'}
            onValueChange={(v) => setAnswers({ ...answers, [label]: { ...answers[label], ok: v === 'ok' } })}
            buttons={[
              { value: 'ok', label: 'Conforme', icon: 'check' },
              { value: 'nok', label: 'Não conforme', icon: 'close' },
            ]}
          />
          {answers[label]?.ok === false ? (
            <TextInput
              dense
              mode="outlined"
              label="O que falhou"
              value={answers[label]?.note ?? ''}
              onChangeText={(v) => setAnswers({ ...answers, [label]: { ...answers[label], note: v } })}
              style={styles.full}
            />
          ) : null}
        </View>
      ))}
      <View style={styles.row}>
        <Switch value={roadTest} onValueChange={setRoadTest} />
        <Text>Teste de estrada feito</Text>
      </View>
      <TextInput mode="outlined" dense label="Observações" multiline value={notes} onChangeText={setNotes} />
      <TextInput
        mode="outlined"
        dense
        label={`Quilometragem de saída (entrada ${order.mileage_in.toLocaleString('pt-PT')} km)`}
        keyboardType="number-pad"
        value={mileage}
        onChangeText={setMileage}
      />
      {error ? <Text style={styles.error}>{error}</Text> : null}
      <View style={styles.row}>
        <Button mode="contained" icon="check" disabled={!canApprove || submit.isPending} loading={submit.isPending} onPress={() => void send(true)}>
          Aprovar e concluir
        </Button>
        <Button mode="outlined" icon="close" textColor={colors.error} disabled={!canReject || submit.isPending} onPress={() => void send(false)}>
          Reprovar (volta à execução)
        </Button>
      </View>
      {complete && failed.length > 0 ? <Text style={styles.muted}>Com pontos não conformes só é possível reprovar.</Text> : null}
    </View>
  );
}

function CheckRow({ check }: { check: QualityCheck }) {
  const failed = check.items.filter((i) => !i.ok);
  return (
    <View style={styles.check}>
      <View style={styles.row}>
        <StatusChip label={check.result_label} tone={check.result === 'APROVADO' ? 'success' : 'danger'} />
        <Text style={styles.muted}>
          {formatDateTime(check.created_at)}
          {check.inspector ? ` · ${check.inspector}` : ''}
          {check.road_test ? ' · teste de estrada' : ''}
        </Text>
      </View>
      {failed.map((i) => (
        <Text key={i.label} style={styles.small}>
          ✗ {i.label}
          {i.note ? `: ${i.note}` : ''}
        </Text>
      ))}
      {check.notes ? <Text style={styles.small}>{check.notes}</Text> : null}
    </View>
  );
}

/** Controlo de qualidade: inspecção com checklist (só em CQ) e histórico das inspecções. */
export function QualitySection({ order }: { order: ServiceOrderDetail }) {
  const canInspect = usePermission('service_orders.quality');
  const inQc = order.status === 'CONTROLO_QUALIDADE';
  if (!inQc && order.quality_checks.length === 0) return null;
  return (
    <SectionCard title="Controlo de qualidade" icon="clipboard-check" tag={inQc ? 'Por inspeccionar' : undefined}>
      <View style={styles.body}>
        {inQc && canInspect ? <InspectionForm order={order} /> : null}
        {inQc && !canInspect ? <Text style={styles.muted}>A aguardar a inspecção do chefe de oficina.</Text> : null}
        {[...order.quality_checks].reverse().map((check) => (
          <CheckRow key={check.id} check={check} />
        ))}
      </View>
    </SectionCard>
  );
}

const styles = StyleSheet.create({
  body: { gap: spacing.md },
  item: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.sm, borderBottomWidth: 1, borderBottomColor: colors.border, paddingBottom: spacing.sm },
  segment: { minWidth: 260 },
  full: { flexBasis: '100%' },
  row: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.sm },
  check: { gap: 4, borderTopWidth: 1, borderTopColor: colors.border, paddingTop: spacing.sm },
  grow: { flexGrow: 1, flexBasis: 220 },
  muted: { color: colors.textMuted },
  small: { fontSize: 12, color: colors.textMuted },
  error: { color: colors.error },
});
