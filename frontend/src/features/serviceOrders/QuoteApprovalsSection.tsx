import { useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Card, Text, TextInput } from 'react-native-paper';

import { Button } from '@/components/Button';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing, type StatusTone } from '@/theme/tokens';
import type { DiscountApproval, QuoteDetail } from '@/types/api';
import { formatDateTime } from '@/utils/format';
import { pickFile } from '@/utils/pickImage';

import { openDecisionProof, useDecideDiscount, useRequestDiscount, useUploadDecisionProof } from './queries';

const APPROVAL_TONE: Record<DiscountApproval, StatusTone> = {
  PENDENTE: 'warning',
  APROVADO: 'success',
  REJEITADO: 'danger',
};

const percent = (value: string | null) => `${Number(value ?? 0).toLocaleString('pt-PT', { maximumFractionDigits: 2 })} %`;

/**
 * Desconto acima do limite de quem envia: pedido à Direcção, que aprova ou recusa.
 * Quem pede não decide; o servidor recusa o envio até haver aprovação.
 */
function DiscountApprovalCard({ quote }: { quote: QuoteDetail }) {
  const canManage = usePermission('quotes.manage');
  const canApprove = usePermission('quotes.approve_discount');
  const requestApproval = useRequestDiscount();
  const decide = useDecideDiscount();
  const { notify } = useFeedback();
  const [note, setNote] = useState('');
  const [decisionNote, setDecisionNote] = useState('');
  const [error, setError] = useState<string | null>(null);

  const state = quote.discount_approval;
  const pending = state === 'PENDENTE';
  const canRequest = canManage && quote.status === 'RASCUNHO' && !pending;

  const submitRequest = async () => {
    setError(null);
    try {
      await requestApproval.mutateAsync({ id: quote.id, note });
      setNote('');
      notify('Pedido de aprovação enviado ao gerente.');
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const submitDecision = async (approve: boolean) => {
    setError(null);
    try {
      await decide.mutateAsync({ id: quote.id, approve, note: decisionNote });
      setDecisionNote('');
      notify(approve ? 'Desconto aprovado.' : 'Desconto recusado.');
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <Card mode="outlined" style={styles.card}>
      <Card.Content style={styles.section}>
        <View style={styles.titleRow}>
          <Text style={styles.sectionTitle}>Desconto: {percent(quote.discount_percent)} do valor bruto</Text>
          {state ? <StatusChip label={`Aprovação ${quote.discount_approval_label.toLowerCase()}`} tone={APPROVAL_TONE[state]} /> : null}
        </View>

        {quote.discount_requested_at ? (
          <Text style={styles.muted}>
            Pedido por {quote.discount_requested_by ?? '—'} em {formatDateTime(quote.discount_requested_at)}
            {quote.discount_request_note ? ` · "${quote.discount_request_note}"` : ''}
          </Text>
        ) : null}
        {quote.discount_decided_at ? (
          <Text style={styles.muted}>
            {state === 'APROVADO' ? `Aprovado até ${percent(quote.discount_approved_percent)}` : 'Recusado'} por{' '}
            {quote.discount_decided_by ?? '—'} em {formatDateTime(quote.discount_decided_at)}
            {quote.discount_decision_note ? ` · "${quote.discount_decision_note}"` : ''}
          </Text>
        ) : null}
        {!state ? (
          <Text style={styles.muted}>
            Se o desconto exceder o seu limite, o envio é recusado e tem de pedir aprovação ao gerente.
          </Text>
        ) : null}

        {canRequest ? (
          <View style={styles.inline}>
            <TextInput dense mode="outlined" label="Justificação (opcional)" value={note} onChangeText={setNote} style={styles.grow} />
            <Button mode="outlined" icon="account-arrow-up-outline" loading={requestApproval.isPending} onPress={() => void submitRequest()}>
              Pedir aprovação
            </Button>
          </View>
        ) : null}

        {canApprove && pending ? (
          <View style={styles.inline}>
            <TextInput dense mode="outlined" label="Nota (obrigatória para recusar)" value={decisionNote} onChangeText={setDecisionNote} style={styles.grow} />
            <Button mode="outlined" icon="close" disabled={!decisionNote.trim() || decide.isPending} onPress={() => void submitDecision(false)}>
              Recusar
            </Button>
            <Button mode="contained" icon="check" loading={decide.isPending} onPress={() => void submitDecision(true)}>
              Aprovar desconto
            </Button>
          </View>
        ) : null}

        {error ? <Text style={styles.error}>{error}</Text> : null}
      </Card.Content>
    </Card>
  );
}

/** Comprovativo da decisão do cliente (fotografia ou PDF da aceitação assinada, mensagem…). */
function DecisionProofCard({ quote }: { quote: QuoteDetail }) {
  const canDecide = usePermission('quotes.decide');
  const upload = useUploadDecisionProof(quote.id);
  const { notify, notifyError } = useFeedback();
  const hasProof = Boolean(quote.decision_proof_content_type);

  const attach = async () => {
    const file = await pickFile('image/jpeg,image/png,image/webp,application/pdf');
    if (!file) return;
    try {
      await upload.mutateAsync({ file, name: file.name });
      notify('Comprovativo guardado.');
    } catch (err) {
      notifyError(err);
    }
  };

  return (
    <Card mode="outlined" style={styles.card}>
      <Card.Content style={styles.section}>
        <View style={styles.titleRow}>
          <Text style={styles.sectionTitle}>Comprovativo da decisão</Text>
          <StatusChip label={hasProof ? 'Guardado' : 'Em falta'} tone={hasProof ? 'success' : 'warning'} />
        </View>
        <Text style={styles.muted}>
          {hasProof
            ? 'O comprovativo não pode ser substituído.'
            : 'Junte a fotografia ou o PDF da aceitação do cliente (assinatura, mensagem, e-mail).'}
        </Text>
        <View style={styles.inline}>
          {hasProof ? (
            <Button mode="outlined" icon="file-eye-outline" onPress={() => void openDecisionProof(quote.id).catch(notifyError)}>
              Ver comprovativo
            </Button>
          ) : null}
          {canDecide && !hasProof ? (
            <Button mode="contained" icon="paperclip" loading={upload.isPending} onPress={() => void attach()}>
              Juntar comprovativo
            </Button>
          ) : null}
        </View>
      </Card.Content>
    </Card>
  );
}

export function QuoteApprovalsSection({ quote }: { quote: QuoteDetail }) {
  const hasDiscount = Number(quote.discount_percent) > 0 || Boolean(quote.discount_approval);
  const decided = quote.status === 'APROVADO' || quote.status === 'REJEITADO';
  if (!hasDiscount && !decided) return null;
  return (
    <View style={styles.wrapper}>
      {hasDiscount ? <DiscountApprovalCard quote={quote} /> : null}
      {decided ? <DecisionProofCard quote={quote} /> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrapper: { gap: spacing.md },
  card: { backgroundColor: colors.white },
  section: { gap: spacing.sm },
  titleRow: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: spacing.sm },
  sectionTitle: { fontSize: 16, fontWeight: '600', color: colors.navy900 },
  muted: { color: colors.textMuted },
  error: { color: colors.error },
  inline: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
  grow: { flexGrow: 1, flexBasis: 220 },
});
