import { useEffect, useState } from 'react';
import { StyleSheet } from 'react-native';
import { Portal, Text } from 'react-native-paper';

import { SegmentedButtons } from '@/components/SegmentedButtons';
import { Dialog, TextInput } from '@/components/paper';
import { Button } from '@/components/Button';
import { useFeedback } from '@/contexts/FeedbackContext';
import { getErrorMessage } from '@/services/api/errors';
import { colors, spacing, type StatusTone } from '@/theme/tokens';
import type { Invoice, InvoiceStatus, PaymentMethod } from '@/types/api';
import { formatKz } from '@/utils/format';

import { useInvoiceAction } from './queries';

export const INVOICE_TONE: Record<InvoiceStatus, StatusTone> = {
  EMITIDA: 'warning',
  PARCIAL: 'progress',
  PAGA: 'success',
  ANULADA: 'delivered',
};

export const METHOD_OPTIONS: { value: PaymentMethod; label: string }[] = [
  { value: 'NUMERARIO', label: 'Numerário' },
  { value: 'MULTICAIXA', label: 'Multicaixa' },
  { value: 'TRANSFERENCIA', label: 'Transferência' },
  { value: 'OUTRO', label: 'Outro' },
];

const AMOUNT = /^\d+([.,]\d{1,2})?$/;

/** Receber um pagamento (parcial ou total). Por omissão, o saldo em dívida. */
export function PaymentDialog({ invoice, visible, onDismiss }: { invoice: Invoice; visible: boolean; onDismiss: () => void }) {
  const act = useInvoiceAction();
  const { notify } = useFeedback();
  const [amount, setAmount] = useState('');
  const [method, setMethod] = useState<PaymentMethod>('NUMERARIO');
  const [reference, setReference] = useState('');
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!visible) return;
    setAmount(invoice.balance);
    setMethod('NUMERARIO');
    setReference('');
    setError(null);
  }, [visible, invoice.balance]);

  const value = amount.replace(',', '.');
  const valid = AMOUNT.test(amount.trim()) && Number(value) > 0 && Number(value) <= Number(invoice.balance);

  const submit = async () => {
    setError(null);
    try {
      const result = await act.mutateAsync({ id: invoice.id, action: 'pay', body: { amount: value, method, reference: reference.trim() } });
      const receipt = result.payments[result.payments.length - 1];
      notify(`Pagamento recebido${receipt ? ` (recibo ${receipt.number})` : ''}.`);
      onDismiss();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <Portal>
      <Dialog visible={visible} onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>Receber pagamento</Dialog.Title>
        <Dialog.Content style={styles.content}>
          <Text>
            {invoice.number} · em dívida <Text style={styles.strong}>{formatKz(invoice.balance)}</Text>
          </Text>
          <TextInput mode="outlined" dense label="Valor recebido (Kz) *" keyboardType="decimal-pad" value={amount} onChangeText={setAmount} />
          <SegmentedButtons density="small" value={method} onValueChange={(v) => setMethod(v as PaymentMethod)} buttons={METHOD_OPTIONS} />
          {method !== 'NUMERARIO' ? (
            <TextInput mode="outlined" dense label="Referência (talão TPA, n.º da transferência)" value={reference} onChangeText={setReference} />
          ) : null}
          {amount && !valid ? <Text style={styles.error}>Valor entre 0 e o saldo em dívida.</Text> : null}
          {error ? <Text style={styles.error}>{error}</Text> : null}
        </Dialog.Content>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button mode="contained" icon="cash" disabled={!valid || act.isPending} loading={act.isPending} onPress={() => void submit()}>
            Receber
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

/** Pedido de texto com confirmação (motivos, n.º fiscal). */
export function TextPromptDialog({
  visible,
  title,
  message,
  label,
  initial = '',
  required = true,
  confirmLabel,
  danger,
  loading,
  error,
  onConfirm,
  onDismiss,
}: {
  visible: boolean;
  title: string;
  message?: string;
  label: string;
  initial?: string;
  required?: boolean;
  confirmLabel: string;
  danger?: boolean;
  loading?: boolean;
  error?: string | null;
  onConfirm: (text: string) => void;
  onDismiss: () => void;
}) {
  const [text, setText] = useState(initial);
  useEffect(() => {
    if (visible) setText(initial);
  }, [visible, initial]);

  return (
    <Portal>
      <Dialog visible={visible} onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>{title}</Dialog.Title>
        <Dialog.Content style={styles.content}>
          {message ? <Text>{message}</Text> : null}
          <TextInput mode="outlined" dense label={label} value={text} onChangeText={setText} />
          {error ? <Text style={styles.error}>{error}</Text> : null}
        </Dialog.Content>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Voltar</Button>
          <Button
            mode="contained"
            buttonColor={danger ? colors.error : undefined}
            disabled={(required && !text.trim()) || loading}
            loading={loading}
            onPress={() => onConfirm(text.trim())}
          >
            {confirmLabel}
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

const styles = StyleSheet.create({
  dialog: { maxWidth: 520, width: '94%', alignSelf: 'center' },
  content: { gap: spacing.md },
  strong: { fontWeight: '700' },
  error: { color: colors.error },
});
