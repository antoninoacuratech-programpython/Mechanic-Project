import { useLocalSearchParams, useRouter } from 'expo-router';
import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Card, Chip, Dialog, IconButton, Portal, SegmentedButtons, Text, TextInput } from 'react-native-paper';

import { Button } from '@/components/Button';

import { PageHeader } from '@/components/PageHeader';
import { QueryState } from '@/components/QueryState';
import { Screen } from '@/components/Screen';
import { StatusChip } from '@/components/StatusChip';
import { usePermission } from '@/contexts/AuthContext';
import { useFeedback } from '@/contexts/FeedbackContext';
import { useDebounced } from '@/hooks/useDebounced';
import { ApiError, getErrorMessage, isTransientError } from '@/services/api/errors';
import { colors, radius, spacing, statusColors, type StatusTone } from '@/theme/tokens';
import type { DecisionChannel, ItemType, LineInput, QuoteDetail, QuoteStatus } from '@/types/api';
import { useParts } from '@/features/inventory/queries';
import { formatDate, formatKz, formatQty } from '@/utils/format';

import { LinesTable } from './LinesTable';
import { QuoteApprovalsSection } from './QuoteApprovalsSection';
import {
  useCatalog,
  useCreateOrderFromQuote,
  useDecideQuote,
  useQuote,
  useSendQuote,
  useUpdateQuote,
} from './queries';

export const QUOTE_TONE: Record<QuoteStatus, StatusTone> = {
  RASCUNHO: 'info',
  ENVIADO: 'warning',
  APROVADO: 'success',
  REJEITADO: 'danger',
  EXPIRADO: 'danger',
};

const TYPES: { value: ItemType; label: string }[] = [
  { value: 'LABOUR', label: 'Mão-de-obra' },
  { value: 'PART', label: 'Peça' },
  { value: 'OTHER', label: 'Outro' },
];

const CHANNELS: { value: DecisionChannel; label: string }[] = [
  { value: 'PRESENCIAL', label: 'Presencial' },
  { value: 'TELEFONE', label: 'Telefone' },
  { value: 'WHATSAPP', label: 'WhatsApp' },
  { value: 'EMAIL', label: 'E-mail' },
];

type DraftLine = Required<Pick<LineInput, 'item_type' | 'description' | 'quantity' | 'unit_price' | 'discount'>> & {
  service_item: string | null;
  /** Peça do inventário (só em linhas de peça): dá saída de stock na OS. */
  part: string | null;
  part_sku: string | null;
};

const decimal = (value: string) => value.replace(',', '.').trim();

function toDraft(quote: QuoteDetail): DraftLine[] {
  return quote.items.map((line) => ({
    item_type: line.item_type,
    service_item: line.service_item,
    part: line.part,
    part_sku: line.part_sku,
    description: line.description,
    quantity: String(Number(line.quantity)),
    unit_price: line.unit_price,
    discount: Number(line.discount) ? line.discount : '',
  }));
}

function CatalogPicker({ onPick }: { onPick: (line: DraftLine) => void }) {
  const [term, setTerm] = useState('');
  const search = useDebounced(term.trim());
  const catalog = useCatalog(search);
  const items = (catalog.data?.results ?? []).filter((i) => i.is_active).slice(0, 8);
  return (
    <View style={styles.picker}>
      <TextInput dense mode="outlined" label="Adicionar do catálogo de serviços" value={term} onChangeText={setTerm} left={<TextInput.Icon icon="magnify" />} />
      <View style={styles.chips}>
        {items.map((item) => (
          <Chip
            key={item.id}
            compact
            icon="plus"
            onPress={() =>
              onPick({
                item_type: 'LABOUR',
                service_item: item.id,
                part: null,
                part_sku: null,
                description: item.name,
                quantity: '1',
                unit_price: item.default_price,
                discount: '',
              })
            }
          >
            {item.name} · {formatKz(item.default_price)}
          </Chip>
        ))}
        {catalog.data && items.length === 0 ? <Text style={styles.muted}>Sem serviços no catálogo{search ? ' para esta pesquisa' : ''}.</Text> : null}
      </View>
    </View>
  );
}

/** Peças do inventário: preço de venda e stock disponível. */
function PartPicker({ onPick }: { onPick: (line: DraftLine) => void }) {
  const [term, setTerm] = useState('');
  const search = useDebounced(term.trim());
  const parts = useParts({ search: search || undefined, is_active: true });
  const items = (parts.data?.results ?? []).slice(0, 8);
  return (
    <View style={styles.picker}>
      <TextInput dense mode="outlined" label="Adicionar peça do stock" value={term} onChangeText={setTerm} left={<TextInput.Icon icon="magnify" />} />
      <View style={styles.chips}>
        {items.map((part) => (
          <Chip
            key={part.id}
            compact
            icon="plus"
            onPress={() =>
              onPick({
                item_type: 'PART',
                service_item: null,
                part: part.id,
                part_sku: part.sku,
                description: part.name,
                quantity: '1',
                unit_price: part.sale_price,
                discount: '',
              })
            }
          >
            {part.name} · {formatKz(part.sale_price)} · estoque {formatQty(part.quantity, part.unit)}
          </Chip>
        ))}
        {parts.data && items.length === 0 ? <Text style={styles.muted}>Sem peças{search ? ' para esta pesquisa' : ''}.</Text> : null}
      </View>
    </View>
  );
}

function DecisionDialog({ quote, onDismiss }: { quote: QuoteDetail | null; onDismiss: () => void }) {
  const decide = useDecideQuote();
  const { notify } = useFeedback();
  const [approve, setApprove] = useState(true);
  const [channel, setChannel] = useState<DecisionChannel>('PRESENCIAL');
  const [name, setName] = useState('');
  const [reason, setReason] = useState('');
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setApprove(true);
    setChannel('PRESENCIAL');
    setName(quote?.customer.name ?? '');
    setReason('');
    setError(null);
  }, [quote]);

  const submit = async () => {
    if (!quote) return;
    setError(null);
    try {
      await decide.mutateAsync({ id: quote.id, input: { approve, channel, decided_by_name: name, reason } });
      notify(approve ? 'Orçamento aprovado.' : 'Orçamento rejeitado.');
      onDismiss();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <Portal>
      <Dialog visible={quote !== null} onDismiss={onDismiss} style={styles.dialog}>
        <Dialog.Title>Decisão do cliente</Dialog.Title>
        <Dialog.Content style={styles.dialogContent}>
          <Text style={styles.muted}>
            {quote?.number} · total {quote ? formatKz(quote.total) : ''}
          </Text>
          <SegmentedButtons
            value={approve ? 'yes' : 'no'}
            onValueChange={(v) => setApprove(v === 'yes')}
            buttons={[
              { value: 'yes', label: 'Aprovou', icon: 'check' },
              { value: 'no', label: 'Rejeitou', icon: 'close' },
            ]}
          />
          <Text variant="labelLarge">Como foi comunicada</Text>
          <View style={styles.chips}>
            {CHANNELS.map((c) => (
              <Chip key={c.value} compact selected={channel === c.value} showSelectedOverlay onPress={() => setChannel(c.value)}>
                {c.label}
              </Chip>
            ))}
          </View>
          <TextInput dense mode="outlined" label="Nome de quem decidiu *" value={name} onChangeText={setName} />
          {!approve ? <TextInput dense mode="outlined" label="Motivo da rejeição" value={reason} onChangeText={setReason} /> : null}
          {error ? <Text style={styles.error}>{error}</Text> : null}
        </Dialog.Content>
        <Dialog.Actions>
          <Button onPress={onDismiss}>Cancelar</Button>
          <Button mode="contained" loading={decide.isPending} disabled={decide.isPending || !name.trim() || (!approve && !reason.trim())} onPress={() => void submit()}>
            Registar
          </Button>
        </Dialog.Actions>
      </Dialog>
    </Portal>
  );
}

function QuoteEditor({ quote }: { quote: QuoteDetail }) {
  const router = useRouter();
  const canManage = usePermission('quotes.manage');
  const canDecide = usePermission('quotes.decide');
  const canOpenOrder = usePermission('service_orders.manage');
  const canSeeStock = usePermission('inventory.view');
  const editable = canManage && (quote.status === 'RASCUNHO' || quote.status === 'ENVIADO');
  const update = useUpdateQuote();
  const send = useSendQuote();
  const createOrder = useCreateOrderFromQuote();
  const queryClient = useQueryClient();
  const { notify } = useFeedback();
  const [lines, setLines] = useState<DraftLine[]>(() => toDraft(quote));
  const [notes, setNotes] = useState(quote.notes);
  const [dirty, setDirty] = useState(false);
  const [deciding, setDeciding] = useState<QuoteDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [mileage, setMileage] = useState('');
  const [askMileage, setAskMileage] = useState(false);

  useEffect(() => {
    setLines(toDraft(quote));
    setNotes(quote.notes);
    setDirty(false);
  }, [quote]);

  const change = (next: DraftLine[]) => {
    setLines(next);
    setDirty(true);
  };
  const patchLine = (index: number, patch: Partial<DraftLine>) =>
    change(lines.map((line, i) => (i === index ? { ...line, ...patch } : line)));

  const save = async () => {
    setError(null);
    try {
      await update.mutateAsync({
        id: quote.id,
        input: {
          notes,
          items: lines.map((l) => ({
            item_type: l.item_type,
            service_item: l.service_item,
            part: l.item_type === 'PART' ? l.part : null,
            description: l.description,
            quantity: decimal(l.quantity) || '1',
            unit_price: decimal(l.unit_price) || '0',
            discount: decimal(l.discount) || '0',
          })),
        },
      });
      notify(quote.status === 'ENVIADO' ? 'Nova revisão guardada (volta a rascunho).' : 'Orçamento guardado.');
      return true;
    } catch (err) {
      setError(getErrorMessage(err));
      return false;
    }
  };

  const doSend = async () => {
    if (dirty && !(await save())) return;
    try {
      await send.mutateAsync(quote.id);
      notify('Orçamento enviado ao cliente.');
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const openOrder = async () => {
    setError(null);
    try {
      const order = await createOrder.mutateAsync({ id: quote.id, mileage_in: mileage ? Number(mileage) : undefined });
      notify(`OS ${order.number} aberta.`);
      router.push(`/orders/${order.id}`);
    } catch (err) {
      if (err instanceof ApiError && err.fields.mileage_in) {
        setAskMileage(true);
        return;
      }
      // Com rede lenta a OS pode ter sido criada depois de o pedido expirar:
      // recarregar mostra a ligação à OS em vez de um erro enganador.
      if (isTransientError(err) || (err instanceof ApiError && err.code === 'QUOTE_ALREADY_HAS_ORDER')) {
        await queryClient.invalidateQueries({ queryKey: ['quotes'] });
        setError('A ligação está lenta. Se a OS já foi aberta, aparece o botão "OS …" acima.');
        return;
      }
      setError(getErrorMessage(err));
    }
  };

  return (
    <View style={styles.editor}>
      <Card mode="outlined" style={styles.card}>
        <Card.Content style={styles.header}>
          <View style={styles.headerTexts}>
            <Text style={styles.number}>
              {quote.number}
              {quote.revision > 1 ? ` · revisão ${quote.revision}` : ''}
            </Text>
            <Text variant="titleMedium">
              {quote.vehicle.plate} · {quote.vehicle.make} {quote.vehicle.model}
            </Text>
            <Text style={styles.muted}>
              {quote.customer.name}
              {quote.customer.nif ? ` · NIF ${quote.customer.nif}` : ''} · válido até {formatDate(quote.valid_until)}
            </Text>
            {quote.decided_at ? (
              <Text style={styles.muted}>
                {quote.status === 'APROVADO' ? 'Aprovado' : 'Rejeitado'} em {formatDate(quote.decided_at)} ·{' '}
                {quote.decision_channel_label}
                {quote.decided_by_name ? ` · ${quote.decided_by_name}` : ''}
                {quote.rejection_reason ? ` · ${quote.rejection_reason}` : ''}
              </Text>
            ) : null}
          </View>
          <View style={styles.headerRight}>
            <StatusChip label={quote.status_label} tone={QUOTE_TONE[quote.status]} />
            <Text style={styles.total}>{formatKz(quote.total)}</Text>
            <Text style={styles.muted}>com IVA</Text>
          </View>
        </Card.Content>
        <Card.Actions style={styles.actions}>
          {quote.service_order ? (
            <Button icon="clipboard-text-outline" onPress={() => router.push(`/orders/${quote.service_order}`)}>
              OS {quote.service_order_number}
            </Button>
          ) : null}
          {editable ? (
            <Button mode="outlined" icon="content-save-outline" disabled={!dirty || update.isPending} loading={update.isPending} onPress={() => void save()}>
              Guardar
            </Button>
          ) : null}
          {canManage && quote.status === 'RASCUNHO' ? (
            <Button mode="contained" icon="send-outline" loading={send.isPending} onPress={() => void doSend()}>
              Enviar ao cliente
            </Button>
          ) : null}
          {canDecide && quote.status === 'ENVIADO' ? (
            <Button mode="contained" icon="account-check-outline" onPress={() => setDeciding(quote)}>
              Registar decisão
            </Button>
          ) : null}
          {canOpenOrder && quote.status === 'APROVADO' && !quote.service_order ? (
            <Button mode="contained" icon="clipboard-plus-outline" loading={createOrder.isPending} onPress={() => void openOrder()}>
              Abrir OS
            </Button>
          ) : null}
        </Card.Actions>
      </Card>

      {error ? (
        <View style={styles.errorBox}>
          <Text style={styles.errorText}>{error}</Text>
        </View>
      ) : null}
      {askMileage ? (
        <View style={styles.inline}>
          <TextInput dense mode="outlined" label="Quilometragem de entrada (km)" keyboardType="number-pad" value={mileage} onChangeText={setMileage} style={styles.grow} />
          <Button mode="contained" disabled={!/^\d+$/.test(mileage)} onPress={() => void openOrder()}>
            Abrir OS
          </Button>
        </View>
      ) : null}

      <QuoteApprovalsSection quote={quote} />

      {editable ? (
        <Card mode="outlined" style={styles.card}>
          <Card.Content style={styles.section}>
            <Text style={styles.sectionTitle}>Linhas</Text>
            {quote.status === 'ENVIADO' ? (
              <Text style={styles.hint}>Alterar um orçamento já enviado cria uma nova revisão, que terá de ser enviada de novo.</Text>
            ) : null}
            {lines.map((line, index) => (
              <View key={index} style={styles.lineRow}>
                <View style={styles.lineType}>
                  {TYPES.map((t) => (
                    <Chip key={t.value} compact selected={line.item_type === t.value} showSelectedOverlay onPress={() => patchLine(index, t.value === 'PART' ? { item_type: t.value } : { item_type: t.value, part: null, part_sku: null })}>
                      {t.label}
                    </Chip>
                  ))}
                </View>
                {line.part ? (
                  <Chip compact icon="boxes-stacked" onClose={() => patchLine(index, { part: null, part_sku: null })} closeIcon="close" accessibilityLabel="Desligar do stock">
                    {line.part_sku ?? 'Stock'}
                  </Chip>
                ) : null}
                <TextInput dense mode="outlined" label="Descrição" value={line.description} onChangeText={(v) => patchLine(index, { description: v })} style={styles.lineDesc} />
                <TextInput dense mode="outlined" label="Qtd." keyboardType="decimal-pad" value={line.quantity} onChangeText={(v) => patchLine(index, { quantity: v })} style={styles.lineSmall} />
                <TextInput dense mode="outlined" label="Preço (Kz)" keyboardType="decimal-pad" value={line.unit_price} onChangeText={(v) => patchLine(index, { unit_price: v })} style={styles.lineMoney} />
                <TextInput dense mode="outlined" label="Desconto" keyboardType="decimal-pad" value={line.discount} onChangeText={(v) => patchLine(index, { discount: v })} style={styles.lineMoney} />
                <IconButton icon="delete-outline" accessibilityLabel="Remover linha" onPress={() => change(lines.filter((_, i) => i !== index))} />
              </View>
            ))}
            <View style={styles.inline}>
              <Button icon="plus" mode="outlined" onPress={() => change([...lines, { item_type: 'PART', service_item: null, part: null, part_sku: null, description: '', quantity: '1', unit_price: '', discount: '' }])}>
                Linha livre (peça ou outro)
              </Button>
            </View>
            <CatalogPicker onPick={(line) => change([...lines, line])} />
            {canSeeStock ? <PartPicker onPick={(line) => change([...lines, line])} /> : null}
            <TextInput mode="outlined" label="Notas para o cliente" value={notes} multiline onChangeText={(v) => { setNotes(v); setDirty(true); }} />
            {dirty ? <Text style={styles.hint}>Guarde para o servidor recalcular os totais.</Text> : null}
          </Card.Content>
        </Card>
      ) : null}

      <Card mode="outlined" style={styles.card}>
        <Card.Content style={styles.section}>
          <Text style={styles.sectionTitle}>{editable ? 'Valores guardados' : 'Linhas'}</Text>
          <LinesTable lines={quote.items} totals={quote} />
          {!editable && quote.notes ? <Text style={styles.muted}>Notas: {quote.notes}</Text> : null}
          <Text style={styles.fiscal}>Documento interno, não fiscal. A factura é emitida no software de facturação certificado da oficina.</Text>
        </Card.Content>
      </Card>

      <DecisionDialog quote={deciding} onDismiss={() => setDeciding(null)} />
    </View>
  );
}

export function QuoteEditorScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const quote = useQuote(String(id));
  return (
    <Screen>
      <PageHeader
        title="Orçamento"
        subtitle="Linhas, totais e decisão do cliente."
        actions={
          <Button icon="arrow-left" onPress={() => router.push('/quotes')}>
            Orçamentos
          </Button>
        }
      />
      <QueryState query={quote} loadingMessage="A carregar orçamento…">
        {(detail) => <QuoteEditor quote={detail} />}
      </QueryState>
    </Screen>
  );
}

const styles = StyleSheet.create({
  editor: { gap: spacing.md },
  card: { backgroundColor: colors.white },
  header: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.lg, alignItems: 'flex-start' },
  headerTexts: { flex: 1, minWidth: 260, gap: 2 },
  number: { color: colors.textMuted, fontWeight: '600', letterSpacing: 0.5 },
  headerRight: { alignItems: 'flex-end', gap: spacing.xs },
  total: { fontSize: 24, fontWeight: '700', color: colors.navy900, fontVariant: ['tabular-nums'] },
  actions: { flexWrap: 'wrap', gap: spacing.sm, paddingHorizontal: spacing.md, paddingBottom: spacing.md },
  section: { gap: spacing.md },
  sectionTitle: { fontSize: 16, fontWeight: '600', color: colors.navy900 },
  muted: { color: colors.textMuted },
  hint: { color: statusColors.warning.text },
  error: { color: colors.error },
  errorBox: { backgroundColor: statusColors.danger.background, padding: spacing.md, borderRadius: radius.sm },
  errorText: { color: statusColors.danger.text },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.xs },
  picker: { gap: spacing.sm, borderTopWidth: 1, borderTopColor: colors.border, paddingTop: spacing.md },
  lineRow: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.sm, borderBottomWidth: 1, borderBottomColor: colors.border, paddingBottom: spacing.sm },
  lineType: { flexDirection: 'row', gap: 4, flexBasis: '100%' },
  lineDesc: { flexGrow: 3, flexBasis: 220 },
  lineSmall: { width: 80 },
  lineMoney: { width: 130 },
  inline: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, alignItems: 'center' },
  grow: { flexGrow: 1, flexBasis: 220 },
  fiscal: { color: colors.textMuted, fontSize: 12, fontStyle: 'italic' },
  dialog: { maxWidth: 520, width: '94%', alignSelf: 'center' },
  dialogContent: { gap: spacing.md },
});
